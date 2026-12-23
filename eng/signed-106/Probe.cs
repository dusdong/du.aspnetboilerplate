// 以经典仓 Source106.Tests 的行为为准，入口只引用实包。
using System.Linq.Dynamic.Core.Exceptions;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Runtime.Loader;
using System.Security.Cryptography;
using System.Text.Json;
using Abp.Application.Services;
using Abp.Application.Services.Dto;
using Abp.Domain.Entities;
using Abp.HtmlSanitizer;
using Abp.HtmlSanitizer.Configuration;
using AutoMapper;
using AutoMapper.EquivalencyExpression;
using AutoMapper.QueryableExtensions;
using Hangfire;
using Abp.OpenTelemetry;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using OpenTelemetry.Trace;
using System.Collections.Concurrent;
using Microsoft.EntityFrameworkCore;

if (args.Length != 1) throw new ArgumentException("请指定新的 JSON 回执路径。");
var service = new QueryService();
var rows = new[] { new Row { Id = 1, Name = "b" }, new Row { Id = 2, Name = "a" },
    new Row { Id = 3, Name = "a" } }.AsQueryable();
var page = service.Page(rows).Single();
if (page.Id != 2 || service.Page(rows, "").Single().Id != 2 ||
    service.Page(rows, "Name.ToUpper() asc, Id desc").Single().Id != 2)
    throw new Exception("排序或分页不符。");
try
{
    service.Page(rows, "MissingProperty desc").ToList();
    throw new Exception("未拒绝不存在的字段。");
}
catch (ParseException) { }

var config = new MapperConfiguration(cfg =>
{
    cfg.AddCollectionMappers();
    cfg.CreateMap<Row, View>().EqualityComparison((a, b) => a.Id == b.Id);
});
config.AssertConfigurationIsValid();
var mapper = config.CreateMapper();
var target = new View { Id = 2, Name = "old" };
if (mapper.Map(page, target) != target || target.Name != "a")
    throw new Exception("对象更新未保留实例。");
target.Name = "before";
var list = new List<View> { target, new() { Id = 99 } };
mapper.Map(rows.ToList(), list);
if (list.Count != 3 || list.Single(x => x.Id == 2) != target || target.Name != "a" ||
    list.Any(x => x.Id == 99) || service.Page(rows).ProjectTo<View>(config).Single().Name != "a")
    throw new Exception("集合更新或投影异常。");
using var db = new Queries();
var sql = service.Page(db.Rows).ProjectTo<View>(config).ToQueryString();
if (!sql.Contains("ORDER BY [r].[Name], [r].[Id] DESC") || !sql.Contains("OFFSET ") || !sql.Contains("FETCH NEXT "))
    throw new Exception("查询投影未翻译预期的排序与分页。");

var cleaned = new List<string>();
foreach (var keep in new[] { true, false })
{
    var dto = new Content();
    new Cleaner(new HtmlSanitizerConfiguration { KeepChildNodes = keep }).Clean(dto);
    if (dto.Body != (keep ? "<b>ok</b>child" : "<b>ok</b>") || dto.Raw != Content.Input)
        throw new Exception("清洗、子节点或跳过属性不符。");
    cleaned.Add(dto.Body);
}

