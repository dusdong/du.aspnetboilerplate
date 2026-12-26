using System.Net.Http.Json;
using System.Net.WebSockets;
using System.Reflection;
using System.Security.Claims;
using System.Text;
using System.Text.Json;
using Abp;
using Abp.AspNetCore.OpenIddict.Claims;
using Abp.AspNetCore.SignalR.Hubs;
using Abp.Authorization.Roles;
using Abp.Authorization.Users;
using Abp.Castle.Logging.Log4Net;
using Abp.Configuration.Startup;
using Abp.Dependency;
using Abp.Domain.Uow;
using Abp.Hangfire;
using Abp.Modules;
using Abp.MultiTenancy;
using Abp.OpenIddict.Applications;
using Abp.OpenIddict.EntityFrameworkCore;
using Abp.Runtime.Caching.Redis;
using Abp.Runtime.Security;
using Abp.Web.Models;
using Abp.Zero.EntityFrameworkCore;
using Hangfire;
using Microsoft.AspNetCore;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.DataProtection;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc.ModelBinding;
using Microsoft.AspNetCore.WebUtilities;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OpenIddict.Abstractions;
using OpenIddict.Server.AspNetCore;
using StackExchange.Redis;
using static OpenIddict.Abstractions.OpenIddictConstants;

public class ConsumerModule : AbpModule
{
    public override void PreInitialize()
    {
        Configuration.BackgroundJobs.IsJobExecutionEnabled = false;
        Configuration.MultiTenancy.IsEnabled = true;
    }

    public override void Initialize() => IocManager.Register<SessionProbe>();
}

public class SessionProbe(IUnitOfWorkManager units)
{
    public int? Tenant => units.Current?.GetTenantId();
}

public class EchoHub : AbpHubBase
{
    public string Echo(string text) => Context.ConnectionId + ":" + text;
}

class User : AbpUser<User> { }
class Role : AbpRole<User> { }
class Tenant : AbpTenant<User> { }

class TestDb(DbContextOptions<TestDb> options) : AbpZeroDbContext<Tenant, Role, User, TestDb>(options)
{
    protected override void OnModelCreating(ModelBuilder builder)
    {
        base.OnModelCreating(builder);
        builder.ConfigureOpenIddict();
    }
}

// 仅替代 Redis 服务端的三个命令，规范化、缓存适配器和序列化均使用候选包。
public class MemoryDatabase : DispatchProxy, IAbpRedisCacheDatabaseProvider
{
    public IDatabase GetDatabase() => (IDatabase)this;
    public Dictionary<string, RedisValue> Values { get; } = new();
    protected override object Invoke(MethodInfo method, object[] args)
    {
        var key = args[0].ToString();
        switch (method.Name)
        {
            case "StringSet": Values[key] = (RedisValue)args[1]; return true;
            case "StringGet": return Values.GetValueOrDefault(key);
            case "KeyDelete": return Values.Remove(key);
            default: throw new NotSupportedException(method.Name);
        }
    }
}

public class LocalJob : Abp.BackgroundJobs.IBackgroundJob<int>
{
    public static TaskCompletionSource<int> Result { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
    public void Execute(int value) => Result.TrySetResult(value);
}

internal static class Scenarios
{
    private static void Check(bool success, string step)
    {
        if (!success) throw new InvalidOperationException(step);
    }

