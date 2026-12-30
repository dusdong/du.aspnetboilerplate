// 每个进程只编译一个场景，程序集由实际调用自然加载。
using System.Reflection;
using System.Runtime.InteropServices;
using System.Runtime.Loader;
using System.Security.Cryptography;
using System.Text.Json;
#if REDIS || REQUEST || ROLLBACK || FILTERS || PERSISTENCE
using Abp;
using Abp.Modules;
using Abp.Dependency;
using Abp.Configuration.Startup;
using Abp.Domain.Uow;
#endif
#if REQUEST || LOGGING || DATE || PKCE
using Microsoft.AspNetCore.Http;
#endif
#if ROLLBACK || FILTERS || PERSISTENCE || PKCE
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
#endif
#if PERMISSIONS || FILTERS || PERSISTENCE
using Abp.Authorization.Users;
using Abp.Authorization.Roles;
using Abp.MultiTenancy;
#endif
#if CLIENT || PERSISTENCE
using Abp.OpenIddict.Applications;
#endif
#if COLLECTION || PROJECTION
using AutoMapper;
using AutoMapper.EquivalencyExpression;
using AutoMapper.QueryableExtensions;
#endif
#if REDIS
using Abp.Runtime.Caching.Redis;
using Microsoft.Extensions.Options;
using StackExchange.Redis;
#elif TENANTS
using Abp.MultiTenancy;
#elif REQUEST
using Abp.AspNetCore.Uow;
using Abp.Web.Models;
using Microsoft.Extensions.Options;
#elif ROLLBACK
using Abp.Domain.Entities;
#elif HTML
using Abp.HtmlSanitizer;
using Abp.HtmlSanitizer.Configuration;
#elif LOGGING
using Abp.Serilog;
using Castle.Core.Logging;
using Microsoft.Extensions.Options;
#elif DATE
using Microsoft.AspNetCore.Mvc.ModelBinding;
#elif PERSISTENCE
using Abp.OpenIddict.EntityFrameworkCore;
#elif PKCE
using System.Net.Http.Json;
using System.Security.Claims;
using System.Text;
using Abp.AspNetCore.OpenIddict.Claims;
using Abp.Runtime.Security;
using Microsoft.AspNetCore;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.DataProtection;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.WebUtilities;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using OpenIddict.Abstractions;
using OpenIddict.Server.AspNetCore;
using static OpenIddict.Abstractions.OpenIddictConstants;
#endif

static void Check(bool success, string step)
{
    if (!success) throw new InvalidOperationException(step);
}

#if REDIS || REQUEST || ROLLBACK || FILTERS || PERSISTENCE
using var ioc = new IocManager();
using var bootstrap = AbpBootstrapper.Create<ConsumerModule>(x => x.IocManager = ioc);
bootstrap.Initialize();
#endif
#if REDIS
const string scenario = "REDIS";
var storage = (MemoryDatabase)DispatchProxy.Create<IDatabase, MemoryDatabase>();
var normalizer = new AbpRedisCacheKeyNormalizer(Options.Create(new AbpRedisCacheOptions { KeyPrefix = "probe-" }));
using var cache = new AbpRedisCache("Local", storage, new DefaultRedisCacheSerializer(), normalizer,
    ioc.Resolve<IMultiTenancyConfig>());
cache.Set("key", 42);
var key = storage.Values.Keys.Single();
Check(cache.TryGetValue("key", out var value) && (int)value == 42 && key == "n:Local,c:probe-key", "Redis 键或值不符");
cache.Remove("key");
Check(!cache.TryGetValue("key", out _) && storage.Values.Count == 0, "Redis 删除未生效");
var call = new { key, value, remaining = storage.Values.Count, operations = storage.Operations };
#elif TENANTS
const string scenario = "TENANTS";
// 仅核实体和独立序列化回读，数据库与租户隔离另验。
var tenants = new[] { 1, 2 }.Select(id =>
    new Tenant { Id = id, Name = $"tenant{id}", TenancyName = $"tenant{id}" }).ToArray();
