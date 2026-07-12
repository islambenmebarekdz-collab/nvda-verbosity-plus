# يبني حزمة الإضافة verbosityPlus-2.0.0.nvda-addon من مجلد addon
# - يجمع ملفات الترجمة .po إلى .mo أولاً إن وُجد بايثون
# - يكتب مداخل الأرشيف بشرطات مائلة أمامية (/) لأن NVDA يستخرجها بمكتبة zipfile
# - يستثني __pycache__ وملفات .po المصدرية من الحزمة
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$src = Join-Path $root "addon"
$dest = Join-Path $root "verbosityPlus-2.0.0.nvda-addon"

# تجميع الترجمات
$pythonCandidates = @(
    "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
    "python"
)
$python = $null
foreach ($p in $pythonCandidates) {
    if (Get-Command $p -ErrorAction SilentlyContinue) { $python = $p; break }
}
if ($python) {
    & $python (Join-Path $root "scripts\compile_translations.py")
} else {
    Write-Warning "Python not found; skipping translation compilation (.mo files must already exist)."
}

if (Test-Path $dest) { Remove-Item $dest -Force }

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$zip = [System.IO.Compression.ZipFile]::Open($dest, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    Get-ChildItem -Path $src -Recurse -File |
        Where-Object { $_.FullName -notmatch '__pycache__' -and $_.Extension -ne '.po' } |
        ForEach-Object {
            $entryName = $_.FullName.Substring($src.Length + 1) -replace '\\', '/'
            [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                $zip, $_.FullName, $entryName,
                [System.IO.Compression.CompressionLevel]::Optimal
            )
        }
}
finally {
    $zip.Dispose()
}

Write-Host "Built: $dest"
