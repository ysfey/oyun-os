# Boots a disk image (default out\oyun-os.img) the way a USB stick would: as a writable 28.9 GB disk, UEFI.
param(
    [switch]$Fresh,      # rebuild the virtual USB disk from the image
    [switch]$ExtraDisk,  # attach a second disk that must never be modified
    [string]$Image       # image to boot, relative to the project folder
)
$ErrorActionPreference = 'Stop'

$vbox    = 'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'
$name    = 'OyunOS-Test'
$marker  = 'oyun-os test vm'
$root    = Split-Path $PSScriptRoot -Parent
if (-not $Image) { $Image = 'out\oyun-os.img' }
$source  = Join-Path $root $Image
$usbSize = 30991859712
$folder  = Join-Path (((& $vbox list systemproperties) -match '^Default machine folder:' -replace '^Default machine folder:\s*', '')[0]) $name
$usb     = Join-Path $folder 'usb.vdi'
$extra   = Join-Path $folder 'extra.vdi'

function Invoke-VBox {
    & $vbox @args
    if ($LASTEXITCODE -ne 0) { throw "VBoxManage $($args[0]) failed with exit code $LASTEXITCODE" }
}

if ((& $vbox list vms) -match "^`"$name`" ") {
    # Only touch a VM this script created.
    if (-not ((& $vbox showvminfo $name --machinereadable) -match "^description=`"$marker")) {
        throw "VM '$name' was not created by this script. Nothing changed."
    }
    if ((& $vbox showvminfo $name --machinereadable) -match '^VMState="running"') { throw "'$name' is running. Shut it down first." }
}
else {
    Invoke-VBox createvm --name $name --ostype Debian_64 --register
    Invoke-VBox modifyvm $name --description $marker --memory 4096 --cpus 1 --ioapic on --firmware efi --rtc-use-utc on `
        --graphicscontroller vmsvga --vram 128 --audio-enabled on --audio-driver null --audio-out on --usb-ohci on
    Invoke-VBox modifyvm $name --nic1 nat --nat-pf1 'ssh,tcp,127.0.0.1,2223,,22'
    Invoke-VBox storagectl $name --name SATA --add sata --portcount 2 --bootable on
    $Fresh = $true
}

if ($Fresh) {
    if (Test-Path $usb) {
        Invoke-VBox storageattach $name --storagectl SATA --port 0 --device 0 --type hdd --medium none
        Invoke-VBox closemedium disk $usb --delete
    }
    Invoke-VBox convertfromraw $source $usb --format VDI
    Invoke-VBox modifymedium disk $usb --resizebyte $usbSize
    Invoke-VBox storageattach $name --storagectl SATA --port 0 --device 0 --type hdd --medium $usb
}

if ($ExtraDisk) {
    if (-not (Test-Path $extra)) { Invoke-VBox createmedium disk --filename $extra --size 10240 }
    Invoke-VBox storageattach $name --storagectl SATA --port 1 --device 0 --type hdd --medium $extra
}
elseif ((& $vbox showvminfo $name --machinereadable) -match '^"SATA-1-0"="(?!none")') {
    Invoke-VBox storageattach $name --storagectl SATA --port 1 --device 0 --type hdd --medium none
}

Invoke-VBox startvm $name --type headless