    public static async Task<object> Run(AutoMapper.IMapper mapper)
    {
        using var ioc = new IocManager();
        using var bootstrap = AbpBootstrapper.Create<ConsumerModule>(x => x.IocManager = ioc);
        bootstrap.Initialize();
        var units = ioc.Resolve<IUnitOfWorkManager>();
        var session = ioc.Resolve<SessionProbe>();
        int completed = 0;
        int[] tenants;
        using (var handle = units.Begin())
        {
            units.Current.Completed += (_, _) => completed++;
            tenants = Database(ioc, units, session);
            handle.Complete();
        }
        Check(completed == 1 && units.Current == null, "工作单元结束");
        var adapter = new Abp.AutoMapper.AutoMapperObjectMapper(mapper);
        var view = new View();
        Check(ReferenceEquals(view, adapter.Map(new Row { Id = 7, Name = "mapped" }, view)) && view.Id == 7,
            "映射适配器");
        var extensions = await Extensions();
        var cache = Cache(ioc);
        var logger = Logging();
        var rounded = Abp.Extensions.DecimalExtension.Round(1.235m, 2);
        Check(rounded == 1.24m, "扩展舍入");
        var job = await Job();
        var web = await Web(units, logger);
        var output = File.ReadAllLines(Path.Combine(AppContext.BaseDirectory, "probe.log"));
        Check(output.SequenceEqual(["INFO probe", "INFO HttpRequestCompleted"]), "请求日志");
        return new { completed, tenants, adapted = view.Id, extensions, cache, output, rounded, job, web };
    }

    private static int[] Database(IIocManager ioc, IUnitOfWorkManager units, SessionProbe session)
    {
        using var connection = new SqliteConnection("Data Source=:memory:");
        connection.Open();
        using var db = new TestDb(new DbContextOptionsBuilder<TestDb>().UseSqlite(connection).Options)
        {
            CurrentUnitOfWorkProvider = ioc.Resolve<ICurrentUnitOfWorkProvider>(),
            MultiTenancyConfig = ioc.Resolve<IMultiTenancyConfig>()
        };
        db.Database.EnsureCreated();
        using (var tx = db.Database.BeginTransaction())
        {
            db.Set<OpenIddictApplication>().Add(new(Guid.NewGuid()) { ClientId = "local" });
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
            tx.Commit();
        }
        db.ChangeTracker.Clear();
        Check(db.Tenants.Count() == 2 && db.Set<OpenIddictApplication>().Single().ClientId == "local", "事务提交");
        var seen = new List<int>();
        foreach (var id in new[] { 1, 2 })
        {
            using var scope = units.Current.SetTenantId(id);
            var user = db.Users.Single();
            var permission = db.UserPermissions.Single();
            Check(session.Tenant == id && user.Id == id && user.NormalizedUserName == "READER"
                && permission.UserId == user.Id && permission.IsGranted == (id == 1), "租户权限隔离");
            using (var tx = db.Database.BeginTransaction())
            {
                db.Users.Remove(user);
                db.SaveChanges();
                Check(!db.Users.Any() && db.Users.IgnoreQueryFilters().Count() == 2, "软删除过滤");
                tx.Rollback();
            }
            db.ChangeTracker.Clear();
            seen.Add((int)db.Users.Single().Id);
        }
        Check(seen.SequenceEqual([1, 2]), "事务回滚");
        return seen.ToArray();
    }

    private static async Task<object> Extensions()
    {
        var ldap = new Abp.Zero.Ldap.Configuration.LdapSettingProvider().GetSettingDefinitions(null).ToList();
        var pageSize = new Abp.Configuration.InfrastructureSettingProvider().GetSettingDefinitions(null)
            .Single(x => x.Name == Abp.Configuration.InfrastructureSettingName.User.PageSize).DefaultValue;
        Check(ldap.Single(x => x.Name == Abp.Zero.Ldap.Configuration.LdapSettingNames.IsEnabled).DefaultValue == "false"
            && pageSize == "20", "LDAP 与用户设置");
        var table = new Abp.SqlSugar.Attributes.SugarTableExAttribute("Local");
        Check(!table.IsIdentitySet, "未设置自增");
        table.IsIdentity = false;
        Check(table.IsIdentitySet && !table.IsIdentity, "显式禁用自增");
        using var mail = new System.Net.Mail.MailMessage("a@example.invalid", "b@example.invalid", "probe", "body");
        // 单测旧版兼容扩展，仅在内存转换，不建立 SMTP 连接。
#pragma warning disable CS0612
        using var mime = Abp.MailKit.EmailExtensions.ToMimeMessage(mail);
#pragma warning restore CS0612
        Check(mime.TextBody == "body" && mime.To.Mailboxes.Single().Address == "b@example.invalid", "邮件转换");
        var metadata = new EmptyModelMetadataProvider().GetMetadataForType(typeof(DateTime));
        var context = new DefaultModelBindingContext
        {
            ModelName = "date", ModelMetadata = metadata, ModelState = new ModelStateDictionary(),
            ValueProvider = new QueryStringValueProvider(BindingSource.Query,
                new QueryCollection(new Dictionary<string, Microsoft.Extensions.Primitives.StringValues>
                {
                    ["date"] = "2026-12-26"
                }), System.Globalization.CultureInfo.InvariantCulture)
        };
        await new Abp.WebApi.Controllers.Binders.ConvertDateTimeModelBinder().BindModelAsync(context);
        var bound = (DateTime)context.Result.Model;
        Check(bound == new DateTime(2026, 12, 26), "日期绑定");
        return new { ldap = ldap.Count, pageSize, mime = mime.Subject, year = bound.Year, identity = table.IsIdentity };
    }

