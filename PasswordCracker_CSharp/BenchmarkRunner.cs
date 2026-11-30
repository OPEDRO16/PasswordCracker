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

    private static long StringToIndex(string password, string charset)
    {
        long index = 0;
        int baseLen = charset.Length;
        for (int i = 0; i < password.Length; i++)
        {
            int pos = charset.IndexOf(password[i]);
            if (pos < 0)
            {
                throw new ArgumentException($"Caractere invalido no charset: {password[i]}");
            }
            index = index * baseLen + pos;
        }
        return index;
    }

    private static double ComputeMean(long[] values)
    {
        double sum = 0.0;
        foreach (long v in values) sum += v;
        return sum / values.Length;
    }

    private static double ComputeStdDev(long[] values, double mean)
    {
        double sumSq = 0.0;
        foreach (long v in values)
        {
            double diff = v - mean;
            sumSq += diff * diff;
        }
        return Math.Sqrt(sumSq / (values.Length - 1));
    }

    private static double ComputePercentile(long[] sortedValues, double percentile)
    {
        double pos = (percentile / 100.0) * (sortedValues.Length - 1);
        int lower = (int)Math.Floor(pos);
        int upper = (int)Math.Ceiling(pos);
        if (lower == upper)
        {
            return sortedValues[lower];
        }
        double weight = pos - lower;
        return sortedValues[lower] * (1.0 - weight) + sortedValues[upper] * weight;
    }

    public static void RunAll(string machineName, string? scenarioFilter = null)
    {
        int numWorkers = Environment.ProcessorCount;
        long chunkSize = 50_000;
        int warmupRuns = 5;
        int repetitions = 30;

        var allScenarios = new List<Scenario>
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

        var scenarios = string.IsNullOrEmpty(scenarioFilter)
            ? allScenarios
            : allScenarios.Where(s => s.Name.Contains(scenarioFilter, StringComparison.OrdinalIgnoreCase)).ToList();

        if (scenarios.Count == 0)
        {
            Console.Error.WriteLine($"Nenhum cenario corresponde ao filtro: {scenarioFilter}");
            return;
        }

        string rawCsvFile = $"results_csharp_{machineName}.csv";
        string summaryCsvFile = $"summary_csharp_{machineName}.csv";
        using SHA256 sha256 = SHA256.Create();

        Console.WriteLine($"=== BENCHMARK C# ({machineName} | {numWorkers} threads) ===");
        Console.WriteLine($"Dados brutos: {rawCsvFile} | Resumo: {summaryCsvFile}\n");

        using var rawWriter = new StreamWriter(rawCsvFile);
        using var sumWriter = new StreamWriter(summaryCsvFile);

        rawWriter.WriteLine("Machine,Threads,Language,Pattern,Scenario,Password,Charset,Length,SearchSpace,TargetIndex,HashesEvaluated,Run,Time_ns,Time_ms,Throughput_MHash_s");
        sumWriter.WriteLine("Machine,Threads,Language,Pattern,Scenario,Password,Charset,Length,SearchSpace,TargetIndex,HashesEvaluated,Median_ms,Mean_ms,StdDev_ms,CV_Pct,IQR_ms,Rel_IQR_Pct,Speedup,Efficiency_Pct,Median_Throughput_MHash_s");

        for (int sIdx = 0; sIdx < scenarios.Count; sIdx++)
        {
            var sc = scenarios[sIdx];
            byte[] targetHash = Hasher.HashSHA256(sc.Password, sha256);
            long totalCombinations = IntPow(sc.Charset.Length, sc.Length);
            long targetIndex = StringToIndex(sc.Password, sc.Charset);
            long hashesEvaluated = targetIndex + 1;

            Console.WriteLine($"[{sIdx + 1}/{scenarios.Count}] Cenario: {sc.Name} | Pass: '{sc.Password}' | Charset: {sc.CharsetName} ({sc.Charset.Length}) | Hashes: {hashesEvaluated:N0} / {totalCombinations:N0}");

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
                    double throughputMHash = (hashesEvaluated * 1_000.0) / elapsedNs;

                    rawWriter.WriteLine(string.Format(CultureInfo.InvariantCulture,
                        "{0},{1},CSharp,{2},{3},{4},{5},{6},{7},{8},{9},{10},{11},{12:F4},{13:F4}",
                        machineName, numWorkers, pattern, sc.Name, sc.Password,
                        sc.CharsetName, sc.Length, totalCombinations, targetIndex,
                        hashesEvaluated, r + 1, elapsedNs, elapsedMs, throughputMHash));
                }
                rawWriter.Flush();

                if ((r + 1) % 5 == 0 || r == repetitions - 1)
                {
                    Console.WriteLine($"   Progresso: {r + 1}/{repetitions} repeticoes concluidas");
                }
            }

            long[] seqSorted = (long[])results["Sequential"].Clone();
            Array.Sort(seqSorted);
            double seqMedianNs = ComputePercentile(seqSorted, 50.0);

            foreach (string pattern in new[] { "Sequential", "MasterWorker", "ForkJoin" })
            {
                long[] rawTimes = results[pattern];
                long[] sorted = (long[])rawTimes.Clone();
                Array.Sort(sorted);

                double medianNs = ComputePercentile(sorted, 50.0);
                double q1Ns = ComputePercentile(sorted, 25.0);
                double q3Ns = ComputePercentile(sorted, 75.0);
                double iqrNs = q3Ns - q1Ns;

                double meanNs = ComputeMean(rawTimes);
                double stdDevNs = ComputeStdDev(rawTimes, meanNs);

                double medianMs = medianNs / 1_000_000.0;
                double meanMs = meanNs / 1_000_000.0;
                double stdDevMs = stdDevNs / 1_000_000.0;
                double iqrMs = iqrNs / 1_000_000.0;

                double cvPct = (stdDevNs / meanNs) * 100.0;
                double relIqrPct = (iqrNs / medianNs) * 100.0;
                double speedup = pattern == "Sequential" ? 1.0 : (seqMedianNs / medianNs);
                double efficiencyPct = pattern == "Sequential" ? 100.0 : (speedup / numWorkers) * 100.0;
                double medianThroughput = (hashesEvaluated * 1_000.0) / medianNs;

                sumWriter.WriteLine(string.Format(CultureInfo.InvariantCulture,
                    "{0},{1},CSharp,{2},{3},{4},{5},{6},{7},{8},{9},{10:F4},{11:F4},{12:F4},{13:F2},{14:F4},{15:F2},{16:F2},{17:F2},{18:F4}",
                    machineName, numWorkers, pattern, sc.Name, sc.Password,
                    sc.CharsetName, sc.Length, totalCombinations, targetIndex,
                    hashesEvaluated, medianMs, meanMs, stdDevMs, cvPct, iqrMs,
                    relIqrPct, speedup, efficiencyPct, medianThroughput));

                Console.WriteLine(string.Format(CultureInfo.InvariantCulture,
                    "   -> {0,-12} | Med: {1,8:F2} ms | IQR Rel: {2,5:F2}% | CV: {3,5:F2}% | Speedup: {4,5:F2}x | Efic: {5,5:F1}% | {6,6:F2} MHash/s",
                    pattern, medianMs, relIqrPct, cvPct, speedup, efficiencyPct, medianThroughput));
            }
            sumWriter.Flush();
            Console.WriteLine();
        }

        Console.WriteLine($"Concluido! Ficheiros guardados: {rawCsvFile} e {summaryCsvFile}");
    }
}