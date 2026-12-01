namespace PasswordCracker_CSharp;

using System;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

public class ForkJoinMain
{
    public const long THRESHOLD = 20_000;
    private const long WINDOW_CHUNKS_PER_WORKER = 8;

    private sealed class SearchState
    {
        public volatile bool Found;
    }

    private static readonly ThreadLocal<SHA256> ThreadLocalSha256 = new ThreadLocal<SHA256>(SHA256.Create);

    public static long CalculateThreshold(long totalCombinations, int numWorkers)
    {
        return THRESHOLD;
    }

    private static long CalculateWindowSize(long threshold, int numWorkers)
    {
        long safeThreshold = Math.Max(1L, threshold);
        long safeWorkers = Math.Max(1, numWorkers);
        if (safeThreshold > long.MaxValue / (safeWorkers * WINDOW_CHUNKS_PER_WORKER))
        {
            return long.MaxValue;
        }
        return safeThreshold * safeWorkers * WINDOW_CHUNKS_PER_WORKER;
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
            Stopwatch sw = Stopwatch.StartNew();
            Search(targetHash, length, activeCharset, totalCombinations);
            sw.Stop();

            if (i >= warmupRuns)
            {
                long elapsedNS = (long)(sw.ElapsedTicks * (1_000_000_000.0 / Stopwatch.Frequency));
                executionTimes[i - warmupRuns] = elapsedNS;
            }
        }
        
        Array.Sort(executionTimes);
        long medianTime = executionTimes[repetitions / 2];
        Console.WriteLine($"Tempo Mediano (ns): {medianTime}");
        Console.WriteLine($"Tempo Mediano (ms): {medianTime / 1_000_000.0}");
    }

    public static bool Search(byte[] targetHash, int length, string charset, long totalCombinations)
    {
        long threshold = CalculateThreshold(totalCombinations, Environment.ProcessorCount);
        return Search(targetHash, length, charset, totalCombinations, threshold);
    }

    public static bool Search(byte[] targetHash, int length, string charset, long totalCombinations, long threshold)
    {
        var state = new SearchState();
        long windowSize = CalculateWindowSize(threshold, Environment.ProcessorCount);

        for (long windowStart = 0; windowStart < totalCombinations && !state.Found; windowStart += windowSize)
        {
            long windowEnd = windowStart > totalCombinations - windowSize
                ? totalCombinations
                : windowStart + windowSize;

            if (RunForkJoin(windowStart, windowEnd, targetHash, length, charset, threshold, state) || state.Found || windowEnd == totalCombinations)
            {
                break;
            }
        }

        return state.Found;
    }

    private static bool RunForkJoin(long start, long end, byte[] targetHash, int length, string charset, long threshold, SearchState state)
    {
        // Checkpoint 1: Se já foi encontrado por outra branch, abortar imediatamente
        if (state.Found) return false;
        
        // Caso base: trabalho pequeno o suficiente para computação direta
        if ((end - start) <= threshold)
        {
            SHA256 sha256 = ThreadLocalSha256.Value!;
            for (long i = start; i < end; i++)
            {
                // Checkpoint 2: Dentro do ciclo de hash
                if (state.Found) return false;

                string candidate = Hasher.IndexToString(i, length, charset);
                byte[] hash = Hasher.HashSHA256(candidate, sha256);
                if (hash.AsSpan().SequenceEqual(targetHash))
                {
                    state.Found = true;
                    return true;
                }
            }
            return false;
        }
        
        // Checkpoint 3: Divisão recursiva estilo Fork/Join
        long mid = start + (end - start) / 2;

        // Dispara a partição direita na ThreadPool de forma assíncrona (Fork)
        Task<bool>? rightTask = null;
        if (!state.Found)
        {
            rightTask = Task.Run(() => !state.Found && RunForkJoin(mid, end, targetHash, length, charset, threshold, state));
        }

        // Executa a partição esquerda de forma síncrona na thread atual (Compute)
        bool leftResult = !state.Found && RunForkJoin(start, mid, targetHash, length, charset, threshold, state);

        // Aguarda sempre a tarefa direita para garantir que nenhuma tarefa fica ativa entre execuções
        bool rightResult = false;
        if (rightTask != null)
        {
            try
            {
                rightResult = rightTask.GetAwaiter().GetResult();
            }
            catch (Exception) { }
        }

        return leftResult || rightResult || state.Found;
    }
}
