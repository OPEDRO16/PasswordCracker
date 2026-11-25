package PasswordCracker_Java;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;

public class SequentialMain {
    public static void main(String[] args) throws Exception {
        String targetPassword = "code";
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] targetHash = md.digest(targetPassword.getBytes(StandardCharsets.UTF_8));
        //mudar charset para testar diferentes níveis de complexidade
        String activeCharset = Hasher.CHARSET_BASIC;
        int lenght = 4;
        long totalCombinations = (long) Math.pow(activeCharset.length(), lenght);

        int repetitions = 30;
        int warmupRuns = 5;
        long[] executionTimes = new long[repetitions];

        System.out.println("A iniciar benchmark Sequencial em Java");

        for (int i = 0; i < warmupRuns + repetitions; i++) {
            long startTime = System.nanoTime();
            search(targetHash, lenght, activeCharset, totalCombinations);
            long endTime = System.nanoTime();
            if (i >= warmupRuns) {
                executionTimes[i - warmupRuns] = endTime - startTime;
            }
        }

        Arrays.sort(executionTimes);
        long medianTime = executionTimes[repetitions / 2];
        System.out.println("Tempo médio de execução: " + medianTime + " nanosegundos");
        System.out.println("Tempo médio de execução: " + medianTime / 1_000_000.0 + " microsegundos");
    }

    private static boolean search(byte[] targetHash, int length, String charset, long totalCombinations) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");

        for (long i = 0; i < totalCombinations; i++){
            String candidate = Hasher.indexToString(i,length,charset);
            if (Arrays.equals(Hasher.hashSHA256(candidate, md),targetHash)){
                return true;
            }
        }
        return false;
    }
}
