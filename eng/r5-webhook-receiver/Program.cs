using System.Text;
using System.Text.Json;

var app = WebApplication.CreateBuilder(args).Build();
var receiptPath = Environment.GetEnvironmentVariable("RECEIVER_RECEIPT")
    ?? throw new InvalidOperationException("缺少接收端回执路径");
var receiptLock = new SemaphoreSlim(1);
app.MapGet("/ready", () => Results.Ok());
app.MapPost("/orders", async (HttpRequest request) =>
{
    using var contents = new MemoryStream();
    await request.Body.CopyToAsync(contents);
    var row = new
    {
        method = request.Method,
        path = request.Path.Value,
        body = Convert.ToBase64String(contents.ToArray()),
        signature = request.Headers["abp-webhook-signature"].ToArray(),
        subscription = request.Headers["X-Order-Subscription"].ToArray(),
        contentType = request.ContentType
    };
    await receiptLock.WaitAsync();
    try
    {
        await File.AppendAllTextAsync(receiptPath, JsonSerializer.Serialize(row) + "\n", Encoding.UTF8);
    }
    finally
    {
        receiptLock.Release();
    }
    return Results.Text("accepted");
});
app.Run();
