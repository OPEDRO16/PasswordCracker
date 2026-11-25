package PasswordCracker_Java;

import java.io.FileWriter;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.ForkJoinPool;

public class BenchmarkRunner {

    record Scenario(String name, String password, String charsetName, String charset, int length){}

    private static long intPow(long base, int exp) {
        long result = 1;
        for (int i = 0; i < exp; i++) {
            result *= base;
        }
        return result;
    }

    public static void main(String[] args) throws Exception{
        String machineName = args.length > 0 ? args[0] : "Desktop";
        int numWorkers = Runtime.getRuntime().availableProcessors();
        long chunkSize = 50_000;
        int warmupRuns = 5;
        int repetitions = 30;

        List<Scenario> scenarios = List.of(
                new Scenario("C01_Basic4_Early", "code", "BASIC", Hasher.CHARSET_BASIC, 4),
                new Scenario("C02_Basic4_Late", "1234", "BASIC", Hasher.CHARSET_BASIC, 4),
                new Scenario("C03_Medium4_Mid", "Dev1", "MEDIUM", Hasher.CHARSET_MEDIUM, 4),
                new Scenario("C04_Medium4_Late", "Root", "MEDIUM", Hasher.CHARSET_MEDIUM, 4),
                new Scenario("C05_Complex4_Mid", "P@ss", "COMPLEX", Hasher.CHARSET_COMPLEX, 4),
                new Scenario("C06_Basic5_Mid", "hello", "BASIC", Hasher.CHARSET_BASIC, 5),
                new Scenario("C07_Basic5_Late", "t1ger", "BASIC", Hasher.CHARSET_BASIC, 5),
                new Scenario("C08_Medium5_Mid", "c0d3R", "MEDIUM", Hasher.CHARSET_MEDIUM, 5),
                new Scenario("C09_Complex5_All", "a3@St", "COMPLEX", Hasher.CHARSET_COMPLEX, 5),
                new Scenario("C10_Basic6_Long", "animal", "BASIC", Hasher.CHARSET_BASIC, 6),
                new Scenario("C11_Basic7_Long", "abril26", "BASIC", Hasher.CHARSET_BASIC, 7)
        );

        String csvFileName = "results_java_" + machineName + ".csv";
        ForkJoinPool fjPool = new ForkJoinPool(numWorkers);
        MessageDigest sha256 = MessageDigest.getInstance("SHA-256");

        System.out.println("=== BENCHMARK JAVA (" + machineName + " | " + numWorkers + " threads) ===");
        System.out.println("A exportar resultados para: " + csvFileName + "\n");

        try (PrintWriter writer = new PrintWriter(new FileWriter(csvFileName))) {
            writer.println("Machine,Threads,Language,Pattern,Scenario,Password,Charset,Length,SearchSpace,Run,Time_ns,Time_ms");

            for (int sIdx = 0; sIdx < scenarios.size(); sIdx++) {
                Scenario sc = scenarios.get(sIdx);
                byte[] targetHash = sha256.digest(sc.password().getBytes(StandardCharsets.UTF_8));
                long totalCombinations = intPow(sc.charset().length(), sc.length());

                System.out.printf("[%d/%d] Cenario: %s | Pass: '%s' | Charset: %s (%d) | Espaco: %,d%n",
                        sIdx + 1, scenarios.size(), sc.name(), sc.password(),
                        sc.charsetName(), sc.charset().length(), totalCombinations);

                System.out.print("   Warm-up (" + warmupRuns + "x): ");
                for (int w = 0; w < warmupRuns; w++) {
                    SequentialMain.search(targetHash, sc.length(), sc.charset(), totalCombinations);
                    MasterWorkerMain.search(targetHash, sc.length(), sc.charset(), totalCombinations, numWorkers, chunkSize);
                    ForkJoinMain.search(targetHash, sc.length(), sc.charset(), totalCombinations, fjPool);
                    System.out.println((w + 1) + " ");
                }
                System.out.println("OK");

                Map<String, long[]> results = new LinkedHashMap<>();
                results.put("Sequential", new long[repetitions]);
                results.put("MasterWorker", new long[repetitions]);
                results.put("ForkJoin", new long[repetitions]);

                List<String> patterns = new ArrayList<>(List.of("Sequential", "MasterWorker", "ForkJoin"));
                Random rng = new Random(42L + sIdx * 100L);

                for (int r = 0; r < repetitions; r++) {
                    Collections.shuffle(patterns,rng);

                    for (String pattern : patterns) {
                        long startTime = System.nanoTime();
                        boolean found = switch (pattern) {
                            case "Sequential" -> SequentialMain.search(targetHash, sc.length(), sc.charset(), totalCombinations);
                            case "MasterWorker" -> MasterWorkerMain.search(targetHash, sc.length(), sc.charset(), totalCombinations, numWorkers, chunkSize);
                            case "ForkJoin" -> ForkJoinMain.search(targetHash, sc.length(), sc.charset(), totalCombinations, fjPool);
                            default -> false;
                        };
                        long elapsedNs = System.nanoTime() - startTime;

                        if (!found) {
                            throw new IllegalStateException("ERRO: Password '" + sc.password() + "' nao encontrada em " + pattern);
                        }

                        results.get(pattern)[r] = elapsedNs;
                        double elapsedMs = elapsedNs / 1_000_000.0;

                        writer.printf(Locale.US, "%s,%d,Java,%s,%s,%s,%s,%d,%d,%d,%d,%.4f%n",
                                machineName, numWorkers, pattern, sc.name(), sc.password(),
                                sc.charsetName(), sc.length(), totalCombinations, r + 1, elapsedNs, elapsedMs);
                    }
                    writer.flush();

                    if ((r + 1) % 5 == 0 || r == repetitions - 1) {
                        System.out.printf("   Progresso: %d/%d repeticoes concluidas%n", r + 1, repetitions);
                    }
                }

                long[] seqTimes = results.get("Sequential").clone();
                long[] mwTimes = results.get("MasterWorker").clone();
                long[] fjTimes = results.get("ForkJoin").clone();
                Arrays.sort(seqTimes);
                Arrays.sort(mwTimes);
                Arrays.sort(fjTimes);

                double seqMed = seqTimes[repetitions / 2] / 1_000_000.0;
                double mwMed = mwTimes[repetitions / 2] / 1_000_000.0;
                double fjMed = fjTimes[repetitions / 2] / 1_000_000.0;

                double seqIqr = (seqTimes[(repetitions * 3) / 4] - seqTimes[repetitions / 4]) / 1_000_000.0;
                double mwIqr = (mwTimes[(repetitions * 3) / 4] - mwTimes[repetitions / 4]) / 1_000_000.0;
                double fjIqr = (fjTimes[(repetitions * 3) / 4] - fjTimes[repetitions / 4]) / 1_000_000.0;

                System.out.printf(Locale.US,
                        "   -> Seq: %.2f ms (IQR: %.2f) | MW: %.2f ms (IQR: %.2f, Speedup: %.2fx) | FJ: %.2f ms (IQR: %.2f, Speedup: %.2fx)%n%n",
                        seqMed, seqIqr, mwMed, mwIqr, seqMed / mwMed, fjMed, fjIqr, seqMed / fjMed);
            }
        } finally {
            fjPool.shutdown();
        }

        System.out.println("Concluido! Ficheiro guardado em: " + csvFileName);
    }
}
