package PasswordCracker_Java;

import java.security.MessageDigest;
import java.util.Arrays;

public class Main {
    public static void main(String[] args) throws Exception {
        boolean x;

        String targetPassword = "code";
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] targetHash = md.digest(targetPassword.getBytes());

        //mudar charset para testar diferentes níveis de complexidade
        String activeCharset = Hasher.CHARSET_BASIC; 

        int repetitions = 30;
        int warmupRuns = 5;

        long[] executionTimes = new long[repetitions];
        
        for (int i = 0; i < warmupRuns + repetitions; i++) {
            long startTime = System.nanoTime();
            boolean found = runSearch(targetHash, 4, activeCharset);
            long endTime = System.nanoTime();
            if (i >= warmupRuns) {
                executionTimes[i - warmupRuns] = endTime - startTime;
            }
            x = found;
        }

        Arrays.sort(executionTimes);
        long medianTime = executionTimes[repetitions / 2];
        System.out.println("Tempo médio de execução: " + medianTime + " nanosegundos");
        System.out.println("Tempo médio de execução: " + medianTime / 1_000_000.0 + " microsegundos");
    }

    private static boolean runSearch(byte[] targetHash, int length, String charset) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        //o nº de combinaçoes adapta-se à base do charset escolhido
        long totalCombinations = (long) Math.pow(charset.length(),length);

        for (long i = 0; i < totalCombinations; i++){
            String candidate = Hasher.indexToString(i,length,charset);
            if (Arrays.equals(Hasher.hashSHA256(candidate, md),targetHash)){
                return true;
            }
        }
        return false;
    }
}