// 仅接收本进程在回环地址导出的 OTLP/HTTP 追踪。
var receiver = WebApplication.CreateSlimBuilder();
receiver.Logging.ClearProviders();
receiver.WebHost.UseUrls("http://127.0.0.1:0");
await using var app = receiver.Build();
var bodies = new ConcurrentQueue<byte[]>();
// 复用已排除的健康检查前缀，防止接收请求本身再生成跨度。
app.MapPost("/health/otlp/v1/traces", async (Microsoft.AspNetCore.Http.HttpContext context) =>
{
    using var body = new MemoryStream();
    await context.Request.Body.CopyToAsync(body);
    bodies.Enqueue(body.ToArray());
    context.Response.ContentType = "application/x-protobuf";
});
await app.StartAsync();
var settings = new ConfigurationBuilder().AddInMemoryCollection().Build();
settings["OpenTelemetry:IsEnabled"] = "true";
settings["OpenTelemetry:Service:Name"] = "PackageCheck";
settings["OpenTelemetry:Service:Version"] = "106.test";
settings["OpenTelemetry:Service:Instance"] = "isolated-local";
settings["OpenTelemetry:Otlp:Endpoint"] = app.Urls.Single() + "/health/otlp";
settings["OpenTelemetry:Otlp:Headers"] = "mode=local";
var services = new ServiceCollection();
services.AddOpenTelemetrySetup(settings, []);
using (var provider = services.BuildServiceProvider())
{
    var traces = provider.GetRequiredService<TracerProvider>();
    GlobalConfiguration.Configuration.UseInMemoryStorage();
    using (var server = new BackgroundJobServer(new BackgroundJobServerOptions { WorkerCount = 1 }))
    {
        BackgroundJob.Enqueue(() => CheckJob.Run("PrivateJobMarker"));
        await CheckJob.Done.Task.WaitAsync(TimeSpan.FromSeconds(30));
    }

    if (!traces.ForceFlush(5000)) throw new Exception("追踪导出超时。");
}
await app.StopAsync();
// OTLP Span.name 的字段号为 5，长度为 8。
var jobSpans = bodies.Sum(body => body.AsSpan().Count("\u002a\u0008Hangfire"u8));
if (jobSpans != 1 || bodies.Any(body => body.AsSpan().IndexOf("PrivateJobMarker"u8) >= 0))
    throw new Exception("作业跨度数量错误或导出了作业参数。");

var natural = AppDomain.CurrentDomain.GetAssemblies().ToHashSet();
foreach (var name in File.ReadAllLines(Path.Combine(AppContext.BaseDirectory, "assemblies.txt")))
    Assembly.Load(new AssemblyName(name));
var loaded = AppDomain.CurrentDomain.GetAssemblies()
    .Where(a => !a.IsDynamic && !string.IsNullOrEmpty(a.Location))
    .Select(a => new
    {
        name = a.GetName().Name, identity = a.FullName,
        context = AssemblyLoadContext.GetLoadContext(a)?.Name, path = a.Location,
        sha256 = Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(a.Location))),
        natural = natural.Contains(a)
    }).ToArray();
if (!loaded.Any(x => x.natural && x.name == "OpenTelemetry.Instrumentation.Hangfire"))
    throw new Exception("缺少作业插桩的实际加载记录。");

using var receipt = new FileStream(args[0], FileMode.CreateNew);
JsonSerializer.Serialize(receipt, new
{
    os = RuntimeInformation.OSDescription, arch = RuntimeInformation.ProcessArchitecture.ToString(),
    runtime = RuntimeInformation.FrameworkDescription, page.Id, sql, cleaned, mapped = list.Count,
    job = CheckJob.Done.Task.IsCompletedSuccessfully, jobSpans, loaded
});

public static class CheckJob
{
    public static TaskCompletionSource Done { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
    public static void Run(string value)
    {
        if (value == "PrivateJobMarker") Done.TrySetResult();
    }
}

class Row : Entity { public string Name { get; set; } }
class View { public int Id { get; set; } public string Name { get; set; } }

class Queries : DbContext
{
    public DbSet<Row> Rows => Set<Row>();
    protected override void OnConfiguring(DbContextOptionsBuilder options) => options.UseSqlServer();
}

class QueryService() : CrudAppServiceBase<Row, EntityDto, int, PagedAndSortedResultRequestDto, EntityDto, EntityDto>(null)
{
    public IQueryable<Row> Page(IQueryable<Row> query, string order = "Name asc, Id desc")
    {
        var input = new PagedAndSortedResultRequestDto { Sorting = order, SkipCount = 1, MaxResultCount = 1 };
        return ApplyPaging(ApplySorting(query, input), input);
    }
}

class Content
{
    public const string Input = "<b onclick='ignore()'>ok</b><unknown>child</unknown>";
    public string Body { get; set; } = Input;
    [DisableHtmlSanitizer] public string Raw { get; set; } = Input;
}

class Cleaner(HtmlSanitizerConfiguration settings) : HtmlSanitizerBase(settings, new Ganss.Xss.HtmlSanitizer())
{
    public void Clean(Content value) => SanitizeObject(value);
}
