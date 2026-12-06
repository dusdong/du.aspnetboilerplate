using System.Text.Json;
using NuGet.Versioning;

var options = new JsonSerializerOptions(JsonSerializerDefaults.Web);
var request = JsonSerializer.Deserialize<Request>(Console.OpenStandardInput(), options)!;
var ranges = new Dictionary<string, VersionRange>(StringComparer.Ordinal);
var invalidRanges = new List<string>();
foreach (var text in request.Ranges)
{
    if (VersionRange.TryParse(text, allowFloating: false, out var range))
        ranges.Add(text, range);
    else
        invalidRanges.Add(text);
}

var matched = new List<Check>();
var invalidVersions = new List<string>();
foreach (var (text, checks) in request.Versions)
{
    if (!NuGetVersion.TryParse(text, out var version))
    {
        invalidVersions.Add(text);
        continue;
    }

    foreach (var candidate in checks)
    {
        if (ranges.TryGetValue(candidate, out var range) && range.Satisfies(version))
            matched.Add(new Check(text, candidate));
    }
}

Console.WriteLine(JsonSerializer.Serialize(new { invalidRanges, invalidVersions, matched }, options));

record Request(string[] Ranges, Dictionary<string, string[]> Versions);
record Check(string Version, string Range);
