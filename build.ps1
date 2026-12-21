param(
    [string]$Python = 'python',
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$outputDir = Join-Path $root 'dist'
$output = Join-Path $outputDir 'hdf5-import-windows-x64.oxt'
if (-not $IsWindows -and $env:OS -ne 'Windows_NT') { throw 'Windows uzerinde derleme gereklidir.' }
if ((Test-Path $output) -and -not $Force) { throw "Cikti zaten mevcut: $output. Yeniden olusturmak icin -Force kullanin." }
$null = New-Item -ItemType Directory -Path $outputDir -Force
& $Python -c "import sys; sys.exit(0 if sys.maxsize > 2**32 else 1)"
if ($LASTEXITCODE -ne 0) { throw '64-bit Python gereklidir.' }
$temp = Join-Path ([System.IO.Path]::GetTempPath()) ("hdf5-build-" + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $temp | Out-Null
try {
    & $Python -m PyInstaller --noconfirm --onefile --console --name hdf_worker `
        --distpath (Join-Path $temp 'dist') --workpath (Join-Path $temp 'work') `
        --specpath $temp (Join-Path $root 'extension\hdf_worker.py')
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller basarisiz oldu (kod $LASTEXITCODE)." }
    & $Python (Join-Path $root 'collect_licenses.py') (Join-Path $temp 'LICENSES')
    if ($LASTEXITCODE -ne 0) { throw "Lisans dosyalari toplanamadi (kod $LASTEXITCODE)." }
    $files = 'META-INF', 'Addons.xcu', 'description.xml', 'hdf_import.py' | ForEach-Object { Join-Path $root "extension\$_" }
    $files += Join-Path $temp 'dist\hdf_worker.exe'
    $files += Join-Path $temp 'LICENSES'
    $zip = Join-Path $temp 'hdf5-import.zip'
    Compress-Archive -Path $files -DestinationPath $zip
    Move-Item -LiteralPath $zip -Destination $output -Force:$Force
    Write-Host "Olusturuldu: $output"
}
finally {
    Remove-Item -LiteralPath $temp -Recurse -Force
}
