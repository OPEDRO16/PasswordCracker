namespace PasswordCracker_CSharp;

using System.Security.Cryptography;
using System.Text;

public static class Hasher
{
    public const string CHARSET_BASIC = "abcdefghijklmnopqrstuvwxyz0123456789";
    public const string CHARSET_MEDIUM = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
    public const string CHARSET_COMPLEX = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*()-_=+[]{}|;:',.<>?";

    public static string IndexToString(long index, int length, string charset)
    {
        char[] result = new char[length];
        int baseLen = charset.Length;
        for (int i = length - 1; i >= 0; i--)
        {
            result[i] = charset[(int)(index % baseLen)];
            index /= baseLen;
        }
        return new string(result);
    }

    public static byte[] HashSHA256(string input, SHA256 sha256)
    {
        return sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
    }
}