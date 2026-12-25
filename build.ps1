param(
    [string]$Python = 'python',
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$outputDir = Join-Path $root 'dist'
$output = Join-Path $outputDir 'ams-adf-import-windows-x64.oxt'
$calendarOutput = Join-Path $outputDir 'calc-calendar.oxt'
$ipythonOutput = Join-Path $outputDir 'calc-ipython-console.oxt'
if (-not $IsWindows -and $env:OS -ne 'Windows_NT') { throw 'Windows uzerinde derleme gereklidir.' }
foreach ($target in @($output, $calendarOutput, $ipythonOutput)) {
    if ((Test-Path $target) -and -not $Force) { throw "Cikti zaten mevcut: $target. Yeniden olusturmak icin -Force kullanin." }
}
$null = New-Item -ItemType Directory -Path $outputDir -Force
& $Python -c "import sys; sys.exit(0 if sys.maxsize > 2**32 else 1)"
if ($LASTEXITCODE -ne 0) { throw '64-bit Python gereklidir.' }
$corePython = & $Python -c "import os, sys; print(os.path.join(sys.base_prefix, 'bin', 'python.exe') if not os.path.isfile(sys.executable) else '')"
if ($LASTEXITCODE -ne 0) { throw "Python yolu belirlenemedi (kod $LASTEXITCODE)." }
$originalPath = $env:PATH
$temp = Join-Path ([System.IO.Path]::GetTempPath()) ("hdf5-build-" + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $temp | Out-Null
try {
    if ($corePython) {
        if (-not (Test-Path -LiteralPath $corePython -PathType Leaf)) { throw "Python calistirilabilir dosyasi bulunamadi: $corePython" }
        $Python = $corePython
        $coreDir = Split-Path -Parent (Split-Path -Parent $corePython)
        $env:PATH = "$(Split-Path -Parent $coreDir);$originalPath"
    }
    & $Python -m PyInstaller --noconfirm --onefile --console --collect-data setuptools --name hdf_worker `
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
    $calendarFiles = 'META-INF', 'Addons.xcu', 'Jobs.xcu', 'description.xml', 'calc_calendar.py', 'calendar_core.py' | ForEach-Object { Join-Path $root "calendar-extension\$_" }
    $calendarZip = Join-Path $temp 'calc-calendar.zip'
    Compress-Archive -Path $calendarFiles -DestinationPath $calendarZip
    $ipythonSource = Join-Path $root 'ipython-extension'
    $ipythonFiles = @(
        'META-INF\manifest.xml',
        'description.xml',
        'registry\org\openoffice\Office\UI\Factories.xcu',
        'registry\org\openoffice\Office\UI\Sidebar.xcu',
        'icons\ipython.svg',
        'ipython_console.py',
        'console_runtime.py',
        'console_history.py',
        'live_cells.py'
    )
    $ipythonStage = Join-Path $temp 'ipython-extension'
    foreach ($relativePath in $ipythonFiles) {
        $sourcePath = Join-Path $ipythonSource $relativePath
        $stagedPath = Join-Path $ipythonStage $relativePath
        $stagedDirectory = Split-Path -Parent $stagedPath
        $null = New-Item -ItemType Directory -Path $stagedDirectory -Force
        Copy-Item -LiteralPath $sourcePath -Destination $stagedPath
    }
    $ipythonZip = Join-Path $temp 'calc-ipython-console.zip'
    Compress-Archive -Path (Join-Path $ipythonStage '*') -DestinationPath $ipythonZip
    Move-Item -LiteralPath $zip -Destination $output -Force:$Force
    Move-Item -LiteralPath $calendarZip -Destination $calendarOutput -Force:$Force
    Move-Item -LiteralPath $ipythonZip -Destination $ipythonOutput -Force:$Force
    Write-Host "Olusturuldu: $output"
    Write-Host "Olusturuldu: $calendarOutput"
    Write-Host "Olusturuldu: $ipythonOutput"
}
finally {
    $env:PATH = $originalPath
    Remove-Item -LiteralPath $temp -Recurse -Force
}
