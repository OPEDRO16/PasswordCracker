namespace PasswordCracker_CSharp;

using System;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Threading.Tasks;

public class ForkJoinMain
{
    private const long THRESHOLD = 20_000;
    public static volatile bool found = false;

    public static void Main(string[]? args = null)
    {
        Run();
    }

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
        
        Console.WriteLine($"A iniciar benchmark Fork/Join em C# ({Environment.ProcessorCount} threads)...");

        for (int i = 0; i < warmupRuns + repetitions; i++)
        {
            found = false; // Reset uniforme da flag de cancelamento
            Stopwatch sw = Stopwatch.StartNew();
            bool result = RunForkJoin(0, totalCombinations, targetHash, length, activeCharset);
            sw.Stop();

            if (i >= warmupRuns)
            {
                long elapsedNS = (long)(sw.ElapsedTicks * (1_000_000_000.0 / Stopwatch.Frequency));
                executionTimes[i - warmupRuns] = elapsedNS;
            }
            else
            {
                Console.WriteLine($"Warm-up run {i + 1} descartada.");
            }
        }
        
        Array.Sort(executionTimes);
        long medianTime = executionTimes[repetitions / 2];
        Console.WriteLine("\n--- RESULTADO C# FORK/JOIN ---");
        Console.WriteLine($"Tempo Mediano (ns): {medianTime}");
        Console.WriteLine($"Tempo Mediano (ms): {medianTime / 1_000_000.0}");
    }

    private static bool RunForkJoin(long start, long end, byte[] targetHash, int length, string charset)
    {
        // Checkpoint 1: Se já foi encontrado por outra branch, abortar imediatamente
        if (found) return false;
        
        // Caso base: trabalho pequeno o suficiente para computação direta
        if ((end - start) <= THRESHOLD)
        {
            using SHA256 sha256 = SHA256.Create();
            for (long i = start; i < end; i++)
            {
                // Checkpoint 2: Dentro do ciclo de hash
                if (found) return false;

                string candidate = Hasher.IndexToString(i, length, charset);
                byte[] hash = Hasher.HashSHA256(candidate, sha256);
                if (hash.AsSpan().SequenceEqual(targetHash))
                {
                    found = true;
                    return true;
                }
            }
            return false;
        }
        
        // Checkpoint 3: Divisão recursiva
        long mid = start + (end - start) / 2;
        bool leftResult = false;
        bool rightResult = false;

        Parallel.Invoke(
            () => { if (!found) leftResult = RunForkJoin(start, mid, targetHash, length, charset); },
            () => { if (!found) rightResult = RunForkJoin(mid, end, targetHash, length, charset); }
        );

        return leftResult || rightResult;
    }
}
