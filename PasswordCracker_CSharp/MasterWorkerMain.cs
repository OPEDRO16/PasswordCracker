namespace PasswordCracker_CSharp;

using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Threading;

public class MasterWorkerMain
{
    public static readonly WorkTask POISON_PILL = new WorkTask(-1, -1);
    public static volatile bool found = false;

    public static void Run()
    {
        string targetPassword = "code";
        using SHA256 sha256 = SHA256.Create();
        byte[] targetHash = Hasher.HashSHA256(targetPassword, sha256);
        
        string activeCharset = Hasher.CHARSET_BASIC;
        int length = 4;
        long totalCombinations = (long)Math.Pow(activeCharset.Length, length);

        int numWorkers = Environment.ProcessorCount;
        long chunkSize = 50_000;

        int repetitions = 30;
        int warmupRuns = 5;
        long[] executionTimes = new long[repetitions];

        Console.WriteLine($"A iniciar benchmark Master/Worker em C# ({numWorkers} workers)...");

        for (int i = 0; i < warmupRuns + repetitions; i++)
        {
            Stopwatch sw = Stopwatch.StartNew();
            Search(targetHash, length, activeCharset, totalCombinations, numWorkers, chunkSize);
            sw.Stop();

            if (i >= warmupRuns)
            {
                long elapsedNs = (long)(sw.ElapsedTicks * (1_000_000_000.0 / Stopwatch.Frequency));
                executionTimes[i - warmupRuns] = elapsedNs;
            }
        }

        Array.Sort(executionTimes);
        long medianTime = executionTimes[repetitions / 2];
        Console.WriteLine($"Tempo Mediano (ns): {medianTime}");
        Console.WriteLine($"Tempo Mediano (ms): {medianTime / 1_000_000.0}");
    }

    public static bool Search(byte[] targetHash, int length, string charset,
        long totalCombinations, int numWorkers, long chunkSize)
    {
        found = false;
        using BlockingCollection<WorkTask> taskQueue = new BlockingCollection<WorkTask>(100);
        List<Thread> workerThreads = new List<Thread>(numWorkers);
        
        // Criar workers
        for (int i = 0; i < numWorkers; i++)
        {
            var worker = new Thread(() => WorkerWork(taskQueue, targetHash, length, charset));
            workerThreads.Add(worker);
            worker.Start();
        }
        
        // Master: dividir e distribuir tarefas (com verificação de cancelamento para evitar deadlock)
        for (long start = 0; start < totalCombinations; start += chunkSize)
        {
            if (found) break;
            long end = Math.Min(start + chunkSize, totalCombinations);
            var task = new WorkTask(start, end);
            while (!found)
            {
                if (taskQueue.TryAdd(task, 5))
                {
                    break;
                }
            }
        }
        
        // Poison Pills para assegurar a paragem de todos os workers (apenas se nao encontrada)
        if (!found)
        {
            for (int i = 0; i < numWorkers; i++)
            {
                while (!found)
                {
                    if (taskQueue.TryAdd(POISON_PILL, 10))
                    {
                        break;
                    }
                }
            }
        }

        foreach (var thread in workerThreads)
        {
            thread.Join();
        }

        return found;
    }

    private static void WorkerWork(BlockingCollection<WorkTask> queue, byte[] targetHash, int length, string charset)
    {
        using SHA256 sha256 = SHA256.Create();
        while (!found)
        {
            if (!queue.TryTake(out WorkTask? task, 10))
            {
                if (found) break;
                continue;
            }
            
            // Verificação da Poison Pill
            if (task.Start == -1 && task.End == -1) break;

            for (long i = task.Start; i < task.End; i++)
            {
                // Checkpoint dentro do ciclo
                if (found) break;

                string candidate = Hasher.IndexToString(i, length, charset);
                byte[] hash = Hasher.HashSHA256(candidate, sha256);
                if (hash.AsSpan().SequenceEqual(targetHash))
                {
                    found = true;
                    break;
                }
            }    
        }
    }
}
