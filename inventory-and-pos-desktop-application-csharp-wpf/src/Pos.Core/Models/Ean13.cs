namespace Pos.Core.Models;

/// <summary>EAN-13 barcode check digit maths.</summary>
public static class Ean13
{
    /// <summary>Check digit for the first 12 digits.</summary>
    public static int CheckDigit(string first12)
    {
        if (first12.Length != 12 || !first12.All(char.IsAsciiDigit))
            throw new ArgumentException("Expected 12 digits.", nameof(first12));
        var sum = 0;
        for (var i = 0; i < 12; i++)
            sum += (first12[i] - '0') * (i % 2 == 0 ? 1 : 3);
        return (10 - sum % 10) % 10;
    }

    public static string Complete(string first12) => first12 + CheckDigit(first12);

    public static bool IsValid(string code) =>
        code.Length == 13 && code.All(char.IsAsciiDigit) && CheckDigit(code[..12]) == code[12] - '0';
}
