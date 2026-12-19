#requires -RunAsAdministrator
# Bổ sung quyền đọc/chạy project/Python và Modify thư mục kết quả; không thu hồi ACL có sẵn.
$ErrorActionPreference = 'Stop'
$projectDir = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$identity = "$env:COMPUTERNAME\ET3290App"
$account = Get-LocalUser -Name ET3290App
if (-not $account.Enabled) { throw 'Tài khoản ET3290App chưa bật.' }
$pythonHome = & (Join-Path $projectDir '.venv/Scripts/python.exe') -c 'import sys; print(sys.base_prefix)'
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $pythonHome)) { throw 'Không xác định được Python gốc.' }
foreach ($target in @($projectDir, $pythonHome)) {
    $acl = Get-Acl -LiteralPath $target
    $rule = [System.Security.AccessControl.FileSystemAccessRule]::new($identity, 'ReadAndExecute', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
    $acl.AddAccessRule($rule)
    Set-Acl -LiteralPath $target -AclObject $acl
}
$evidenceDir = Join-Path $projectDir 'output/handshake/HS-20261104-01'
New-Item -ItemType Directory -Force -Path $evidenceDir | Out-Null
$acl = Get-Acl -LiteralPath $evidenceDir
$acl.AddAccessRule([System.Security.AccessControl.FileSystemAccessRule]::new($identity, 'Modify', 'ContainerInherit,ObjectInherit', 'None', 'Allow'))
Set-Acl -LiteralPath $evidenceDir -AclObject $acl
Write-Host 'Đã cấp quyền đọc/chạy. Quyền Modify được bổ sung ở thư mục bằng chứng; ACL nhóm có sẵn không bị thay đổi.'
