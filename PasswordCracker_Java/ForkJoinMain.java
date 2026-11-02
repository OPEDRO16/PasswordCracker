package PasswordCracker_Java;

import java.security.MessageDigest;
import java.util.Arrays;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class ForkJoinMain {
    private static final long THRESHOLD = 20_000;

    static class CrackTask extends RecursiveTask<Boolean> {
        private final long start;
        private final long end;
        private final byte[] targetHash;
        private final int length;
        private final String charset;

        public CrackTask(long start, long end, byte[] targetHash, int length, String charset) {
            this.start = start;
            this.end = end;
            this.targetHash = targetHash;
            this.length = length;
            this.charset = charset;
        }

        @Override
        protected Boolean compute(){
            //Caso Base: trabalho pequeno e suf para uma computação direta
            if ((end - start) <= THRESHOLD ) {
                try {
                    MessageDigest md = MessageDigest.getInstance("SHA-256");
                    for (long i = start; i < end; i++){
                        String candidate = Hasher.indexToString(i,length,charset);
                        if (Arrays.equals(Hasher.hashSHA256(candidate, md), targetHash)) {
                            return true;
                        }
                    }
                } catch (Exception e) {
                    return false;
                }
                return false;
            }

            //Fork
            long mid = start + (end - start)/2;
            CrackTask leftTask = new CrackTask(start, mid, targetHash, length, charset);
            CrackTask rightTask = new CrackTask(mid, end, targetHash, length, charset);

            leftTask.fork();
            boolean rightResult = rightTask.compute();
            boolean leftResult = leftTask.join();

            return leftResult || rightResult;
        }
    }

    public static void main(String[] args) throws Exception {
        String targetPassword = "code";
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] targetHash = md.digest(targetPassword.getBytes());

        String activeCharset = Hasher.CHARSET_BASIC;
        int length = 4;
        long totalCombinations = (long) Math.pow(activeCharset.length(), length);

        int repetitions = 30;
        int warmupRuns = 5;
        long[] executionTimes = new long[repetitions];

        ForkJoinPool pool = ForkJoinPool.commonPool();

        System.out.println("A iniciar benchmark Fork/Join em Java (" + pool.getParallelism() + " threads na pool)...");

        for (int i = 0; i < warmupRuns + repetitions; i++) {
            long startTime = System.nanoTime();
            CrackTask mainTask = new CrackTask(0, totalCombinations, targetHash, length, activeCharset);
            boolean found = pool.invoke(mainTask);

            long endTime = System.nanoTime();

            if (i >= warmupRuns) {
                executionTimes[i - warmupRuns] = endTime - startTime;
            } else {
                System.out.println("Warm-up run " + (i+1) + " descartada.");
            }
        }

        Arrays.sort(executionTimes);
        long medianTime = executionTimes[repetitions/2];
        System.out.println("\n--- Resultado Java Fork/Join ---");
        System.out.println("Tempo Mediano (ns): " + medianTime);
        System.out.println("Tempo Mediano (ms): " + (medianTime/1_000_000.0));
    }
}