    private static string Cache(IIocManager ioc)
    {
        var storage = (MemoryDatabase)DispatchProxy.Create<IDatabase, MemoryDatabase>();
        var normalizer = new AbpRedisCacheKeyNormalizer(Options.Create(new AbpRedisCacheOptions { KeyPrefix = "probe-" }));
        using var cache = new AbpRedisCache("Local", storage, new DefaultRedisCacheSerializer(), normalizer,
            ioc.Resolve<IMultiTenancyConfig>());
        cache.Set("key", 42);
        string key = storage.Values.Keys.Single();
        Check(key == "n:Local,c:probe-key" && cache.TryGetValue("key", out var value) && (int)value == 42, "Redis 读写");
        cache.Remove("key");
        Check(!cache.TryGetValue("key", out _) && storage.Values.Count == 0, "Redis 删除");
        return key;
    }

    private static Log4NetLoggerFactory Logging()
    {
        File.WriteAllText("local.config", """
            <log4net><appender name="file" type="log4net.Appender.FileAppender">
            <file value="probe.log"/><layout type="log4net.Layout.PatternLayout">
            <conversionPattern value="%level %message%newline"/></layout></appender>
            <root><level value="INFO"/><appender-ref ref="file"/></root></log4net>
            """);
        var factory = new Log4NetLoggerFactory("local.config", false);
        factory.Create("local").Info("probe");
        try
        {
            factory.Create(null as string);
            throw new Exception("未拒绝空日志名称");
        }
        catch (ArgumentNullException e) when (e.ParamName == "name") { }
        var line = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "probe.log")).Trim();
        Check(line == "INFO probe", "日志内容");
        return factory;
    }

    private static async Task<int> Job()
    {
        using var server = new BackgroundJobServer(new BackgroundJobServerOptions { WorkerCount = 1 });
        var manager = new HangfireBackgroundJobManager(new BackgroundJobClient());
        var id = await manager.EnqueueAsync<LocalJob, int>(42);
        int result = await LocalJob.Result.Task.WaitAsync(TimeSpan.FromSeconds(15));
        Check(!string.IsNullOrWhiteSpace(id) && result == 42, "后台任务");
        return result;
    }

    private static async Task<object> Web(IUnitOfWorkManager units, Log4NetLoggerFactory logger)
    {
        var builder = WebApplication.CreateSlimBuilder();
        builder.Logging.ClearProviders();
        builder.WebHost.UseUrls("http://127.0.0.1:0");
        builder.Services.AddSingleton(units);
        builder.Services.AddSignalR();
        builder.Services.AddSingleton<Castle.Core.Logging.ILoggerFactory>(logger);
        builder.Services.AddSingleton<Abp.Runtime.Session.IAbpSession>(Abp.Runtime.Session.NullAbpSession.Instance);
        builder.Services.AddTransient<Abp.Serilog.AbpSerilogMiddleware>();
        builder.Services.AddDataProtection().UseEphemeralDataProtectionProvider();
        using var tokenDb = new SqliteConnection("Data Source=:memory:");
        tokenDb.Open();
        ConfigureTokens(builder.Services, tokenDb);
        await using var host = builder.Build();
        MapTokens(host);
        host.UseWhen(c => c.Request.Path == "/state", branch => branch.UseMiddleware<Abp.Serilog.AbpSerilogMiddleware>());
        host.UseUnitOfWork(o => o.Filter = ctx => ctx.Request.Path == "/state");
        host.MapGet("/state", () => new AjaxResponse<string>(units.Current == null ? "none" : "active"));
        host.MapHub<EchoHub>("/hub");
        await host.StartAsync();
        using var client = new HttpClient(new HttpClientHandler { AllowAutoRedirect = false, UseProxy = false })
            { BaseAddress = new Uri(host.Urls.Single()), Timeout = TimeSpan.FromSeconds(15) };
        var response = await client.GetFromJsonAsync<JsonElement>("/state");
        var state = response.GetProperty("result").GetString();
        Check(response.GetProperty("success").GetBoolean() && state == "active", "工作单元中间件");
        var first = await Exchange(client.BaseAddress, "first");
        var second = await Exchange(client.BaseAddress, "second");
        Check(first != second, "断开后未创建新连接");
        var tokens = await Tokens(host.Services, client);
        await host.StopAsync();
        return new { state, tokens, connections = new[] { first, second }.Distinct().Count() };
    }

    private static async Task<string> Exchange(Uri origin, string message)
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(10));
        using var socket = new ClientWebSocket();
        await socket.ConnectAsync(new UriBuilder(origin) { Scheme = "ws", Path = "/hub" }.Uri, timeout.Token);
        async Task<JsonElement> Send(object frame)
        {
            var bytes = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(frame) + "\u001e");
            await socket.SendAsync(new ArraySegment<byte>(bytes), WebSocketMessageType.Text, true, timeout.Token);
            var buffer = new byte[4096];
            var read = await socket.ReceiveAsync(new ArraySegment<byte>(buffer), timeout.Token);
            Check(read.EndOfMessage && read.Count > 1 && buffer[read.Count - 1] == 30, "SignalR 帧");
            return JsonSerializer.Deserialize<JsonElement>(buffer.AsSpan(0, read.Count - 1));
        }
        var ack = await Send(new { protocol = "json", version = 1 });
        Check(!ack.EnumerateObject().Any(), "SignalR 握手");
        var reply = await Send(new { type = 1, invocationId = "1", target = "Echo", arguments = new[] { message } });
        var result = reply.GetProperty("result").GetString().Split(':');
        Check(reply.GetProperty("type").GetInt32() == 3 && reply.GetProperty("invocationId").GetString() == "1"
            && result.Length == 2 && result[0].Length > 0 && result[1] == message, "SignalR 收发");
        await socket.CloseAsync(WebSocketCloseStatus.NormalClosure, "", timeout.Token);
        return result[0];
    }

    private sealed class TokenDb(DbContextOptions<TokenDb> options) : DbContext(options) { }
    private const string Server = OpenIddictServerAspNetCoreDefaults.AuthenticationScheme;

    private static void ConfigureTokens(IServiceCollection services, SqliteConnection db)
    {
        services.AddAuthentication();
        services.AddDbContext<TokenDb>(options => options.UseSqlite(db).UseOpenIddict());
        services.AddOpenIddict().AddCore(o => o.UseEntityFrameworkCore().UseDbContext<TokenDb>())
            .AddServer(o =>
            {
                o.SetAuthorizationEndpointUris("/authorize").SetTokenEndpointUris("/token");
                o.AllowAuthorizationCodeFlow().AllowRefreshTokenFlow().RequireProofKeyForCodeExchange();
                o.AddEphemeralEncryptionKey().AddEphemeralSigningKey();
                o.UseAspNetCore().EnableAuthorizationEndpointPassthrough().EnableTokenEndpointPassthrough()
                    .DisableTransportSecurityRequirement();
            });
    }

    private static void MapTokens(WebApplication app)
    {
        app.UseAuthentication();
        app.MapGet("/authorize", async (HttpContext context) =>
        {
            var request = context.GetOpenIddictServerRequest();
            var principal = new ClaimsPrincipal(new ClaimsIdentity(
                [new Claim(ClaimTypes.NameIdentifier, "reader"), new Claim(AbpClaimTypes.TenantId, "1")], Server));
            principal.SetScopes(request.GetScopes());
            await new AbpDefaultOpenIddictClaimsPrincipalHandler().HandleAsync(new(context.RequestServices, request, principal));
            Check(principal.GetClaim(Claims.Subject) == "reader" && principal.FindFirst(AbpClaimTypes.TenantId)
                .GetDestinations().Contains(Destinations.AccessToken), "主体或租户声明");
            await context.SignInAsync(Server, principal);
        });
        app.MapPost("/token", async (HttpContext context) =>
        {
            var ticket = await context.AuthenticateAsync(Server);
            Check(ticket.Succeeded && ticket.Principal.GetClaim(Claims.Subject) == "reader", "凭据交换");
            await context.SignInAsync(Server, ticket.Principal);
        });
    }

    private static async Task<int[]> Tokens(IServiceProvider services, HttpClient client)
    {
        var redirect = new Uri(client.BaseAddress, "/callback");
        using (var scope = services.CreateScope())
        {
            var sp = scope.ServiceProvider;
            await sp.GetRequiredService<TokenDb>().Database.EnsureCreatedAsync();
            await sp.GetRequiredService<IOpenIddictApplicationManager>().CreateAsync(new OpenIddictApplicationDescriptor
            {
                ClientId = "probe", ClientType = ClientTypes.Public, RedirectUris = { redirect },
                Permissions = { Permissions.Endpoints.Authorization, Permissions.Endpoints.Token,
                    Permissions.GrantTypes.AuthorizationCode, Permissions.GrantTypes.RefreshToken, Permissions.ResponseTypes.Code }
            });
        }
        // 仅用合成身份。验证码、授权码和令牌只存于本次进程内存，回执只保留 HTTP 状态。
        string verifier = WebEncoders.Base64UrlEncode(System.Security.Cryptography.RandomNumberGenerator.GetBytes(32));
        string challenge = WebEncoders.Base64UrlEncode(System.Security.Cryptography.SHA256.HashData(Encoding.ASCII.GetBytes(verifier)));
        using var auth = await client.GetAsync(QueryHelpers.AddQueryString("/authorize", new Dictionary<string, string>
        {
            ["client_id"] = "probe", ["redirect_uri"] = redirect.AbsoluteUri, ["response_type"] = "code",
            ["scope"] = "offline_access", ["code_challenge"] = challenge, ["code_challenge_method"] = "S256"
        }));
        var target = auth.Headers.Location;
        Check((int)auth.StatusCode == 302 && target?.GetLeftPart(UriPartial.Path) == redirect.AbsoluteUri, "本地授权跳转");
        var code = QueryHelpers.ParseQuery(target.Query)["code"].Single();
        Check(!string.IsNullOrWhiteSpace(code), "授权码");
        using var token = await client.PostAsync("/token", new FormUrlEncodedContent(new Dictionary<string, string>
        {
            ["grant_type"] = "authorization_code", ["client_id"] = "probe", ["code"] = code,
            ["redirect_uri"] = redirect.AbsoluteUri, ["code_verifier"] = verifier
        }));
        token.EnsureSuccessStatusCode();
        var result = await token.Content.ReadFromJsonAsync<JsonElement>();
        var refresh = result.GetProperty("refresh_token").GetString();
        var access = result.GetProperty("access_token").GetString();
        Check(!string.IsNullOrWhiteSpace(refresh) && !string.IsNullOrWhiteSpace(access), "授权码兑换");
        using var renewed = await client.PostAsync("/token", new FormUrlEncodedContent(new Dictionary<string, string>
        {
            ["grant_type"] = "refresh_token", ["client_id"] = "probe", ["refresh_token"] = refresh
        }));
        renewed.EnsureSuccessStatusCode();
        var next = (await renewed.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("access_token").GetString();
        Check(!string.IsNullOrWhiteSpace(next) && access != next, "令牌刷新");
        return [(int)auth.StatusCode, (int)token.StatusCode, (int)renewed.StatusCode];
    }
}
