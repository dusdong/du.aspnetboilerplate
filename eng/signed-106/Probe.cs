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

GlobalConfiguration.Configuration.UseInMemoryStorage();
using (var server = new BackgroundJobServer(new BackgroundJobServerOptions { WorkerCount = 1 }))
{
    BackgroundJob.Enqueue(() => CheckJob.Run());
    await CheckJob.Done.Task.WaitAsync(TimeSpan.FromSeconds(30));
}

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
if (loaded.Any(x => x.name == "OpenTelemetry.Instrumentation.Hangfire"))
    throw new Exception("加载了预览插桩。");

using var receipt = new FileStream(args[0], FileMode.CreateNew);
JsonSerializer.Serialize(receipt, new
{
    os = RuntimeInformation.OSDescription, arch = RuntimeInformation.ProcessArchitecture.ToString(),
    runtime = RuntimeInformation.FrameworkDescription, page.Id, sql, cleaned, mapped = list.Count,
    job = CheckJob.Done.Task.IsCompletedSuccessfully, loaded
});

public static class CheckJob
{
    public static TaskCompletionSource Done { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
    public static void Run() => Done.TrySetResult();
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