var call = JsonSerializer.Deserialize<Tenant[]>(JsonSerializer.Serialize(tenants))
    .Select(t => new { t.Id, t.Name, t.TenancyName }).ToArray();
Check(call.Length == 2 && call.Select((t, i) =>
    t.Id == i + 1 && t.Name == $"tenant{i + 1}" && t.TenancyName == $"tenant{i + 1}").All(ok => ok), "租户标识或名称不符");
#elif REQUEST
const string scenario = "REQUEST";
var units = ioc.Resolve<IUnitOfWorkManager>();
var context = new DefaultHttpContext();
context.Request.Path = "/state";
var events = new List<string>();
IActiveUnitOfWork captured = null;
var middleware = new AbpUnitOfWorkMiddleware(request =>
{
    captured = units.Current;
    if (captured == null || captured.IsDisposed || request != context)
        throw new InvalidOperationException("请求内工作单元不符");
    captured.Completed += (_, _) => events.Add("completed");
    captured.Disposed += (_, _) => events.Add("disposed");
    request.Items["response"] = new AjaxResponse<string>("active");
    return Task.CompletedTask;
}, units, Options.Create(new UnitOfWorkMiddlewareOptions { Filter = request => request.Request.Path == "/state" }));
await middleware.Invoke(context).WaitAsync(TimeSpan.FromSeconds(15));
var state = (AjaxResponse<string>)context.Items["response"];
Check(state.Success && state.Result == "active" && captured.IsDisposed && units.Current == null
    && events.SequenceEqual(["completed", "disposed"]), "请求工作单元未按序结束");
var call = new { state.Result, state.Success, captured.IsDisposed, events };
#elif AJAX
const string scenario = "AJAX";
var response = new Abp.Web.Models.AjaxResponse<string>("ok");
Check(response.Success && response.Result == "ok" && response.Error == null, "成功响应");
var call = new { response.Success, response.Result };
#elif COLLECTION || PROJECTION
var config = new MapperConfiguration(cfg =>
{
    cfg.AddCollectionMappers();
    cfg.CreateMap<Row, View>().EqualityComparison((a, b) => a.Id == b.Id);
});
config.AssertConfigurationIsValid();
var mapper = config.CreateMapper();
var target = new View { Id = 2, Name = "old" };
var rows = new[] { new Row { Id = 2, Name = "a" }, new Row { Id = 3, Name = "b" } };
#if COLLECTION
const string scenario = "COLLECTION";
var list = new List<View> { target, new() { Id = 99 } };
mapper.Map(rows.ToList(), list);
Check(list.Count == 2 && list.Single(x => x.Id == 2) == target && target.Name == "a"
    && list.Single(x => x.Id == 3).Name == "b", "原位更新、插入与移除");
var call = list;
#else
const string scenario = "PROJECTION";
var adapter = new Abp.AutoMapper.AutoMapperObjectMapper(mapper);
var call = rows.AsQueryable().ProjectTo<View>(config).ToArray();
Check(ReferenceEquals(adapter.Map(rows[0], target), target) && target.Name == "a"
    && call.Select(x => x.Name).SequenceEqual(["a", "b"]), "映射与查询投影");
