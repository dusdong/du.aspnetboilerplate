using System.Net;
using System.Net.Http;
using System.Reflection;
using System.Security.Cryptography;
using System.Text.Json;
using Abp.Collections;
using Abp.Webhooks;
#if WITH_WEB
using Abp.AspNetCore;
using Abp.AspNetCore.Webhook;
using Abp.Modules;
using Microsoft.Extensions.DependencyInjection;
#endif

var core = typeof(DefaultWebhookSender).Assembly;
var coreHandler = core.GetType("Abp.Webhooks.WebhookOutboundHttpHandler");
var assemblies = new List<object> { Describe(core) };
object? webHandler = null;
object? failure = null;
var configuration = new Configuration();
var manager = new ReceiptManager(configuration);
IWebhookSender sender = new DefaultWebhookSender(configuration, manager);

#if WITH_WEB
var services = new ServiceCollection();
services.AddAbpWithoutCreatingServiceProvider<AbpAspNetCoreModule>(removeConventionalInterceptors: false);
using var provider = services.BuildServiceProvider();
var factory = provider.GetRequiredService<IHttpClientFactory>();
sender = new AspNetCoreWebhookSender(configuration, manager, factory);
assemblies.Add(Describe(sender.GetType().Assembly));
var handlerNames = new List<string>();
try
{
    var handler = provider.GetRequiredService<IHttpMessageHandlerFactory>()
        .CreateHandler(AspNetCoreWebhookSender.WebhookSenderHttpClientName);
    while (handler is DelegatingHandler outer && outer.InnerHandler is not null)
    {
        handlerNames.Add(handler.GetType().FullName!);
        handler = outer.InnerHandler;
    }
    handlerNames.Add(handler.GetType().FullName!);
    webHandler = handlerNames;
}
catch (TypeLoadException error)
{
    Console.Error.WriteLine(error);
    failure = new { type = error.GetType().FullName, error.TypeName, error.Message };
}
#endif

var endpoint = Environment.GetEnvironmentVariable("DU_R5_CONTROLLED_RECEIVER");
object? delivery = null;
if (failure is null && !string.IsNullOrWhiteSpace(endpoint))
{
    async Task<object> Send(string uri, bool allowed, Guid eventId)
    {
        var request = new WebhookSenderArgs
        {
            TenantId = 1,
            WebhookEventId = eventId,
            WebhookSubscriptionId = Guid.NewGuid(),
            WebhookUri = uri,
            WebhookName = "Order.Confirmed",
            Secret = "public-fixture-vector",
            Headers = new Dictionary<string, string> { ["X-Order-Subscription"] = allowed ? "allowed" : "denied" }
        };
        var completed = false;
        try
        {
            completed = await sender.SendWebhookAsync(request) == manager.Id;
        }
        catch (Exception) when (!allowed &&
            manager.Content?.Contains("Webhook outbound policy:", StringComparison.Ordinal) == true)
        {
            // 拒绝路径以本次失效的发送记录为证据，异常继续由回执区分。
        }
        if (completed != allowed || manager.Inserted != request || manager.Tenant != request.TenantId
            || (allowed && (manager.Status != HttpStatusCode.OK || manager.Content != "accepted"))
            || (!allowed && manager.Status is not null))
            throw new InvalidOperationException("发送尝试回读不一致。");
        return new { attemptId = manager.Id, eventId, request.WebhookSubscriptionId,
            manager.Status, manager.Content, manager.Tenant, completed };
    }

    var eventId = Guid.NewGuid();
    var sent = await Send(endpoint, true, eventId);
    var blockedEndpoint = Environment.GetEnvironmentVariable("DU_R5_CONTROLLED_DENIED_RECEIVER");
    delivery = new { sent, denied = string.IsNullOrWhiteSpace(blockedEndpoint)
        ? null : await Send(blockedEndpoint, false, eventId) };
}

Console.WriteLine(JsonSerializer.Serialize(new
{
    pid = Environment.ProcessId,
    runtime = System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription,
    sender = sender.GetType().FullName,
    corePolicyPresent = coreHandler is not null,
    webHandler,
    failure,
    delivery,
    assemblies
}));
if (failure is not null)
    Environment.ExitCode = 3;

static object Describe(Assembly assembly)
{
    using var source = File.OpenRead(assembly.Location);
    return new
    {
        name = assembly.GetName().Name,
        version = assembly.GetName().Version!.ToString(),
        informationalVersion = assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion,
        path = assembly.Location,
        sha256 = Convert.ToHexString(SHA256.HashData(source)).ToLowerInvariant()
    };
}

sealed class Configuration : IWebhooksConfiguration
{
    public TimeSpan TimeoutDuration { get; set; } = TimeSpan.FromSeconds(10);
    public int MaxSendAttemptCount { get; set; }
    public JsonSerializerOptions? JsonSerializerOptions { get; set; }
    public ITypeList<WebhookDefinitionProvider> Providers { get; } = new TypeList<WebhookDefinitionProvider>();
    public bool IsAutomaticSubscriptionDeactivationEnabled { get; set; }
    public int MaxConsecutiveFailCountBeforeDeactivateSubscription { get; set; }
}

sealed class ReceiptManager(Configuration configuration) : WebhookManager(configuration, null!)
{
    public Guid Id { get; private set; }
    public WebhookSenderArgs? Inserted { get; private set; }
    public HttpStatusCode? Status { get; private set; }
    public string? Content { get; private set; }
    public int? Tenant { get; private set; }

    public override WebhookPayload GetWebhookPayload(WebhookSenderArgs args) => new(args.WebhookEventId.ToString(), args.WebhookName, 1);
    public override Task<WebhookPayload> GetWebhookPayloadAsync(WebhookSenderArgs args) =>
        Task.FromResult(GetWebhookPayload(args));

    public override string GetSerializedBody(WebhookSenderArgs args) => "{\"order\":\"R5-contract\"}";
    public override Task<string> GetSerializedBodyAsync(WebhookSenderArgs args) => Task.FromResult(GetSerializedBody(args));

    public override Task<Guid> InsertAndGetIdWebhookSendAttemptAsync(WebhookSenderArgs args)
    {
        Inserted = args;
        Id = Guid.NewGuid();
        Status = null;
        Content = null;
        return Task.FromResult(Id);
    }

    public override Task StoreResponseOnWebhookSendAttemptAsync(Guid id, int? tenant, HttpStatusCode? status, string content)
    {
        if (id != Id)
            throw new InvalidOperationException("发送尝试标识不符。");
        Tenant = tenant;
        Status = status;
        Content = content;
        return Task.CompletedTask;
    }
}
