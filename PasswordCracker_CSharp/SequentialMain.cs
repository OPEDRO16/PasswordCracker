namespace PasswordCracker_CSharp;

using System;
using System.Diagnostics;
using System.Security.Cryptography;

public class SequentialMain
{
    public static void Run()
    {
        string targetPassword = "code";
        using SHA256 sha256 = SHA256.Create();
        byte[] targetHash = Hasher.HashSHA256(targetPassword, sha256);

        string activeCharset = Hasher.CHARSET_BASIC;
        int length = 4;
        long totalCombinations = (long)Math.Pow(activeCharset.Length, length);

        int repetitions = 30;
        int warmupRuns = 5;
        long[] executionTimes = new long[repetitions];

        Console.WriteLine("A iniciar benchmark Sequencial em C#...");

        for (int i = 0; i < warmupRuns + repetitions; i++)
        {
            Stopwatch sw = Stopwatch.StartNew();
            Search(targetHash, length, activeCharset, totalCombinations);
            sw.Stop();

            if (i >= warmupRuns)
            {
                long elapsedNs = (long)(sw.ElapsedTicks * (1_000_000_000.0 / Stopwatch.Frequency));
                executionTimes[i - warmupRuns] = elapsedNs;
            }
        }

        Array.Sort(executionTimes);
        long medianTime = executionTimes[repetitions / 2];
        Console.WriteLine($"Tempo Mediano Sequencial (ns): {medianTime}");
        Console.WriteLine($"Tempo Mediano Sequencial (ms): {medianTime / 1_000_000.0}");
    }

    public static bool Search(byte[] targetHash, int length, string charset, long totalCombinations)
    {
        using SHA256 sha256 = SHA256.Create();
        for (long i = 0; i < totalCombinations; i++)
        {
            string candidate = Hasher.IndexToString(i, length, charset);
            byte[] hash = Hasher.HashSHA256(candidate, sha256);
            if (hash.AsSpan().SequenceEqual(targetHash))
            {
                return true;
            }
        }
        return false;
    }
}