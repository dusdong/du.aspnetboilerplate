using System.Formats.Asn1;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Security.Cryptography.Pkcs;
using System.Security.Cryptography.X509Certificates;
using System.Text.Json;
using NuGet.Common;
using NuGet.Packaging.Signing;
using HashAlgorithmName = System.Security.Cryptography.HashAlgorithmName;

if (!OperatingSystem.IsLinux())
    throw new PlatformNotSupportedException("仅在一次性 Linux 环境运行。");

if (args is ["inspect", var directory])
{
    foreach (var file in Directory.GetFiles(directory, "*.nupkg").Order())
        Inspect(file);
    return;
}

if (args.Length != 2)
    throw new ArgumentException("请指定副本目录和新的输出目录。");
var source = Directory.GetFiles(args[0], "*.nupkg");
if (!(source.Length == 1 && Path.GetFileName(source[0]) == "Example.Local.1.0.0.nupkg") &&
    !(source.Length == 26 && source.All(f => Path.GetFileName(f).StartsWith("Du."))))
    throw new ArgumentException("必须提供完整副本或唯一的虚构测试件。");
if (Directory.Exists(args[1]))
    throw new IOException("签名输出已存在。");
Directory.CreateDirectory(args[1]);

// 两把私钥均仅存于本进程。验签和还原进程各自取得公证书。
using var key = RSA.Create(3072);
using var tsaKey = RSA.Create(3072);
using var cert = Issue(key, "author", "1.3.6.1.5.5.7.3.3");
using var tsa = Issue(tsaKey, "tsa", "1.3.6.1.5.5.7.3.8");
Environment.SetEnvironmentVariable("SSL_CERT_FILE", Path.GetFullPath(Path.Combine(args[1], "author.pem")));
using var author = new AuthorSignPackageRequest(cert, NuGet.Common.HashAlgorithmName.SHA256);
var provider = new X509SignatureProvider(new LocalTimestampProvider(tsa));
foreach (var input in source.Order())
{
    var output = Path.Combine(args[1], Path.GetFileName(input));
    using var options = SigningOptions.CreateFromFilePaths(input, output, false, provider, NullLogger.Instance);
    await SigningUtility.SignAsync(options, author, CancellationToken.None);
}

X509Certificate2 Issue(RSA privateKey, string role, string usage)
{
    var request = new CertificateRequest($"CN=Local NuGet rehearsal only {role}", privateKey,
        HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
    request.CertificateExtensions.Add(new X509BasicConstraintsExtension(false, false, 0, true));
    request.CertificateExtensions.Add(new X509KeyUsageExtension(X509KeyUsageFlags.DigitalSignature, true));
    request.CertificateExtensions.Add(new X509EnhancedKeyUsageExtension(new OidCollection { new(usage) }, true));
    var now = DateTimeOffset.UtcNow;
    var result = request.CreateSelfSigned(now.AddMinutes(-2), now.AddDays(2));
    File.WriteAllText(Path.Combine(args[1], role + ".pem"), result.ExportCertificatePem() + Environment.NewLine);
    Console.WriteLine(result.GetCertHashString(HashAlgorithmName.SHA256));
    return result;
}

// 从落盘实包独立取证。证书链与归档内容另由 NuGet CLI 核验。
static void Inspect(string file)
{
    using var package = ZipFile.OpenRead(file);
    using var stream = package.Entries.Single(e => e.FullName == ".signature.p7s").Open();
    var primary = PrimarySignature.Load(stream);
    var signer = primary.SignedCms.SignerInfos.Cast<SignerInfo>().Single();
    var attributes = signer.UnsignedAttributes.Cast<CryptographicAttributeObject>()
        .Where(a => a.Oid.Value == LocalTimestampProvider.TimestampOid).ToArray();
    if (attributes.Length != 1 || attributes[0].Values.Count != 1)
        throw new CryptographicException($"缺少或重复时间戳 {file}");
    var raw = attributes[0].Values[0].RawData;
    if (!Rfc3161TimestampToken.TryDecode(raw, out var token, out var read) || read != raw.Length ||
        !token.VerifySignatureForSignerInfo(signer, out var timestampCert))
        throw new CryptographicException($"时间戳签名或绑定不符 {file}");

    var stamp = token.TokenInfo.Timestamp;
    foreach (var certificate in new[] { signer.Certificate, timestampCert })
    {
        if (stamp < certificate.NotBefore || stamp > certificate.NotAfter || DateTime.UtcNow > certificate.NotAfter)
            throw new CryptographicException($"证书不在有效期 {file}");
    }
    Console.WriteLine(JsonSerializer.Serialize(new {
        file = Path.GetFileName(file),
        certificateSha256 = signer.Certificate.GetCertHashString(HashAlgorithmName.SHA256).ToLowerInvariant(),
        timestampCertificateSha256 = timestampCert.GetCertHashString(HashAlgorithmName.SHA256).ToLowerInvariant(),
        timestampUtc = stamp,
        validUntilUtc = new[] { signer.Certificate.NotAfter, timestampCert.NotAfter }.Min().ToUniversalTime(),
        timestampTokenSha256 = Convert.ToHexStringLower(SHA256.HashData(raw))
    }));
}

sealed class LocalTimestampProvider(X509Certificate2 certificate) : ITimestampProvider
{
    public const string TimestampOid = "1.2.840.113549.1.9.16.2.14";
    private byte serial;
    private const string Policy = "2.25.142476138572167160181298906309411090248";

    public Task<PrimarySignature> TimestampSignatureAsync(PrimarySignature signature, TimestampRequest request,
        ILogger logger, CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        if (request.HashAlgorithm != NuGet.Common.HashAlgorithmName.SHA256 ||
            !request.HashedMessage.SequenceEqual(SHA256.HashData(signature.GetSignatureValue())))
            throw new CryptographicException("时间戳请求与作者签名不符。");

        var info = new System.Security.Cryptography.Pkcs.Rfc3161TimestampTokenInfo(new Oid(Policy), new Oid("2.16.840.1.101.3.4.2.1"),
            request.HashedMessage, new byte[] { ++serial }, DateTimeOffset.UtcNow);
        var cms = new SignedCms(new ContentInfo(new Oid("1.2.840.113549.1.9.16.1.4"), info.Encode()));
        var signer = new CmsSigner(certificate) { IncludeOption = X509IncludeOption.EndCertOnly };
        // SigningCertificateV2 的 certs 列表仅含本次 TSA 的 ESSCertIDv2，默认摘要为 SHA-256。
        var binding = new AsnWriter(AsnEncodingRules.DER);
        using (binding.PushSequence())
        using (binding.PushSequence())
        using (binding.PushSequence())
            binding.WriteOctetString(certificate.GetCertHash(HashAlgorithmName.SHA256));
        signer.SignedAttributes.Add(new AsnEncodedData("1.2.840.113549.1.9.16.2.47", binding.Encode()));
        cms.ComputeSignature(signer, silent: true);
        signature.SignedCms.SignerInfos[0].AddUnsignedAttribute(new AsnEncodedData(TimestampOid, cms.Encode()));
        return Task.FromResult(PrimarySignature.Load(signature.SignedCms));
    }
}
