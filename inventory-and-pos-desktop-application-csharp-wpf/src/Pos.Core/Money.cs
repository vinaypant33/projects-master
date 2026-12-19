namespace Pos.Core;

public static class Money
{
    public static decimal Round(decimal value) => Math.Round(value, 2, MidpointRounding.AwayFromZero);

    /// <summary>
    /// Splits <paramref name="amount"/> across the weights in whole paise so the
    /// parts add up exactly (largest-remainder method).
    /// </summary>
    public static decimal[] Allocate(decimal amount, IReadOnlyList<decimal> weights)
    {
        var parts = new decimal[weights.Count];
        var total = weights.Sum();
        if (weights.Count == 0 || total <= 0 || amount == 0) return parts;

        var paise = (long)Math.Round(amount * 100, MidpointRounding.AwayFromZero);
        var raw = weights.Select(w => paise * w / total).ToArray();
        var floor = raw.Select(r => (long)Math.Floor(r)).ToArray();
        var left = paise - floor.Sum();
        foreach (var i in Enumerable.Range(0, raw.Length).OrderByDescending(i => raw[i] - floor[i]).ThenBy(i => i))
        {
            if (left <= 0) break;
            floor[i]++;
            left--;
        }
        for (var i = 0; i < parts.Length; i++) parts[i] = floor[i] / 100m;
        return parts;
    }
}