#endif
#elif ROLLBACK || FILTERS || PERSISTENCE
var units = ioc.Resolve<IUnitOfWorkManager>();
using var handle = units.Begin();
using var connection = new SqliteConnection("Data Source=:memory:");
connection.Open();
using var db = new TestDb(new DbContextOptionsBuilder<TestDb>().UseSqlite(connection).Options)
{
    CurrentUnitOfWorkProvider = ioc.Resolve<ICurrentUnitOfWorkProvider>(),
    MultiTenancyConfig = ioc.Resolve<IMultiTenancyConfig>()
};
db.Database.EnsureCreated();
#if ROLLBACK
const string scenario = "ROLLBACK";
db.Rows.Add(new Row { Id = 1 });
db.SaveChanges();
using (var tx = db.Database.BeginTransaction())
{
    db.Rows.Remove(db.Rows.Single());
    db.SaveChanges();
    Check(!db.Rows.Any() && db.Rows.IgnoreQueryFilters().Single().IsDeleted, "软删除过滤");
    tx.Rollback();
}
db.ChangeTracker.Clear();
var call = db.Rows.Single().Id;
Check(call == 1, "事务回滚");
#elif FILTERS
const string scenario = "FILTERS";
foreach (var id in new[] { 1, 2 })
{
    db.Tenants.Add(new Tenant { Id = id, Name = $"tenant{id}", TenancyName = $"tenant{id}" });
    var user = new User { Id = id, TenantId = id, UserName = "reader", Name = "Local", Surname = "Test",
        Password = "disabled", EmailAddress = "local@example.invalid" };
    user.SetNormalizedNames();
    db.Users.Add(user);
    db.UserPermissions.Add(new UserPermissionSetting { UserId = id, TenantId = id,
        Name = "Local.Read", IsGranted = id == 1 });
}
db.SaveChanges();
db.ChangeTracker.Clear();
var call = new List<int>();
foreach (var id in new[] { 1, 2 })
{
    using var scope = units.Current.SetTenantId(id);
    var user = db.Users.Single();
    var permission = db.UserPermissions.Single();
    Check(user.Id == id && user.NormalizedUserName == "READER" && permission.UserId == user.Id
        && permission.IsGranted == (id == 1), "租户权限隔离");
    call.Add(user.TenantId.Value);
    db.Users.Remove(user);
    db.SaveChanges();
    Check(!db.Users.Any() && db.Users.IgnoreQueryFilters().Count() == 2, "软删除过滤");
}
Check(call.SequenceEqual([1, 2]), "租户回读");
#else
const string scenario = "PERSISTENCE";
db.Set<OpenIddictApplication>().Add(new(Guid.NewGuid()) { ClientId = "local" });
db.SaveChanges();
db.ChangeTracker.Clear();
var call = db.Set<OpenIddictApplication>().Single().ClientId;
Check(call == "local", "客户端回读");
#endif
handle.Complete();
#elif LDAP
const string scenario = "LDAP";
var call = new Abp.Zero.Ldap.Configuration.LdapSettingProvider().GetSettingDefinitions(null)
    .Single(x => x.Name == Abp.Zero.Ldap.Configuration.LdapSettingNames.IsEnabled).DefaultValue;
Check(call == "false", "LDAP 默认关闭");
#elif PERMISSIONS
const string scenario = "PERMISSIONS";
var call = new[] { 1, 2 }.Select(id =>
{
    var user = new User { Id = id, TenantId = id, UserName = "reader", EmailAddress = "local@example.invalid",
        Permissions = [new UserPermissionSetting { UserId = id, TenantId = id, Name = "Local.Read", IsGranted = id == 1 }] };
    user.SetNormalizedNames();
    var permission = user.Permissions.Single(x => x.UserId == user.Id && x.TenantId == user.TenantId);
    return new { user.TenantId, user.NormalizedUserName, permission.IsGranted };
}).ToArray();
Check(call.All(x => x.NormalizedUserName == "READER") && call[0].IsGranted && !call[1].IsGranted,
    "同名用户的租户权限记录");
