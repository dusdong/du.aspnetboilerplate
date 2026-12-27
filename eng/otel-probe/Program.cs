using Abp.OpenTelemetry;
using Hangfire;
using Hangfire.Server;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using OpenTelemetry.Trace;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Runtime.Loader;
using System.Security.Cryptography;
using System.Text.Json;

// 使用独立的回环接收器，健康检查前缀避免采集接收请求本身。
var receiver = WebApplication.CreateSlimBuilder();
receiver.Logging.ClearProviders();
receiver.WebHost.UseUrls("http://127.0.0.1:0");
await using var app = receiver.Build();
var bodies = new ConcurrentQueue<byte[]>();
app.MapPost("/health/otlp/v1/traces", async (Microsoft.AspNetCore.Http.HttpContext context) =>
{
    if (context.Request.ContentType != "application/x-protobuf")
        throw new InvalidOperationException("不是 OTLP protobuf 请求");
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
Abp.Timing.Clock.Provider = Abp.Timing.ClockProviders.Utc;
var marker = "PrivateJobMarker-" + Guid.NewGuid().ToString("N");
string id, state;
using (var provider = services.BuildServiceProvider())
{
    var traces = provider.GetRequiredService<TracerProvider>();
    GlobalConfiguration.Configuration.UseInMemoryStorage();
    using (var server = new BackgroundJobServer(new BackgroundJobServerOptions { WorkerCount = 1 }))
    {
        id = BackgroundJob.Enqueue(() => ProbeJob.Run(marker, null));
        await ProbeJob.Done.Task.WaitAsync(TimeSpan.FromSeconds(30));
    }
    using var connection = JobStorage.Current.GetConnection();
    state = connection.GetStateData(id)?.Name;
    if (state != "Succeeded") throw new InvalidOperationException("实际作业未完成");
    if (!traces.ForceFlush(5000)) throw new Exception("追踪导出超时。");
}
await app.StopAsync();
File.WriteAllBytes("traces.pb", bodies.Single());
var loaded = AppDomain.CurrentDomain.GetAssemblies()
    .Where(a => !a.IsDynamic && a.GetName().Name is "Probe" or "Abp" or "Abp.OpenTelemetry" or
        "Hangfire.Core" or "Hangfire.InMemory" or "OpenTelemetry.Instrumentation.Hangfire")
    .Select(a => new {
        name = a.GetName().Name, path = a.Location,
        sha256 = Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(a.Location))),
        standard = AssemblyLoadContext.GetLoadContext(a) == AssemblyLoadContext.Default
    }).ToArray();
File.WriteAllText("runtime.json", JsonSerializer.Serialize(new {
    id, marker, state, endpoint = settings["OpenTelemetry:Otlp:Endpoint"], loaded, pid = Environment.ProcessId
}));
public static class ProbeJob
{
    public static TaskCompletionSource Done { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
    public static void Run(string value, PerformContext context)
    {
        var activity = Activity.Current ?? throw new InvalidOperationException("缺少插桩");
        // 与 OTLP 的起止时间比较，确认导出覆盖本次实际执行。
        var utc = Abp.Timing.Clock.Now;
        if (utc.Kind != DateTimeKind.Utc) throw new InvalidOperationException("核心时钟未使用 UTC");
        File.WriteAllText("job.json", JsonSerializer.Serialize(new {
            id = context.BackgroundJob.Id, marker = value, utcTicks = utc.Ticks,
            traceId = activity.TraceId.ToString(),
            spanId = activity.SpanId.ToString(), source = activity.Source.Name
        }));
        Done.SetResult();
    }
}
