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

    private static long stringToIndex(String password, String charset){
        long index = 0;
        int base = charset.length();
        for (int i = 0; i < password.length(); i++) {
            int pos = charset.indexOf(password.charAt(i));
            if (pos < 0) {
                throw new IllegalArgumentException("Caractere invalido no charset: " + password.charAt(i));
            }
            index = index * base + pos;
        }
        return index;
    }

    private static double computeMean(long[] values){
        double sum = 0.0;
        for (long v : values) sum += v;
        return sum / values.length;
    }

    private static double computeStdDev(long[] values, double mean) {
        double sumSq = 0.0;
        for (long v : values) {
            double diff = v - mean;
            sumSq += diff * diff;
        }
        return Math.sqrt(sumSq / (values.length - 1));
    }

    private static double computePercentile(long[] sortedValues, double percentile) {
        double pos = (percentile / 100.0) * (sortedValues.length - 1);
        int lower = (int) Math.floor(pos);
        int upper = (int) Math.ceil(pos);
        if (lower == upper) {
            return sortedValues[lower];
        }
        double weight = pos - lower;
        return sortedValues[lower] * (1.0 - weight) + sortedValues[upper] * weight;
    }

    public static void main(String[] args) throws Exception{
        String machineName = args.length > 0 ? args[0] : "Desktop";
        String scenarioFilter = args.length > 1 ? args[1] : null;
        int numWorkers = Runtime.getRuntime().availableProcessors();
        long chunkSize = 50_000;
        int warmupRuns = 5;
        int repetitions = 30;

        List<Scenario> allScenarios = List.of(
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

        List<Scenario> scenarios = scenarioFilter == null ? allScenarios :
                allScenarios.stream()
                        .filter(s -> s.name().toLowerCase().contains(scenarioFilter.toLowerCase()))
                        .toList();

        if (scenarios.isEmpty()) {
            System.err.println("Nenhum cenario corresponde ao filtro: " + scenarioFilter);
            return;
        }

        String rawCsvFile = "results_java_" + machineName + ".csv";
        String summaryCsvFile = "summary_java_" + machineName + ".csv";
        ForkJoinPool fjPool = new ForkJoinPool(numWorkers);
        MessageDigest sha256 = MessageDigest.getInstance("SHA-256");

        System.out.println("=== BENCHMARK JAVA (" + machineName + " | " + numWorkers + " threads) ===");
        System.out.println("Dados brutos: " + rawCsvFile + " | Resumo: " + summaryCsvFile + "\n");

        try (PrintWriter rawWriter = new PrintWriter(new FileWriter(rawCsvFile));
             PrintWriter sumWriter = new PrintWriter(new FileWriter(summaryCsvFile))) {

            rawWriter.println("Machine,Threads,Language,Pattern,Scenario,Password,Charset,Length,SearchSpace,TargetIndex,HashesEvaluated,Run,Time_ns,Time_ms,Throughput_MHash_s");
            sumWriter.println("Machine,Threads,Language,Pattern,Scenario,Password,Charset,Length,SearchSpace,TargetIndex,HashesEvaluated,Median_ms,Mean_ms,StdDev_ms,CV_Pct,IQR_ms,Rel_IQR_Pct,Speedup,Efficiency_Pct,Median_Throughput_MHash_s");

            for (int sIdx = 0; sIdx < scenarios.size(); sIdx++) {
                Scenario sc = scenarios.get(sIdx);
                byte[] targetHash = sha256.digest(sc.password().getBytes(StandardCharsets.UTF_8));
                long totalCombinations = intPow(sc.charset().length(), sc.length());
                long targetIndex = stringToIndex(sc.password(), sc.charset());
                long hashesEvaluated = targetIndex + 1;

                System.out.printf("[%d/%d] Cenario: %s | Pass: '%s' | Charset: %s (%d) | Hashes: %,d / %,d%n",
                        sIdx + 1, scenarios.size(), sc.name(), sc.password(),
                        sc.charsetName(), sc.charset().length(), hashesEvaluated, totalCombinations);

                System.out.print("   Warm-up (" + warmupRuns + "x): ");
                for (int w = 0; w < warmupRuns; w++) {
                    SequentialMain.search(targetHash, sc.length(), sc.charset(), totalCombinations);
                    MasterWorkerMain.search(targetHash, sc.length(), sc.charset(), totalCombinations, numWorkers, chunkSize);
                    ForkJoinMain.search(targetHash, sc.length(), sc.charset(), totalCombinations, fjPool);
                    System.out.print((w + 1) + " ");
                }
                System.out.println("OK");

                Map<String, long[]> results = new LinkedHashgMap<>();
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
                        double throughputMHash = (hashesEvaluated * 1_000.0) / elapsedNs;

                        rawWriter.printf(Locale.US, "%s,%d,Java,%s,%s,%s,%s,%d,%d,%d,%d,%d,%d,%.4f,%.4f%n",
                                machineName, numWorkers, pattern, sc.name(), sc.password(),
                                sc.charsetName(), sc.length(), totalCombinations, targetIndex,
                                hashesEvaluated, r + 1, elapsedNs, elapsedMs, throughputMHash);
                    }
                    rawWriter.flush();

                    if ((r + 1) % 5 == 0 || r == repetitions - 1) {
                        System.out.printf("   Progresso: %d/%d repeticoes concluidas%n", r + 1, repetitions);
                    }
                }

                long[] seqSorted = results.get("Sequential").clone();
                Arrays.sort(seqSorted);
                double seqMediansNs = computePercentile(seqSorted, 50.0);

                for (String pattern : List.of("Sequential", "MasterWorker", "ForkJoin")) {
                    long[] rawTimes = results.get(pattern);
                    long[] sorted = rawTimes.clone();
                    Arrays.sort(sorted);

                    double medianNs = computePercentile(sorted, 50.0);
                    double q1Ns = computePercentile(sorted, 25.0);
                    double q3Ns = computePercentile(sorted, 75.0);
                    double iqrNs = q3Ns - q1Ns;

                    double meanNs = computeMean(rawTimes);
                    double stdDevNs = computeStdDev(rawTimes, meanNs);

                    double medianMs = medianNs / 1_000_000.0;
                    double meanMs = meanNs / 1_000_000.0;
                    double stdDevMs = stdDevNs / 1_000_000.0;
                    double iqrMs = iqrNs / 1_000_000.0;

                    double cvPct = (stdDevNs / meanNs) * 100.0;
                    double relIqrPct = (iqrNs / medianNs) * 100.0;
                    double speedup = pattern.equals("Sequential") ? 1.0 : (seqMediansNs / medianNs);
                    double efficiencyPct = pattern.equals("Sequential") ? 100.0 : (speedup / numWorkers) * 100.0;
                    double medianThroughput = (hashesEvaluated * 1_000.0) / medianNs;

                    sumWriter.printf(Locale.US, "%s,%d,Java,%s,%s,%s,%s,%d,%d,%d,%d,%.4f,%.4f,%.4f,%.2f,%.4f,%.2f,%.2f,%.2f,%.4f%n",
                            machineName, numWorkers, pattern, sc.name(), sc.password(),
                            sc.charsetName(), sc.length(), totalCombinations, targetIndex,
                            hashesEvaluated, medianMs, meanMs, stdDevMs, cvPct, iqrMs,
                            relIqrPct, speedup, efficiencyPct, medianThroughput);

                    System.out.printf(Locale.US,
                            "   -> %-12s | Med: %8.2f ms | IQR Rel: %5.2f%% | CV: %5.2f%% | Speedup: %5.2fx | Efic: %5.1f%% | %6.2f MHash/s%n",
                            pattern, medianMs, relIqrPct, cvPct, speedup, efficiencyPct, medianThroughput);
                }

                sumWriter.flush();
                System.out.println();
            }
        } finally {
            fjPool.shutdown();
        }

        System.out.println("Concluido! Ficheiros guardados: " + rawCsvFile + " e " + summaryCsvFile);
    }
}
