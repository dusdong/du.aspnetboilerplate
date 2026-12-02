using System.Text.Json;
using Abp.AspNetCore.Configuration;
using Abp.AspNetCore.Webhook;
using Abp.Domain.Uow;
using Abp.Runtime.Session;
using Abp.Webhooks;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc.Controllers;
using Microsoft.AspNetCore.Mvc.Filters;
using Microsoft.AspNetCore.Mvc.Rendering;
using Microsoft.AspNetCore.Mvc.ViewEngines;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

[assembly: HostingStartup(typeof(FixtureStartup))]

internal static class StartupHook
{
    public static void Initialize()
    {
        Environment.SetEnvironmentVariable("ASPNETCORE_HOSTINGSTARTUPASSEMBLIES", "Fixture");
    }
}

public sealed class FixtureStartup : IHostingStartup
{
    internal const string ViewPath = "~/Views/WebhookAcceptance/Allowed/Index.cshtml";

    public void Configure(IWebHostBuilder builder)
    {
        builder.ConfigureServices(services =>
        {
            services.AddControllersWithViews().AddApplicationPart(typeof(FixtureStartup).Assembly);
            var mode = Environment.GetEnvironmentVariable("DU_WEBHOOK_VIEWS");
            if (mode is "enabled" or "rollback")
            {
                services.Configure<AbpAppViewOptions>(options =>
                {
                    options.IsAppViewLoadingEnabled = true;
                    options.AppViewAllowedPathPrefixes.Add("~/Views/WebhookAcceptance/Allowed");
                });
            }
            if (mode == "rollback")
            {
                services.PostConfigure<MvcOptions>(options => options.Filters.Add(new RollbackViewGate()));
            }
            services.PostConfigure<MvcViewOptions>(options =>
            {
                for (var index = 0; index < options.ViewEngines.Count; index++)
                {
                    options.ViewEngines[index] = new ObservedViewEngine(options.ViewEngines[index]);
                }
            });
            if (Environment.GetEnvironmentVariable("DU_WEBHOOK_BUSINESS") is not null)
            {
                services.AddHostedService<OrderNotification>();
            }
        });
    }

    internal static void Observe(string kind, string value, string variable)
    {
        var path = Environment.GetEnvironmentVariable(variable);
        if (path is not null)
        {
            File.AppendAllText(path, JsonSerializer.Serialize(new { kind, value, pid = Environment.ProcessId }) + "\n");
        }
    }

    private sealed class RollbackViewGate : IAsyncResourceFilter
    {
        public async Task OnResourceExecutionAsync(ResourceExecutingContext context, ResourceExecutionDelegate next)
        {
            if (context.ActionDescriptor is ControllerActionDescriptor action &&
                action.ControllerTypeInfo.FullName == "Abp.AspNetCore.Mvc.Controllers.AbpAppViewController" &&
                action.MethodInfo.Name == "Load")
            {
                var request = context.HttpContext.Request;
                var permitted = HttpMethods.IsGet(request.Method) &&
                                request.Query["viewUrl"].Count == 1 &&
                                request.Query["viewUrl"][0] == ViewPath;
                Observe("host-gate", permitted ? "allow" : "deny", "DU_WEBHOOK_VIEW_RECEIPT");
                if (!permitted)
                {
                    context.Result = new NotFoundResult();
                    return;
                }
            }

            await next();
        }
    }

    private sealed class ObservedViewEngine(IViewEngine engine) : IViewEngine
    {
        public ViewEngineResult FindView(ActionContext context, string name, bool main) =>
            ObserveView("find", name, engine.FindView(context, name, main));

        public ViewEngineResult GetView(string? executingFilePath, string path, bool main) =>
            ObserveView("get", path, engine.GetView(executingFilePath, path, main));

        private static ViewEngineResult ObserveView(string kind, string path, ViewEngineResult result)
        {
            if (!path.Contains("/WebhookAcceptance/", StringComparison.Ordinal))
            {
                return result;
            }

            Observe(kind, path, "DU_WEBHOOK_VIEW_RECEIPT");
            return result.Success ? ViewEngineResult.Found(result.ViewName, new ObservedView(result.View!)) : result;
        }
    }

    private sealed class ObservedView(IView view) : IView
    {
        public string Path => view.Path;

        public Task RenderAsync(ViewContext context)
        {
            Observe("render", Path, "DU_WEBHOOK_VIEW_RECEIPT");
            return view.RenderAsync(context);
        }
    }

}

internal sealed record SubscriptionInput(string Kind, string Endpoint);
internal sealed record OrderInput(int TenantId, long UserId, string OrderNumber, SubscriptionInput[] Subscriptions);

internal sealed class OrderNotification(IServiceScopeFactory scopeFactory, IHostApplicationLifetime lifetime)
    : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var ready = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        using var registration = lifetime.ApplicationStarted.Register(() => ready.TrySetResult());
        await ready.Task.WaitAsync(stoppingToken);
        var action = Environment.GetEnvironmentVariable("DU_WEBHOOK_BUSINESS")!;
        while (!File.Exists(action + ".start"))
        {
            await Task.Delay(100, stoppingToken);
        }
        var input = JsonSerializer.Deserialize<OrderInput>(
            File.ReadAllText(action))!;
        using var scope = scopeFactory.CreateScope();
        var services = scope.ServiceProvider;
        var manager = services.GetRequiredService<IWebhookSubscriptionManager>();
        var sender = services.GetRequiredService<IWebhookSender>();
        var publisher = services.GetRequiredService<IWebhookPublisher>();
        var unitOfWork = services.GetRequiredService<IUnitOfWorkManager>();
        var definition = "Order.Confirmed." + input.OrderNumber;
        services.GetRequiredService<IWebhookDefinitionManager>().Add(new WebhookDefinition(definition));
        var configuration = services.GetRequiredService<IWebhooksConfiguration>();
        configuration.IsAutomaticSubscriptionDeactivationEnabled = true;
        configuration.MaxConsecutiveFailCountBeforeDeactivateSubscription = 1;
        configuration.TimeoutDuration = TimeSpan.FromSeconds(8);
        using (services.GetRequiredService<IAbpSession>().Use(input.TenantId, input.UserId))
        using (var unit = unitOfWork.Begin())
        {
            foreach (var subscription in input.Subscriptions)
            {
                await manager.AddOrUpdateSubscriptionAsync(new WebhookSubscription
                {
                    TenantId = input.TenantId,
                    WebhookUri = subscription.Endpoint,
                        IsActive = true,
                    Webhooks = [definition],
                    Headers = new Dictionary<string, string> { ["X-Order-Subscription"] = subscription.Kind }
                });
            }
            await unitOfWork.Current.SaveChangesAsync();
            await publisher.PublishAsync(definition, new { input.OrderNumber, Status = "Confirmed" });
            await unit.CompleteAsync();
        }
        var actual = (await manager.GetAllSubscriptionsAsync(input.TenantId))
            .Where(row => row.Webhooks.Contains(definition))
            .Select(row => new { row.Id, row.TenantId, row.WebhookUri }).ToArray();
        var path = Environment.GetEnvironmentVariable("DU_WEBHOOK_PUBLISH_RECEIPT")!;
        await File.WriteAllTextAsync(path, JsonSerializer.Serialize(new
        {
            pid = Environment.ProcessId, definition, input.OrderNumber, input.TenantId,
            sender = sender.GetType().FullName, publisher = publisher.GetType().FullName,
            defaultNamedSender = sender is AspNetCoreWebhookSender,
            defaultPublisher = publisher is DefaultWebhookPublisher, subscriptions = actual
        }), stoppingToken);
    }
}