#elif ROUNDING
const string scenario = "ROUNDING";
var call = new[] { 1.234m, 1.235m }.Select(x => Abp.Extensions.DecimalExtension.Round(x, 2)).ToArray();
Check(call.SequenceEqual([1.23m, 1.24m]), "舍入边界");
#elif HTML
const string scenario = "HTML";
var call = new List<string>();
foreach (var keep in new[] { true, false })
{
    var dto = new Content();
    new Cleaner(new HtmlSanitizerConfiguration { KeepChildNodes = keep }).Clean(dto);
    Check(dto.Body == (keep ? "<b>ok</b>child" : "<b>ok</b>") && dto.Raw == Content.Input, "清洗与跳过属性");
    call.Add(dto.Body);
}
#elif LOGGING
const string scenario = "LOGGING";
var middleware = new AbpSerilogMiddleware(Options.Create(new AbpAspNetCoreSerilogOptions()),
    Abp.Runtime.Session.NullAbpSession.Instance);
var sink = new Sink();
await middleware.InvokeAsync(new DefaultHttpContext { RequestServices = sink }, _ => Task.CompletedTask);
var call = sink.Messages;
Check(call.SequenceEqual(["HttpRequestCompleted"]), "请求完成日志");
#elif CLIENT
const string scenario = "CLIENT";
var id = Guid.NewGuid();
var app = new OpenIddictApplication(id) { ClientId = "local" };
var call = app.ClientId;
Check(call == "local" && app.Id == id, "本地客户端标识");
#elif PKCE
const string scenario = "PKCE";
var call = await TokenServer.Run();
Check(call.SequenceEqual([302, 200, 200]), "授权码交换与刷新");
#elif IDENTITY
const string scenario = "IDENTITY";
var table = new Abp.SqlSugar.Attributes.SugarTableExAttribute("Local");
Check(!table.IsIdentitySet, "未设置自增");
table.IsIdentity = false;
var call = new { table.IsIdentitySet, table.IsIdentity };
Check(call.IsIdentitySet && !call.IsIdentity, "显式关闭自增");
#elif DATE
const string scenario = "DATE";
var context = new DefaultModelBindingContext
{
    ModelName = "date", ModelMetadata = new EmptyModelMetadataProvider().GetMetadataForType(typeof(DateTime)),
    ModelState = new ModelStateDictionary(),
    ValueProvider = new QueryStringValueProvider(BindingSource.Query,
        new QueryCollection(new Dictionary<string, Microsoft.Extensions.Primitives.StringValues> { ["date"] = "2026-12-26" }),
        System.Globalization.CultureInfo.InvariantCulture)
};
await new Abp.WebApi.Controllers.Binders.ConvertDateTimeModelBinder().BindModelAsync(context);
var call = (DateTime)context.Result.Model;
Check(call == new DateTime(2026, 12, 26), "日期绑定");
#elif PAGING
const string scenario = "PAGING";
var call = new Abp.Configuration.InfrastructureSettingProvider().GetSettingDefinitions(null)
    .Single(x => x.Name == Abp.Configuration.InfrastructureSettingName.User.PageSize).DefaultValue;
Check(call == "20", "默认分页");
#else
#error 未指明单项场景
#endif

var loaded = AppDomain.CurrentDomain.GetAssemblies()
    .Where(a => !a.IsDynamic && (a.GetName().Name.StartsWith("Abp", StringComparison.Ordinal)
        || a.GetName().Name.StartsWith("AutoMapper", StringComparison.Ordinal)))
    .Select(a => new { name = a.GetName().Name, path = a.Location,
        context = AssemblyLoadContext.GetLoadContext(a)?.Name,
        sha256 = Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(a.Location))) }).ToArray();
using var output = File.Open("../execution.json", FileMode.CreateNew);
JsonSerializer.Serialize(output, new { scenario, call, loaded, runtime = RuntimeInformation.FrameworkDescription,
    os = RuntimeInformation.OSDescription, arch = RuntimeInformation.ProcessArchitecture.ToString() });

