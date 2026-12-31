using System.Runtime.InteropServices;
using System.Runtime.Loader;
using System.Security.Cryptography;
using System.Text.Json;
using Abp;
#if !NO_LOG
using Abp.Castle.Logging.Log4Net;
#endif
using Abp.Dependency;
using Abp.Domain.Uow;
using Abp.Modules;
#if SIGNALR
using Abp.AspNetCore.SignalR.Hubs;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using System.Net.WebSockets;
using System.Text;
#endif

#if MAIN_PDB
try
{
    Abp.Check.NotNullOrEmpty("", "sample");
    throw new InvalidOperationException("未拒绝空字符串");
}
catch (ArgumentException e) when (e.ParamName == "sample") { }
#endif

using var ioc = new IocManager();
using var bootstrap = AbpBootstrapper.Create<ProbeModule>(x => x.IocManager = ioc);
bootstrap.Initialize();
var units = ioc.Resolve<IUnitOfWorkManager>();
int completed = 0;
using (var unit = units.Begin())
{
    units.Current.Completed += (_, _) => completed++;
    using (units.Current.SetTenantId(7))
        Check(units.Current.GetTenantId() == 7, "租户切换");
    Check(units.Current.GetTenantId() == null, "恢复租户");
    unit.Complete();
}
Check(completed == 1 && units.Current == null, "工作单元结束");

#if NO_LOG
var lines = Array.Empty<string>();
#else
File.WriteAllText("local.config", """
    <log4net><appender name="file" type="log4net.Appender.FileAppender">
    <file value="probe.log"/><layout type="log4net.Layout.PatternLayout">
    <conversionPattern value="%level %message%newline"/></layout></appender>
    <root><level value="INFO"/><appender-ref ref="file"/></root></log4net>
    """);
var factory = new Log4NetLoggerFactory("local.config", false);
var logger = factory.Create("local");
logger.Debug("filtered");
logger.Info("probe");
try
{
    factory.Create(null as string);
    throw new InvalidOperationException("未拒绝空名称");
}
catch (ArgumentNullException e) when (e.ParamName == "name") { }
var lines = File.ReadAllLines(Path.Combine(AppContext.BaseDirectory, "probe.log"));
Check(lines.SequenceEqual(["INFO probe"]), "实际日志内容");

#endif
#if DB_CONTEXT_MATCHER
var matcher = new ProbeMatcher();
try
{
    matcher.GetConcreteType(typeof(ProbeBase));
    throw new InvalidOperationException("未拒绝缺少实现的上下文");
}
catch (AbpException) { }
matcher.Populate([typeof(ProbeContext)]);
Check(matcher.GetConcreteType(typeof(ProbeBase)) == typeof(ProbeContext), "上下文类型匹配");
#endif

var connections = new List<string>();
#if SIGNALR
var builder = WebApplication.CreateSlimBuilder();
builder.Logging.ClearProviders();
builder.WebHost.UseUrls("http://127.0.0.1:0");
builder.Services.AddSignalR();
await using (var app = builder.Build())
{
    app.MapHub<ProbeHub>("/hub");
    await app.StartAsync();
    var url = new UriBuilder(app.Urls.Single()) { Scheme = "ws", Path = "/hub" }.Uri;
    foreach (string text in new[] { "first", "second" })
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(10));
        using var socket = new ClientWebSocket();
        socket.Options.Proxy = null;
        await socket.ConnectAsync(url, timeout.Token);
        async Task<JsonElement> Exchange(object frame)
        {
            var bytes = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(frame) + "\u001e");
            await socket.SendAsync(bytes.AsMemory(), WebSocketMessageType.Text, true, timeout.Token);
            var buffer = new byte[4096];
            var read = await socket.ReceiveAsync(buffer.AsMemory(), timeout.Token);
            Check(read.EndOfMessage && read.Count > 1 && buffer[read.Count - 1] == 30, "SignalR 帧");
            return JsonSerializer.Deserialize<JsonElement>(buffer.AsSpan(0, read.Count - 1));
        }
        var ack = await Exchange(new { protocol = "json", version = 1 });
        Check(!ack.EnumerateObject().Any(), "SignalR 握手");
        var reply = await Exchange(new { type = 1, invocationId = "1", target = "Echo", arguments = new[] { text } });
        var parts = reply.GetProperty("result").GetString().Split(':');
        Check(reply.GetProperty("type").GetInt32() == 3 && reply.GetProperty("invocationId").GetString() == "1"
            && parts.Length == 2 && parts[0].Length > 0 && parts[1] == text, "SignalR 回环收发");
        connections.Add(parts[0]);
        await socket.CloseAsync(WebSocketCloseStatus.NormalClosure, "", timeout.Token);
    }
    await app.StopAsync();
    Check(connections.Distinct().Count() == 2, "断开重连");
}
#endif

var loaded = AppDomain.CurrentDomain.GetAssemblies()
    .Where(a => !a.IsDynamic && (a.GetName().Name == "Probe" || a.GetName().Name == "Abp"
        || a.GetName().Name.StartsWith("Abp.", StringComparison.OrdinalIgnoreCase)))
    .Select(a => new {
        name = a.GetName().Name, identity = a.FullName, path = a.Location,
        sha256 = Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(a.Location))),
        standard = AssemblyLoadContext.GetLoadContext(a) == AssemblyLoadContext.Default
    }).ToArray();
File.WriteAllText("runtime.json", JsonSerializer.Serialize(new {
#if DB_CONTEXT_MATCHER
    matched = nameof(ProbeContext),
#endif
    completed, lines, connections, loaded, pid = Environment.ProcessId,
    os = RuntimeInformation.OSDescription, arch = RuntimeInformation.ProcessArchitecture.ToString(),
    runtime = RuntimeInformation.FrameworkDescription
}));

static void Check(bool ok, string step)
{
    if (!ok) throw new InvalidOperationException(step);
}

public class ProbeModule : AbpModule
{
    public override void PreInitialize()
    {
        Configuration.BackgroundJobs.IsJobExecutionEnabled = false;
        Configuration.MultiTenancy.IsEnabled = true;
    }
}

#if SIGNALR
public class ProbeHub : AbpHubBase
{
    public string Echo(string text)
    {
        if (Disposed || Logger == null || ObjectMapper == null) throw new InvalidOperationException("Hub 初始化");
        return Context.ConnectionId + ":" + text;
    }
}
#endif

#if DB_CONTEXT_MATCHER
abstract class ProbeBase { }
sealed class ProbeContext : ProbeBase { }
sealed class ProbeMatcher : Abp.EntityFramework.DbContextTypeMatcher<ProbeBase>
{
    public ProbeMatcher() : base(null) { }
}
#endif
