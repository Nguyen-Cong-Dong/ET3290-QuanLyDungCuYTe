#requires -RunAsAdministrator
# Chỉ cấu hình instance MSSQLSERVER cục bộ; tạo chứng chỉ demo riêng, không xuất khóa riêng.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$instanceId = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Microsoft SQL Server\Instance Names\SQL').MSSQLSERVER
if (-not $instanceId) { throw 'Không tìm thấy instance MSSQLSERVER.' }
$registryPath = "HKLM:\SOFTWARE\Microsoft\Microsoft SQL Server\$instanceId\MSSQLServer\SuperSocketNetLib"
$evidenceDir = Join-Path $PSScriptRoot '../output/handshake/HS-20261104-01'
New-Item -ItemType Directory -Force -Path $evidenceDir | Out-Null
$previous = Get-ItemProperty $registryPath
if ($previous.Certificate) { throw 'Instance đã chọn chứng chỉ. Dừng để kiểm cấu hình đang có, không ghi đè.' }
$service = Get-CimInstance Win32_Service -Filter "Name='MSSQLSERVER'"
$identity = $service.StartName
if ($identity -eq 'LocalSystem') { $identity = 'NT AUTHORITY\SYSTEM' }
$cert = New-SelfSignedCertificate -Type SSLServerAuthentication -Subject "CN=$env:COMPUTERNAME" `
    -DnsName @('localhost', $env:COMPUTERNAME) -CertStoreLocation 'Cert:\LocalMachine\My' `
    -Provider 'Microsoft RSA SChannel Cryptographic Provider' -KeySpec KeyExchange `
    -KeyLength 2048 -HashAlgorithm SHA256 -KeyExportPolicy NonExportable `
    -FriendlyName 'ET3290 local SQL demo TLS' -NotAfter (Get-Date).AddYears(2)
$keyFile = Join-Path $env:ProgramData "Microsoft\Crypto\RSA\MachineKeys\$($cert.PrivateKey.CspKeyContainerInfo.UniqueKeyContainerName)"
$acl = Get-Acl -LiteralPath $keyFile
$acl.AddAccessRule([System.Security.AccessControl.FileSystemAccessRule]::new($identity, 'Read', 'Allow'))
Set-Acl -LiteralPath $keyFile -AclObject $acl
$publicFile = Join-Path $evidenceDir 'et3290-local-sql.cer'
Export-Certificate -Cert $cert -FilePath $publicFile | Out-Null
# Tin cậy chứng chỉ tự ký này trên chính máy demo, không phân phối khóa riêng.
Import-Certificate -FilePath $publicFile -CertStoreLocation 'Cert:\LocalMachine\Root' | Out-Null
$backup = @{ Certificate = $previous.Certificate; ForceEncryption = $previous.ForceEncryption; NewThumbprint = $cert.Thumbprint; RegistryPath = $registryPath }
$backup | ConvertTo-Json | Set-Content (Join-Path $evidenceDir 'tls-before.json') -Encoding UTF8
try {
    Set-ItemProperty $registryPath -Name Certificate -Value $cert.Thumbprint.ToLowerInvariant()
    # Runtime tự yêu cầu TLS; giữ ForceEncryption hiện có để không đổi chính sách các ứng dụng khác.
    Restart-Service MSSQLSERVER -ErrorAction Stop
    Write-Host 'SQL Server đã chọn chứng chỉ demo. Cần chạy kiểm kết nối TrustServerCertificate=no để xác nhận.'
} catch {
    Set-ItemProperty $registryPath -Name Certificate -Value ([string]$previous.Certificate)
    Start-Service MSSQLSERVER -ErrorAction SilentlyContinue
    throw
}
