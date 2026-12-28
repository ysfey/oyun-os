# Creates the Debian VM that builds the ISO. Never modifies an existing VM.
param([switch]$DryRun)
$ErrorActionPreference = 'Stop'

$vbox    = 'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'
$name    = 'OyunOS-Builder'
$root    = Split-Path $PSScriptRoot -Parent
$cache   = Join-Path $root 'cache'
$iso     = Join-Path $cache 'debian-13.8.0-amd64-netinst.iso'
$isoHash = '3770c7a54890f7574a68a8b402e553806a81d6bccfb379554caad3a9a857931e'
$key     = Join-Path $cache 'oyunos.key'
$sshConf = Join-Path $cache 'ssh_config'

function Invoke-VBox {
    & $vbox @args
    if ($LASTEXITCODE -ne 0) { throw "VBoxManage $($args[0]) failed with exit code $LASTEXITCODE" }
}

if ((& $vbox list vms) -match "^`"$name`" ") { throw "VM '$name' already exists. Nothing changed." }
if (-not (Test-Path $iso)) { throw "Missing $iso" }
if ((Get-FileHash $iso -Algorithm SHA256).Hash -ne $isoHash) { throw 'Debian ISO hash mismatch' }
if (Get-NetTCPConnection -State Listen -LocalPort 2222 -ErrorAction SilentlyContinue) { throw 'Port 2222 is in use' }

if (-not (Test-Path $key)) {
    & ssh-keygen.exe -q -t ed25519 -N '""' -C 'oyunos-build' -f $key
    if ($LASTEXITCODE -ne 0) { throw 'ssh-keygen failed' }
}
$publicKey = (Get-Content "$key.pub" -Raw).Trim()

$template = Join-Path $cache 'preseed.cfg'
$preseed = (Get-Content (Join-Path $PSScriptRoot 'builder-preseed.cfg') -Raw).Replace('@@PUBLIC_KEY@@', $publicKey).Replace("`r`n", "`n")
[IO.File]::WriteAllText($template, $preseed, (New-Object Text.UTF8Encoding $false))

$keyPath   = $key.Replace('\', '/')
$knownPath = (Join-Path $cache 'known_hosts').Replace('\', '/')
$conf = foreach ($entry in @(@('oyunos-builder', 2222, 'builder'), @('oyunos-test', 2223, 'oyuncu'))) {
@"
Host $($entry[0])
    HostName 127.0.0.1
    Port $($entry[1])
    User $($entry[2])
    IdentityFile "$keyPath"
    IdentitiesOnly yes
    UserKnownHostsFile "$knownPath"
    StrictHostKeyChecking accept-new
    ConnectTimeout 5

"@
}
[IO.File]::WriteAllText($sshConf, (($conf -join '').Replace("`r`n", "`n")), (New-Object Text.UTF8Encoding $false))

if ($DryRun) { Write-Host 'Dry run: inputs are valid, no VM created'; return }

$folder = ((& $vbox list systemproperties) -match '^Default machine folder:' -replace '^Default machine folder:\s*', '')[0]
$disk = Join-Path $folder "$name\$name.vdi"

Invoke-VBox createvm --name $name --ostype Debian_64 --register
# One CPU: with Hyper-V active on the host, the installer froze with four.
Invoke-VBox modifyvm $name --memory 3072 --cpus 1 --ioapic on --rtc-use-utc on --graphicscontroller vmsvga --vram 16 --audio-enabled off
Invoke-VBox modifyvm $name --nic1 nat --nat-pf1 'ssh,tcp,127.0.0.1,2222,,22'
Invoke-VBox createmedium disk --filename $disk --size 51200 --variant Standard
Invoke-VBox storagectl $name --name SATA --add sata --portcount 2 --bootable on
Invoke-VBox storageattach $name --storagectl SATA --port 0 --device 0 --type hdd --medium $disk
Invoke-VBox storageattach $name --storagectl SATA --port 1 --device 0 --type dvddrive --medium emptydrive

# Logins use the key only, so the random password is never kept.
$bytes = New-Object byte[] 24
$rng = [Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$passwordFile = Join-Path $cache 'install-password.tmp'
try {
    [IO.File]::WriteAllText($passwordFile, ([BitConverter]::ToString($bytes) -replace '-', ''))
    Invoke-VBox unattended install $name "--iso=$iso" --user=builder "--user-password-file=$passwordFile" `
        --hostname=oyunos-builder.local --locale=en_US --country=TR --time-zone=Europe/Istanbul `
        "--script-template=$template" --start-vm=headless
}
finally {
    Remove-Item $passwordFile -ErrorAction SilentlyContinue
}
Write-Host "Installing. Connect later with: ssh -F `"$sshConf`" oyunos-builder"
