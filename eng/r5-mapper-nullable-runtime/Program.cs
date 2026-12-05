using System.Runtime.InteropServices;
using System.Runtime.Loader;
using System.Security.Cryptography;
using System.Text.Json;
using AutoMapper;

MapperConfiguration? configuration = null;
IMapper? mapper = null;

var cases = new[] { Observe("1", 1), Observe(null, null) };
var loaded = AssemblyLoadContext.All
    .SelectMany(context => context.Assemblies
        .Where(assembly => assembly.GetName().Name == "AutoMapper")
        .Select(assembly => new
        {
            Context = context.Name,
            assembly.FullName,
            assembly.Location,
            ModuleVersionId = assembly.ManifestModule.ModuleVersionId,
            Sha256 = Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(assembly.Location)))
        }))
    .ToArray();

Console.WriteLine(JsonSerializer.Serialize(new
{
    Environment.ProcessId,
    RuntimeInformation.OSDescription,
    OSArchitecture = RuntimeInformation.OSArchitecture.ToString(),
    ProcessArchitecture = RuntimeInformation.ProcessArchitecture.ToString(),
    RuntimeInformation.RuntimeIdentifier,
    RuntimeInformation.FrameworkDescription,
    RuntimeVersion = Environment.Version,
    AppContext.TargetFrameworkName,
    CoreLib = typeof(object).Assembly.Location,
    Loaded = loaded,
    Cases = cases
}, new JsonSerializerOptions { WriteIndented = true }));

return cases.All(result => result.Matches) ? 0 : 1;

Observation Observe(string? input, int? expected)
{
    var stage = "MapperConfiguration";
    try
    {
        // 复用构造成功的配置。构造失败时，另一例仍独立尝试同一份配置。
        configuration ??= new MapperConfiguration(cfg =>
        {
            cfg.CreateMap<SourceObject, DestObject>()
                .ForMember(dest => dest.MyValue, opt =>
                {
                    opt.MapFrom(src => src.MyValue.ExtractInt());
                    opt.MapAtRuntime();
                });
        });

        stage = "CreateMapper";
        mapper ??= configuration.CreateMapper();

        stage = "Map";
        var result = mapper.Map<SourceObject, DestObject>(new SourceObject { MyValue = input });

        stage = "ReadDestination";
        var value = result.MyValue;
        return new Observation(input, expected, value, true, value == expected, stage, null, null);
    }
    catch (Exception exception)
    {
        return new Observation(input, expected, null, false, false, stage,
            exception.GetType().FullName, exception.ToString());
    }
}

sealed class SourceObject
{
    public string? MyValue { get; set; }
}

sealed class DestObject
{
    public int? MyValue { get; set; }
}

static class NullableExtensionMethodHelpers
{
    public static int ExtractInt(this string? str) => int.Parse(str!);
}

sealed record Observation(string? Input, int? Expected, int? Value, bool HasResult, bool Matches,
    string Stage, string? ExceptionType, string? Exception);
