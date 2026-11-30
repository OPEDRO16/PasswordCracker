namespace PasswordCracker_CSharp;

using System;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Threading.Tasks;

public class ForkJoinMain
{
    public const long THRESHOLD = 20_000;
    public static volatile bool found = false;

    private static readonly ThreadLocal<SHA256> ThreadLocalSha256 = new ThreadLocal<SHA256>(SHA256.Create);

    public static long CalculateThreshold(long totalCombinations, int numWorkers)
    {
        // Granularidade base de 20_000 para espaços pequenos e médios.
        // Para espaços massivos (>10^8), calcula um limiar adaptativo para evitar sobrecarregar
        // a ThreadPool com milhões de tarefas, mantendo ~1000 a 3000 tarefas balanceadas.
        return Math.Max(THRESHOLD, totalCombinations / ((long)numWorkers * 64L));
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
        found = false;
        long threshold = CalculateThreshold(totalCombinations, Environment.ProcessorCount);
        return RunForkJoin(0, totalCombinations, targetHash, length, charset, threshold);
    }

    public static bool Search(byte[] targetHash, int length, string charset, long totalCombinations, long threshold)
    {
        found = false;
        return RunForkJoin(0, totalCombinations, targetHash, length, charset, threshold);
    }

    private static bool RunForkJoin(long start, long end, byte[] targetHash, int length, string charset, long threshold)
    {
        // Checkpoint 1: Se já foi encontrado por outra branch, abortar imediatamente
        if (found) return false;
        
        // Caso base: trabalho pequeno o suficiente para computação direta
        if ((end - start) <= threshold)
        {
            SHA256 sha256 = ThreadLocalSha256.Value!;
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
        
        // Checkpoint 3: Divisão recursiva estilo Fork/Join
        long mid = start + (end - start) / 2;

        // Dispara a partição direita na ThreadPool de forma assíncrona (Fork)
        Task<bool>? rightTask = null;
        if (!found)
        {
            rightTask = Task.Run(() => !found && RunForkJoin(mid, end, targetHash, length, charset, threshold));
        }

        // Executa a partição esquerda de forma síncrona na thread atual (Compute)
        bool leftResult = !found && RunForkJoin(start, mid, targetHash, length, charset, threshold);

        bool rightResult = false;
        if (rightTask != null)
        {
            // Se já foi encontrado (à esquerda ou por outra thread), não bloqueia à espera da tarefa direita
            if (leftResult || found)
            {
                // Deixa a tarefa da ThreadPool sair no seu próximo checkpoint
            }
            else
            {
                try
                {
                    rightResult = rightTask.GetAwaiter().GetResult();
                }
                catch (Exception) { }
            }
        }

        return leftResult || rightResult || found;
    }
}
