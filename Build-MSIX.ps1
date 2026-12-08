$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$bundle = Join-Path $root 'dist\Ziply'
$exe = Join-Path $bundle 'Ziply.exe'
if (!(Test-Path -LiteralPath $exe -PathType Leaf) -or !(Test-Path -LiteralPath (Join-Path $bundle '_internal') -PathType Container)) { throw 'Build the complete Ziply executable bundle first with Build-EXE.bat.' }
# Verify PE architecture matches the manifest (AMD64 = 0x8664).
$stream = [IO.File]::OpenRead($exe)
try {
  $reader = New-Object IO.BinaryReader($stream)
  if ($reader.ReadUInt16() -ne 0x5A4D) { throw 'Invalid executable.' }
  $stream.Position = 0x3C
  $stream.Position = $reader.ReadInt32()
  if ($reader.ReadUInt32() -ne 0x4550 -or $reader.ReadUInt16() -ne 0x8664) { throw 'Expected an x64 executable; rebuild with x64 Python.' }
} finally { $stream.Dispose() }
$tool = 'C:\Program Files (x86)\Windows Kits\10\App Certification Kit\MakeAppx.exe'
if (!(Test-Path -LiteralPath $tool)) { $tool = (Get-Command MakeAppx.exe -ErrorAction Stop).Source }
$release = Join-Path $root 'release'
New-Item -ItemType Directory -Path $release -Force | Out-Null
[xml]$manifest = Get-Content -LiteralPath (Join-Path $root 'AppxManifest.xml') -Raw -Encoding UTF8
$version = $manifest.Package.Identity.Version
$output = Join-Path $release "Ziply-$version-x64.msix"
if (Test-Path -LiteralPath $output) { throw "Output already exists: $output. Move it before rebuilding." }
$stage = Join-Path ([IO.Path]::GetTempPath()) ('Ziply-MSIX-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $stage | Out-Null
try {
  Get-ChildItem -LiteralPath $bundle -Force | Copy-Item -Destination $stage -Recurse -Force
  Copy-Item -LiteralPath (Join-Path $root 'AppxManifest.xml') -Destination $stage -Force
  $assets = Join-Path $stage 'assets'
  New-Item -ItemType Directory -Path $assets -Force | Out-Null
  foreach ($name in @('StoreLogo.png','Square150x150Logo.png','Square44x44Logo.png')) {
    Copy-Item -LiteralPath (Join-Path $root "assets\$name") -Destination $assets -Force
  }
  $pending = Join-Path $release ('Ziply-' + [guid]::NewGuid().ToString('N') + '.msix')
  try {
    & $tool pack /d $stage /p $pending
    if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $pending)) { throw "MakeAppx failed ($LASTEXITCODE)." }
    [IO.File]::Move($pending, $output)
  } finally { if (Test-Path -LiteralPath $pending) { Remove-Item -LiteralPath $pending -Force } }
  Get-FileHash -LiteralPath $output -Algorithm SHA256
  Write-Host "Unsigned Store submission package: $output"
} finally { Remove-Item -LiteralPath $stage -Recurse -Force }