#if REDIS || REQUEST || ROLLBACK || FILTERS || PERSISTENCE
public class ConsumerModule : AbpModule
{
    public override void PreInitialize()
    {
        Configuration.BackgroundJobs.IsJobExecutionEnabled = false;
        Configuration.MultiTenancy.IsEnabled = true;
    }
}
#endif
#if REDIS
// 与整线消费者使用相同的三条 Redis 命令，同时记录调用顺序。
public class MemoryDatabase : DispatchProxy, IAbpRedisCacheDatabaseProvider
{
    public IDatabase GetDatabase() => (IDatabase)this;
    public Dictionary<string, RedisValue> Values { get; } = new();
    public List<string> Operations { get; } = new();
    protected override object Invoke(MethodInfo method, object[] args)
    {
        var key = args[0].ToString();
        Operations.Add(method.Name);
        switch (method.Name)
        {
            case "StringSet": Values[key] = (RedisValue)args[1]; return true;
            case "StringGet": return Values.GetValueOrDefault(key);
            case "KeyDelete": return Values.Remove(key);
            default: throw new NotSupportedException(method.Name);
        }
    }
}
#elif TENANTS
public class Tenant : AbpTenantBase { }
#endif
#if COLLECTION || PROJECTION
class Row { public int Id { get; set; } public string Name { get; set; } }
class View { public int Id { get; set; } public string Name { get; set; } }
#elif ROLLBACK
class Row : Entity, ISoftDelete { public bool IsDeleted { get; set; } }
class TestDb(DbContextOptions<TestDb> options) : Abp.EntityFrameworkCore.AbpDbContext(options)
{
    public DbSet<Row> Rows => Set<Row>();
}
#elif PERMISSIONS || FILTERS || PERSISTENCE
class User : AbpUser<User> { }
#if FILTERS || PERSISTENCE
class Role : AbpRole<User> { }
class Tenant : AbpTenant<User> { }
class TestDb(DbContextOptions<TestDb> options)
    : Abp.Zero.EntityFrameworkCore.AbpZeroDbContext<Tenant, Role, User, TestDb>(options)
{
#if PERSISTENCE
    protected override void OnModelCreating(ModelBuilder builder)
    {
        base.OnModelCreating(builder);
        builder.ConfigureOpenIddict();
    }
#endif
}
#endif
#elif LOGGING
class Sink : IServiceProvider
{
    public List<string> Messages { get; } = new();
    public object GetService(Type type)
    {
        if (type != typeof(ILoggerFactory)) return null;
        var factory = DispatchProxy.Create<ILoggerFactory, LogProxy>();
        var logger = DispatchProxy.Create<ILogger, LogProxy>();
        ((LogProxy)factory).Handler = (_, _) => logger;
        ((LogProxy)logger).Handler = (method, args) =>
        {
            if (method.Name != "Info") throw new NotSupportedException(method.Name);
            Messages.Add((string)args[0]);
            return null;
        };
        return factory;
    }
}
public class LogProxy : DispatchProxy
{
    public Func<MethodInfo, object[], object> Handler { get; set; }
    protected override object Invoke(MethodInfo method, object[] args) => Handler(method, args);
}
#elif HTML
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
#elif PKCE
internal static class TokenServer
{
    public static async Task<int[]> Run()
    {
        var builder = WebApplication.CreateSlimBuilder();
        builder.Logging.ClearProviders();
        builder.WebHost.UseUrls("http://127.0.0.1:0");
        builder.Services.AddDataProtection().UseEphemeralDataProtectionProvider();
        using var tokenDb = new SqliteConnection("Data Source=:memory:");
        tokenDb.Open();
        ConfigureTokens(builder.Services, tokenDb);
        await using var host = builder.Build();
        MapTokens(host);
        await host.StartAsync();
        using var client = new HttpClient(new HttpClientHandler { AllowAutoRedirect = false, UseProxy = false })
            { BaseAddress = new Uri(host.Urls.Single()), Timeout = TimeSpan.FromSeconds(15) };
        return await Tokens(host.Services, client);
    }

    // 复用整线消费者的内存存储、合成身份与回环授权流程。
    // TOKEN_METHODS
}
#endif
