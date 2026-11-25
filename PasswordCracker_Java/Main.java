package PasswordCracker_Java;

public class Main {
    public static void main(String[] args) throws Exception {
        String arg = args.length > 0 ? args[0] : "Desktop";
        String lower = arg.toLowerCase();

        switch (lower) {
            case "seq" -> SequentialMain.main(args);
            case "master" -> MasterWorkerMain.main(args);
            case "fork" -> ForkJoinMain.main(args);
            default -> BenchmarkRunner.main(args);
        }
    }
}
