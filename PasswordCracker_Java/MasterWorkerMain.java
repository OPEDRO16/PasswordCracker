package PasswordCracker_Java;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class MasterWorkerMain {
    public record Task(long start, long end) {}

    public static final Task POISON_PILL = new Task(-1, -1);
    public static final AtomicBoolean found = new AtomicBoolean(false);

    public static void main(String[] args) throws Exception {
        String targetPassword = "code";
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] targetHash = md.digest(targetPassword.getBytes(StandardCharsets.UTF_8));

        String activeCharset = Hasher.CHARSET_BASIC;
        int length = 4;
        long totalCombinations = (long) Math.pow(activeCharset.length(), length);

        int numWorkers = Runtime.getRuntime().availableProcessors(); // nº de cores/threads da máquina
        long chunkSize = 50_000; // Tamanho do bloco de pesquisa

        int repetitions = 30;
        int warmupRuns = 5;
        long[] executionTimes = new long[repetitions];

        System.out.println("A iniciar benchmark Master/Worker em Java (" + numWorkers + " workers)...");

        for (int i = 0; i < warmupRuns + repetitions; i++) {
            long startTime = System.nanoTime();
            search(targetHash, length, activeCharset, totalCombinations, numWorkers, chunkSize);
            long endTime = System.nanoTime();

            if (i >= warmupRuns) {
                executionTimes[i - warmupRuns] = endTime - startTime;
            }
        }

        Arrays.sort(executionTimes);
        long medianTime = executionTimes[repetitions / 2];
        System.out.println("Tempo Mediano (ns): " + medianTime);
        System.out.println("Tempo Mediano (ms): " + (medianTime / 1_000_000.0));
    }

    public static boolean search(byte[] targetHash, int length, String charset, long totalCombinations,
                                        int numWorkers, long chunkSize) throws InterruptedException {

        found.set(false);
        BlockingQueue<Task> taskQueue = new LinkedBlockingDeque<>(100);
        List<Thread> workerThreads = new ArrayList<>(numWorkers);

        // Arrancar workers
        for (int i = 0; i < numWorkers; i++) {
            Thread worker = new Thread(new Worker(taskQueue, targetHash, length, charset));
            workerThreads.add(worker);
            worker.start();
        }

        // Master: dividir e distribuir tarefas pela fila com verificação de cancelamento
        for (long start = 0; start < totalCombinations; start += chunkSize) {
            if (found.get()) break;
            long end = Math.min(start + chunkSize, totalCombinations);
            Task task = new Task(start, end);
            while (!found.get()) {
                if (taskQueue.offer(task, 5, TimeUnit.MILLISECONDS)) {
                    break;
                }
            }
        }

        // Poison Pill para cada worker (apenas necessario caso a password nao tenha sido encontrada)
        if (!found.get()) {
            for (int i = 0; i < numWorkers; i++) {
                while (!found.get()) {
                    if (taskQueue.offer(POISON_PILL, 10, TimeUnit.MILLISECONDS)) {
                        break;
                    }
                }
            }
        }

        // Aguardar conclusão de todos os workers
        for (Thread thread : workerThreads) {
            thread.join();
        }

        return found.get();
    }

    static class Worker implements Runnable {
        private final BlockingQueue<Task> queue;
        private final byte[] targetHash;
        private final int length;
        private final String charset;

        public Worker(BlockingQueue<Task> queue, byte[] targetHash, int length, String charset) {
            this.queue = queue;
            this.targetHash = targetHash;
            this.length = length;
            this.charset = charset;
        }

        @Override
        public void run() {
            try {
                MessageDigest md = MessageDigest.getInstance("SHA-256");
                while (!found.get()) {
                    Task task = queue.poll(10, TimeUnit.MILLISECONDS);
                    if (task == null) {
                        if (found.get()) break;
                        continue;
                    }

                    if (task.start() == -1 && task.end() == -1) { // Poison Pill
                        break;
                    }

                    // Processar bloco
                    for (long i = task.start(); i < task.end(); i++) {
                        // Checkpoint dentro do ciclo
                        if (found.get()) break;

                        String candidate = Hasher.indexToString(i, length, charset);
                        if (Arrays.equals(Hasher.hashSHA256(candidate, md), targetHash)) {
                            found.set(true);
                            break;
                        }
                    }
                }
            } catch (Exception e) {
                Thread.currentThread().interrupt();
            }
        }
    }
}
