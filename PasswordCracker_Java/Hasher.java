package PasswordCracker_Java;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

public class Hasher {
    //Level 1: Basic charset (lowercase letters and digits)
    public static final String CHARSET_BASIC = "abcdefghijklmnopqrstuvwxyz0123456789";
    public static final String CHARSET_MEDIUM = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
    public static final String CHARSET_COMPLEX = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*()-_=+[]{}|;:',.<>?";

    public static String indexToString(long index, int lenght, String charset) {
        char[] result = new char[lenght];
        int base = charset.length();
        for (int i = lenght - 1; i >= 0; i--) {
            result[i] = charset.charAt((int) (index % base));
            index /= base;
        }
        return new String(result);
    }

    public static byte[] hashSHA256(String input, MessageDigest digest) {
        return digest.digest(input.getBytes(StandardCharsets.UTF_8));
    }
}
