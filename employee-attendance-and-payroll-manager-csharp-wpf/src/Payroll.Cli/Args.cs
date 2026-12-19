namespace Payroll.Cli;

/// <summary>Minimal "command --key value" parser.</summary>
internal sealed class Args
{
    private readonly Dictionary<string, string> _options = new(StringComparer.OrdinalIgnoreCase);

    public string Command { get; }

    public Args(string[] argv)
    {
        Command = argv.Length > 0 && !argv[0].StartsWith("--") ? argv[0].ToLowerInvariant() : "help";
        for (var i = Command == "help" ? 0 : 1; i < argv.Length; i++)
        {
            if (!argv[i].StartsWith("--")) throw new ArgumentException($"Unexpected argument '{argv[i]}'.");
            var key = argv[i][2..];
            var value = i + 1 < argv.Length && !argv[i + 1].StartsWith("--") ? argv[++i] : "true";
            _options[key] = value;
        }
    }

    public string Get(string key, string fallback) => _options.TryGetValue(key, out var v) ? v : fallback;

    public string? Get(string key) => _options.TryGetValue(key, out var v) ? v : null;
}
