namespace PasswordCracker_CSharp;

using System;

public class Program
{
    public static void Main(string[] args)
    {
        string mode = args.Length > 0 ? args[0].ToLowerInvariant() : "all";

        if (mode.Contains("seq"))
        {
            SequentialMain.Run();
        }
        if (mode.Contains("master"))
        {
            MasterWorkerMain.Run();
        }
        else if (mode.Contains("fork"))
        {
            ForkJoinMain.Run();
        }
        else
        {
            Console.WriteLine("=== EXECUTANDO TODOS OS BENCHMARKS (C#) ===");
            MasterWorkerMain.Run();
            Console.WriteLine("\n-------------------------------------------");
            ForkJoinMain.Run();
        }
    }
}
