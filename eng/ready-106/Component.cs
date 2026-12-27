using System.Runtime.InteropServices;
using System.Runtime.Loader;
using System.Security.Cryptography;
using System.Text.Json;
#if JOB
using System.Diagnostics;
using Abp.Hangfire;
using Hangfire;
using Hangfire.Server;
#endif

#if JOB
GlobalConfiguration.Configuration.UseInMemoryStorage();
GlobalJobFilters.Filters.Add(new Execution());
object call;
using (var server = new BackgroundJobServer(new BackgroundJobServerOptions { WorkerCount = 1 }))
using (var connection = JobStorage.Current.GetConnection())
{
    var manager = new HangfireBackgroundJobManager(new BackgroundJobClient());
    var watch = Stopwatch.StartNew();
    using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(15));
    var id = await manager.EnqueueAsync<Worker, int>(42).WaitAsync(timeout.Token);
    var (executedId, argument, result) = await Execution.Completed.Task.WaitAsync(timeout.Token);
    string state;
    while ((state = connection.GetStateData(id)?.Name) != "Succeeded")
        await Task.Delay(25, timeout.Token);
    timeout.Token.ThrowIfCancellationRequested();
    if (string.IsNullOrWhiteSpace(id) || id != executedId || argument != 42 || result != 42)
        throw new InvalidOperationException("后台作业号、参数或执行结果不符");
    call = new { api = manager.GetType().FullName + "." + nameof(manager.EnqueueAsync),
                 id, executedId, state, argument, result, elapsedMs = watch.ElapsedMilliseconds };
}
#else
using var mail = new System.Net.Mail.MailMessage("a@example.invalid", "b@example.invalid", "probe", "body");
#pragma warning disable CS0612
using var mime = Abp.MailKit.EmailExtensions.ToMimeMessage(mail);
#pragma warning restore CS0612
var recipient = mime.To.Mailboxes.Single().Address;
if (mime.Subject != mail.Subject || mime.TextBody != mail.Body || recipient != mail.To.Single().Address)
    throw new InvalidOperationException("邮件转换结果不符");
var call = new { api = "Abp.MailKit.EmailExtensions.ToMimeMessage", subject = mime.Subject,
                 recipient, body = mime.TextBody };
#endif

// 核心库单独调用。只读取已加载的程序集，不按路径补载。
if (Abp.Extensions.StringExtensions.Left("probe", 2) != "pr")
    throw new InvalidOperationException("核心库截取结果不符");
var loaded = AppDomain.CurrentDomain.GetAssemblies().Where(a => !a.IsDynamic && !string.IsNullOrEmpty(a.Location))
    .Select(a => new { name = a.GetName().Name, identity = a.FullName, path = a.Location,
        context = AssemblyLoadContext.GetLoadContext(a)?.Name,
        sha256 = Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(a.Location))) }).ToArray();
// .deps.json 会省略由共享框架提供的包。保留宿主实际选择的路径，和进程实载分列。
var shared = ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")).Split(Path.PathSeparator)
    .Where(p => Path.GetFileNameWithoutExtension(p) is "System.ComponentModel.Annotations"
#if JOB
        or "Microsoft.Extensions.Hosting.Abstractions" or "Microsoft.Extensions.Configuration.Abstractions"
        or "Microsoft.Extensions.FileProviders.Abstractions"
#endif
    ).ToArray();
using var output = File.Open("../execution.json", FileMode.CreateNew);
JsonSerializer.Serialize(output, new { call, loaded, shared, pid = Environment.ProcessId,
    runtime = RuntimeInformation.FrameworkDescription, os = RuntimeInformation.OSDescription,
    arch = RuntimeInformation.ProcessArchitecture.ToString() });

#if JOB
public sealed class Worker : Abp.BackgroundJobs.IBackgroundJob<int>
{
    public static int? Result { get; private set; }
    public void Execute(int value) => Result = value;
}

// 同一进程仅一个工人、一个作业。执行过滤器从真实执行上下文取得作业号及反序列化参数。
sealed class Execution : IServerFilter
{
    public static TaskCompletionSource<(string, int, int)> Completed { get; } =
        new(TaskCreationOptions.RunContinuationsAsynchronously);
    public void OnPerforming(PerformingContext context) { }
    public void OnPerformed(PerformedContext context)
    {
        var job = context.BackgroundJob;
        if (context.Exception == null && job.Job.Type == typeof(Worker) && Worker.Result is int value)
            Completed.TrySetResult((job.Id, (int)job.Job.Args.Single(), value));
    }
}
#endif
