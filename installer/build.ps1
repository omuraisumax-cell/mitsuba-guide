$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$build = Join-Path $repo 'build-setup'
New-Item -ItemType Directory -Path $build -Force | Out-Null
$pythonZip = Join-Path $build 'python.zip'
$numpyZip = Join-Path $build 'numpy.zip'
$pythonSha = '90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159'
$numpySha = '20145b11776d2f7570cd61351b156a51d3a341822282095baa819d87272bc710'
function Assert-Hash($path,$sha) {
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $sha) { throw "Checksum mismatch: $path" }
}
if (!(Test-Path -LiteralPath $pythonZip)) {
    Invoke-WebRequest 'https://www.python.org/ftp/python/3.14.10/python-3.14.10-embed-amd64.zip' -OutFile $pythonZip
}
Assert-Hash $pythonZip $pythonSha
if (!(Test-Path -LiteralPath $numpyZip)) {
    $wheel = (Invoke-RestMethod 'https://pypi.org/pypi/numpy/2.5.5/json').urls |
        Where-Object filename -eq 'numpy-2.5.5-cp314-cp314-win_amd64.whl'
    if ($wheel.digests.sha256 -ne $numpySha -or !([Uri]$wheel.url).Host.Equals('files.pythonhosted.org')) { throw 'Unexpected wheel metadata' }
    Invoke-WebRequest $wheel.url -OutFile $numpyZip
}
Assert-Hash $numpyZip $numpySha
$run = Join-Path $build ('run-' + [Guid]::NewGuid().ToString('N'))
$payload = Join-Path $run 'payload'
$runtime = Join-Path $payload 'runtime'
$source = Join-Path $payload 'source'
New-Item -ItemType Directory -Path $runtime,$source,(Join-Path $payload 'installer') | Out-Null
Expand-Archive -LiteralPath $pythonZip -DestinationPath $runtime
$signature = Get-AuthenticodeSignature (Join-Path $runtime 'python.exe')
if ($signature.Status -ne 'Valid') { throw "Python executable signature: $($signature.Status)" }
Write-Host "Python signature: $($signature.SignerCertificate.Subject)"
$site = Join-Path $runtime 'site-packages'
Expand-Archive -LiteralPath $numpyZip -DestinationPath $site
if (Get-ChildItem $site -Directory -Filter '*.data') { throw 'Unexpected wheel .data layout' }
[IO.File]::WriteAllLines((Join-Path $runtime 'python314._pth'),@('python314.zip','.','site-packages','..\source','..\source\collector','..\installer'),[Text.Encoding]::ASCII)
$paths = git -C $repo ls-files -- source
if ($LASTEXITCODE -or !$paths) { throw 'git ls-files failed' }
foreach ($path in $paths) {
    if ($path -match '(^|/)(data|__pycache__|\.git|\.venv)(/|$)' -or $path -match '\.(sqlite3?|db|gguf|safetensors|wav|log)$') { throw "Unexpected tracked data: $path" }
    $dest=Join-Path $payload $path
    New-Item -ItemType Directory -Path (Split-Path $dest -Parent) -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $repo $path) -Destination $dest
}
foreach ($name in @('setup_flow.py','launch.py')) { Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination (Join-Path $payload 'installer') }
Copy-Item -LiteralPath (Join-Path $repo 'README.md') -Destination (Join-Path $payload 'README.md')
$py=Join-Path $runtime 'python.exe'
& $py -B -c "import numpy,sqlite3,sys; assert sys.version_info[:2]==(3,14); assert numpy.__version__=='2.5.5'; print(sys.version,numpy.__version__,sqlite3.sqlite_version)"
if ($LASTEXITCODE) { throw 'Runtime smoke failed' }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive=Join-Path $run 'payload.zip'
[IO.Compression.ZipFile]::CreateFromDirectory($payload,$archive,[IO.Compression.CompressionLevel]::Optimal,$false)
$sha=(Get-FileHash $archive -Algorithm SHA256).Hash.ToLowerInvariant()
$info=Join-Path $run 'PayloadInfo.cs'
[IO.File]::WriteAllText($info,('internal static class PayloadInfo { public const string Sha256 = "'+$sha+'"; }'))
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (!(Test-Path -LiteralPath $csc)) { throw '.NET Framework C# compiler unavailable' }
$exe=Join-Path $run 'MitsubaSetup.exe'
& $csc /nologo /target:exe /platform:x64 /optimize+ /codepage:65001 /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /r:Microsoft.CSharp.dll "/resource:$archive,payload.zip" "/out:$exe" (Join-Path $PSScriptRoot 'Setup.cs') $info
if ($LASTEXITCODE -or !(Test-Path -LiteralPath $exe)) { throw 'Compiler failed' }
Copy-Item -LiteralPath $exe -Destination (Join-Path $build 'MitsubaSetup.exe') -Force
$exeSha=(Get-FileHash $exe -Algorithm SHA256).Hash.ToLowerInvariant()
[IO.File]::WriteAllLines((Join-Path $build 'MitsubaSetup.sha256'),@("$exeSha  MitsubaSetup.exe"),[Text.Encoding]::ASCII)
Write-Host "Build: $exe"
Write-Host "SHA256: $exeSha"
