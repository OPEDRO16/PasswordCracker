namespace PasswordCracker_CSharp;

using System;

public class Program
{
    public static void Main(string[] args)
    {
        string arg = args.Length > 0 ? args[0] : "Desktop";
        string lower = arg.ToLowerInvariant();

        if (lower == "seq")
        {
            SequentialMain.Run();
        }
        else if (lower == "master")
        {
            MasterWorkerMain.Run();
        }
        else if (lower == "fork")
        {
            ForkJoinMain.Run();
        }
        else
        {
            string? filter = args.Length > 1 ? args[1] : null;
            BenchmarkRunner.RunAll(arg, filter);
        }
    }
}
