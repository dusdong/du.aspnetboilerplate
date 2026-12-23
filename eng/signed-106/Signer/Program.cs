using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using NuGet.Common;
using NuGet.Packaging.Signing;

if (!OperatingSystem.IsLinux() || args.Length != 2)
    throw new ArgumentException("仅在一次性 Linux 环境中指定副本目录和新的输出目录。");

var source = Directory.GetFiles(args[0], "*.nupkg");
if (!(source.Length == 1 && Path.GetFileName(source[0]) == "Example.Local.1.0.0.nupkg") &&
    !(source.Length == 26 && source.All(f => Path.GetFileName(f).StartsWith("Du."))))
    throw new ArgumentException("必须提供完整副本或唯一的虚构测试件。");
if (Directory.Exists(args[1]))
    throw new IOException("签名输出已存在。");
Directory.CreateDirectory(args[1]);

// 公证书交给同批验签进程。私钥只由当前进程持有，不导出密钥容器。
using var key = RSA.Create(3072);
var request = new CertificateRequest("CN=Local NuGet rehearsal only", key,
    System.Security.Cryptography.HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
request.CertificateExtensions.Add(new X509BasicConstraintsExtension(false, false, 0, true));
request.CertificateExtensions.Add(new X509KeyUsageExtension(X509KeyUsageFlags.DigitalSignature, true));
request.CertificateExtensions.Add(new X509EnhancedKeyUsageExtension(
    new OidCollection { new("1.3.6.1.5.5.7.3.3") }, true));
var now = DateTimeOffset.UtcNow;
using var cert = request.CreateSelfSigned(now.AddMinutes(-2), now.AddDays(2));
var pem = cert.ExportCertificatePem() + Environment.NewLine;
var bundle = Path.Combine(args[1], "author.pem");
File.WriteAllText(bundle, pem);
Console.WriteLine(cert.GetCertHashString(System.Security.Cryptography.HashAlgorithmName.SHA256));

// 只用于当前签名进程。外层验证器另起进程，独立检查证书和载荷。
Environment.SetEnvironmentVariable("SSL_CERT_FILE", Path.GetFullPath(bundle));
using var author = new AuthorSignPackageRequest(cert, NuGet.Common.HashAlgorithmName.SHA256);
foreach (var input in source.Order())
{
    var output = Path.Combine(args[1], Path.GetFileName(input));
    using var options = SigningOptions.CreateFromFilePaths(input, output, false,
        new X509SignatureProvider(null), NullLogger.Instance);
    await SigningUtility.SignAsync(options, author, CancellationToken.None);
}
