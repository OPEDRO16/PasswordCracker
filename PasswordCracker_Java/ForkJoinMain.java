package PasswordCracker_Java;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.atomic.AtomicBoolean;

public class ForkJoinMain {
    public static final long THRESHOLD = 20_000;
    public static final AtomicBoolean found = new AtomicBoolean(false);

    private static final ThreadLocal<MessageDigest> THREAD_LOCAL_MD = ThreadLocal.withInitial(() -> {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new RuntimeException(e);
        }
    });

    public static long calculateThreshold(long totalCombinations, int numWorkers) {
        // Granularidade base de 20_000 para espaços pequenos e médios.
        // Para espaços massivos (>10^8), calcula um limiar adaptativo para evitar a criação
        // de milhões de objetos RecursiveTask, mantendo a árvore equilibrada (~1000 a 3000 tarefas).
        return Math.max(THRESHOLD, totalCombinations / ((long) numWorkers * 64L));
    }

    static class CrackTask extends RecursiveTask<Boolean> {
        private final long start;
        private final long end;
        private final byte[] targetHash;
        private final int length;
        private final String charset;
        private final long threshold;

        public CrackTask(long start, long end, byte[] targetHash, int length, String charset, long threshold) {
            this.start = start;
            this.end = end;
            this.targetHash = targetHash;
            this.length = length;
            this.charset = charset;
            this.threshold = threshold;
        }

        @Override
        protected Boolean compute() {
            // Checkpoint 1: Se outra tarefa já encontrou, abortar imediatamente
            if (found.get()) {
                return false;
            }

            // Caso Base: trabalho pequeno o suficiente para computação direta
            if ((end - start) <= threshold) {
                MessageDigest md = THREAD_LOCAL_MD.get();
                for (long i = start; i < end; i++) {
                    if (found.get()) {
                        return false;
                    }

                    String candidate = Hasher.indexToString(i, length, charset);
                    if (Arrays.equals(Hasher.hashSHA256(candidate, md), targetHash)) {
                        found.set(true);
                        return true;
                    }
                }
                return false;
            }

            // Checkpoint 3: Divisão recursiva
            long mid = start + (end - start) / 2;
            CrackTask leftTask = new CrackTask(start, mid, targetHash, length, charset, threshold);
            CrackTask rightTask = new CrackTask(mid, end, targetHash, length, charset, threshold);

            rightTask.fork();

            boolean leftResult = false;
            if (!found.get()) {
                leftResult = leftTask.compute();
            }

            boolean rightResult = false;
            // Correção de cancelamento: se encontrou localmente OU globalmente noutra thread,
            // cancela a tarefa direita em vez de fazer join desnecessário
            if (leftResult || found.get()) {
                rightTask.cancel(true);
            } else {
                try {
                    rightResult = rightTask.join();
                } catch (Exception ignored) {
                    // CancellationException caso a rightTask tenha sido cancelada
                }
            }

            return leftResult || rightResult || found.get();
        }
    }

    public static void main(String[] args) throws Exception {
        String targetPassword = "code";
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] targetHash = md.digest(targetPassword.getBytes(StandardCharsets.UTF_8));

        String activeCharset = Hasher.CHARSET_BASIC;
        int length = 4;
        long totalCombinations = (long) Math.pow(activeCharset.length(), length);

        int repetitions = 30;
        int warmupRuns = 5;
        long[] executionTimes = new long[repetitions];

        int numWorkers = Runtime.getRuntime().availableProcessors();
        ForkJoinPool pool = new ForkJoinPool(numWorkers);

        for (int i = 0; i < warmupRuns + repetitions; i++) {
            long startTime = System.nanoTime();
            search(targetHash, length, activeCharset, totalCombinations, pool);
            long endTime = System.nanoTime();

            if (i >= warmupRuns) {
                executionTimes[i - warmupRuns] = endTime - startTime;
            }
        }

        pool.shutdown();
        Arrays.sort(executionTimes);
        long medianTime = executionTimes[repetitions / 2];
        System.out.println("Tempo Mediano (ns): " + medianTime);
        System.out.println("Tempo Mediano (ms): " + (medianTime / 1_000_000.0));
    }

    public static boolean search(byte[] targetHash, int length, String charset, long totalCombinations, ForkJoinPool pool) {
        found.set(false);
        int numWorkers = pool != null ? pool.getParallelism() : Runtime.getRuntime().availableProcessors();
        long threshold = calculateThreshold(totalCombinations, numWorkers);
        CrackTask mainTask = new CrackTask(0, totalCombinations, targetHash, length, charset, threshold);
        pool.invoke(mainTask);
        return found.get();
    }
}
