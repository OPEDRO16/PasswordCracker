namespace PasswordCracker_CSharp;

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;

public static class BenchmarkRunner
{
    private record Scenario(string Name, string Password, string CharsetName, string Charset, int Length);

    private static long IntPow(long baseVal, int exp)
    {
        long result = 1;
        for (int i = 0; i < exp; i++)
        {
            result *= baseVal;
        }
        return result;
    }

    public static void RunAll(string machineName)
    {
        int numWorkers = Environment.ProcessorCount;
        long chunkSize = 50_000;
        int warmupRuns = 5;
        int repetitions = 30;

        var scenarios = new List<Scenario>
        {
            new("C01_Basic4_Early", "code", "BASIC", Hasher.CHARSET_BASIC, 4),
            new("C02_Basic4_Late", "1234", "BASIC", Hasher.CHARSET_BASIC, 4),
            new("C03_Medium4_Mid", "Dev1", "MEDIUM", Hasher.CHARSET_MEDIUM, 4),
            new("C04_Medium4_Late", "Root", "MEDIUM", Hasher.CHARSET_MEDIUM, 4),
            new("C05_Complex4_Mid", "P@ss", "COMPLEX", Hasher.CHARSET_COMPLEX, 4),
            new("C06_Basic5_Mid", "hello", "BASIC", Hasher.CHARSET_BASIC, 5),
            new("C07_Basic5_Late", "t1ger", "BASIC", Hasher.CHARSET_BASIC, 5),
            new("C08_Medium5_Mid", "c0d3R", "MEDIUM", Hasher.CHARSET_MEDIUM, 5),
            new("C09_Complex5_All", "a3@St", "COMPLEX", Hasher.CHARSET_COMPLEX, 5),
            new("C10_Basic6_Long", "animal", "BASIC", Hasher.CHARSET_BASIC, 6),
            new("C11_Basic7_Long", "abril26", "BASIC", Hasher.CHARSET_BASIC, 7)
        };

        string csvFileName = $"results_csharp_{machineName}.csv";
        using SHA256 sha256 = SHA256.Create();

        Console.WriteLine($"=== BENCHMARK C# ({machineName} | {numWorkers} threads) ===");
        Console.WriteLine($"A exportar resultados para: {csvFileName}\n");

        using var writer = new StreamWriter(csvFileName);
        writer.WriteLine("Machine,Threads,Language,Pattern,Scenario,Password,Charset,Length,SearchSpace,Run,Time_ns,Time_ms");

        for (int sIdx = 0; sIdx < scenarios.Count; sIdx++)
        {
            var sc = scenarios[sIdx];
            byte[] targetHash = Hasher.HashSHA256(sc.Password, sha256);
            long totalCombinations = IntPow(sc.Charset.Length, sc.Length);

            Console.WriteLine($"[{sIdx + 1}/{scenarios.Count}] Cenario: {sc.Name} | Pass: '{sc.Password}' | Charset: {sc.CharsetName} ({sc.Charset.Length}) | Espaco: {totalCombinations:N0}");

            Console.Write($"   Warm-up ({warmupRuns}x): ");
            for (int w = 0; w < warmupRuns; w++)
            {
                SequentialMain.Search(targetHash, sc.Length, sc.Charset, totalCombinations);
                MasterWorkerMain.Search(targetHash, sc.Length, sc.Charset, totalCombinations, numWorkers, chunkSize);
                ForkJoinMain.Search(targetHash, sc.Length, sc.Charset, totalCombinations);
                Console.Write($"{w + 1} ");
            }
            Console.WriteLine("OK");

            var results = new Dictionary<string, long[]>
            {
                ["Sequential"] = new long[repetitions],
                ["MasterWorker"] = new long[repetitions],
                ["ForkJoin"] = new long[repetitions]
            };

            var patterns = new List<string> { "Sequential", "MasterWorker", "ForkJoin" };
            var rng = new Random(42 + sIdx * 100);

            for (int r = 0; r < repetitions; r++)
            {
                for (int i = patterns.Count - 1; i > 0; i--)
                {
                    int j = rng.Next(i + 1);
                    (patterns[i], patterns[j]) = (patterns[j], patterns[i]);
                }

                foreach (string pattern in patterns)
                {
                    Stopwatch sw = Stopwatch.StartNew();
                    bool found = pattern switch
                    {
                        "Sequential" => SequentialMain.Search(targetHash, sc.Length, sc.Charset, totalCombinations),
                        "MasterWorker" => MasterWorkerMain.Search(targetHash, sc.Length, sc.Charset, totalCombinations, numWorkers, chunkSize),
                        "ForkJoin" => ForkJoinMain.Search(targetHash, sc.Length, sc.Charset, totalCombinations),
                        _ => false
                    };
                    sw.Stop();

                    if (!found)
                    {
                        throw new InvalidOperationException($"ERRO: Password '{sc.Password}' nao encontrada em {pattern}");
                    }

                    long elapsedNs = (long)(sw.ElapsedTicks * (1_000_000_000.0 / Stopwatch.Frequency));
                    results[pattern][r] = elapsedNs;
                    double elapsedMs = elapsedNs / 1_000_000.0;

                    writer.WriteLine(string.Format(CultureInfo.InvariantCulture,
                        "{0},{1},CSharp,{2},{3},{4},{5},{6},{7},{8},{9},{10:F4}",
                        machineName, numWorkers, pattern, sc.Name, sc.Password,
                        sc.CharsetName, sc.Length, totalCombinations, r + 1, elapsedNs, elapsedMs));
                }
                writer.Flush();

                if ((r + 1) % 5 == 0 || r == repetitions - 1)
                {
                    Console.WriteLine($"   Progresso: {r + 1}/{repetitions} repeticoes concluidas");
                }
            }

            long[] seqTimes = (long[])results["Sequential"].Clone();
            long[] mwTimes = (long[])results["MasterWorker"].Clone();
            long[] fjTimes = (long[])results["ForkJoin"].Clone();
            Array.Sort(seqTimes);
            Array.Sort(mwTimes);
            Array.Sort(fjTimes);

            double seqMed = seqTimes[repetitions / 2] / 1_000_000.0;
            double mwMed = mwTimes[repetitions / 2] / 1_000_000.0;
            double fjMed = fjTimes[repetitions / 2] / 1_000_000.0;

            double seqIqr = (seqTimes[(repetitions * 3) / 4] - seqTimes[repetitions / 4]) / 1_000_000.0;
            double mwIqr = (mwTimes[(repetitions * 3) / 4] - mwTimes[repetitions / 4]) / 1_000_000.0;
            double fjIqr = (fjTimes[(repetitions * 3) / 4] - fjTimes[repetitions / 4]) / 1_000_000.0;

            Console.WriteLine(string.Format(CultureInfo.InvariantCulture,
                "   -> Seq: {0:F2} ms (IQR: {1:F2}) | MW: {2:F2} ms (IQR: {3:F2}, Speedup: {4:F2}x) | FJ: {5:F2} ms (IQR: {6:F2}, Speedup: {7:F2}x)\n",
                seqMed, seqIqr, mwMed, mwIqr, seqMed / mwMed, fjMed, fjIqr, seqMed / fjMed));
        }

        Console.WriteLine($"Concluido! Ficheiro guardado em: {csvFileName}");
    }
}