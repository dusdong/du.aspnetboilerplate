using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Abp.Dependency;
using Abp.Notifications;
using Abp.RealTime;

internal static class StartupHook
{
    public static void Initialize()
    {
        var mailbox = Environment.GetEnvironmentVariable("R5_REALTIME_MAILBOX")
            ?? throw new InvalidOperationException("缺少实时验收专用目录");
        var run = Environment.GetEnvironmentVariable("R5_REALTIME_RUN")
            ?? throw new InvalidOperationException("缺少实时验收批次");
        // 由本轮私有目录收发串行指令，无 HTTP 或网络观测入口。
        _ = Task.Run(() => ObserveAsync(mailbox, run));
    }

    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    private static async Task ObserveAsync(string mailbox, string run)
    {
        var requestPath = Path.Combine(mailbox, "request.json");
        var pendingPath = Path.Combine(mailbox, "reply.tmp");
        var replyPath = Path.Combine(mailbox, "reply.json");
        var sends = new List<SendReceipt>();
        while (true)
        {
            await Task.Delay(40);
            if (!File.Exists(requestPath))
            {
                continue;
            }

            Request? request = null;
            object reply;
            try
            {
                request = JsonSerializer.Deserialize<Request>(File.ReadAllText(requestPath), Json)
                    ?? throw new InvalidOperationException("缺少实时验收请求");
                using var manager = IocManager.Instance.ResolveAsDisposable<IOnlineClientManager>();
                var online = await manager.Object.GetAllClientsAsync();
                if (request.Operation == "send")
                {
                    if (request.TenantId <= 0 || request.UserId <= 0
                        || (request.Marker != $"REALTIME-01-{run}-1" && request.Marker != $"REALTIME-01-{run}-2")
                        || !online.Any(client => client.TenantId == request.TenantId && client.UserId == request.UserId))
                    {
                        throw new InvalidOperationException("发送请求超出本轮已在线的租户用户");
                    }
                    sends.Add(await SendAsync(request));
                }
                else if (request.Operation != "snapshot")
                {
                    throw new InvalidOperationException("实时验收指令不符");
                }

                reply = new
                {
                    request.Sequence,
                    pid = Environment.ProcessId,
                    at = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(),
                    manager = manager.Object.GetType().FullName,
                    clients = online.Select(client => new
                    {
                        connection = Convert.ToHexStringLower(SHA256.HashData(
                            Encoding.UTF8.GetBytes($"{run}:{client.ConnectionId}"))),
                        client.TenantId,
                        client.UserId,
                    }).ToArray(),
                    sends,
                };
            }
            catch (Exception error)
            {
                reply = new { sequence = request?.Sequence, pid = Environment.ProcessId, error = error.GetType().FullName };
            }

            File.Delete(requestPath);
            File.WriteAllText(pendingPath, JsonSerializer.Serialize(reply, Json));
            File.Move(pendingPath, replyPath);
        }
    }

    private static async Task<SendReceipt> SendAsync(Request request)
    {
        using var configuration = IocManager.Instance.ResolveAsDisposable<INotificationConfiguration>();
        var notifierType = configuration.Object.Notifiers.Single(type =>
            type.FullName == "Abp.AspNetCore.SignalR.Notifications.SignalRRealTimeNotifier");
        using var notifier = IocManager.Instance.ResolveAsDisposable<IRealTimeNotifier>(notifierType);
        var data = new MessageNotificationData(request.Marker);
        var notification = new UserNotification
        {
            Id = Guid.NewGuid(),
            TenantId = request.TenantId,
            UserId = request.UserId,
            Notification = new TenantNotification
            {
                Id = Guid.NewGuid(),
                TenantId = request.TenantId,
                NotificationName = "Du.Maintenance.Realtime",
                Data = data,
                Severity = NotificationSeverity.Info,
            },
        };
        var started = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
        await notifier.Object.SendNotificationsAsync([notification]);
        return new(data.Message, notification.Id, notification.TenantId, notification.UserId,
            notifierType.FullName!, notifier.Object.GetType().FullName!, data.GetType().FullName!,
            started, DateTimeOffset.UtcNow.ToUnixTimeMilliseconds());
    }

    private sealed record Request(int Sequence, string Operation, int TenantId, long UserId, string Marker);

    private sealed record SendReceipt(string Marker, Guid NotificationId, int? TenantId, long UserId,
        string ConfiguredNotifier, string ResolvedNotifier, string DataType, long Started, long Completed);
}
