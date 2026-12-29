$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
if ($args[0] -ne '--uv-path' -and $args[0] -in @('runtime.py','framing.py','pipeline.py','listen.py','plan.py','report.py','export.py','align.py','render.py','transcribe.py')) {
  foreach ($name in @('python.exe','python3.exe')) {
    $py = Get-Command $name -ErrorAction SilentlyContinue
    if ($py -and $py.Source -notlike '*WindowsApps*') {
      & $py.Source -c 'import sys; sys.exit(sys.version_info < (3,9))'
      if ($LASTEXITCODE -eq 0) {
        $script = Join-Path $PSScriptRoot $args[0]
        $rest = @($args | Select-Object -Skip 1)
        & $py.Source -B $script @rest
        exit $LASTEXITCODE
      }
    }
  }
}
$root = if ($env:LECTURE_HOME) { $env:LECTURE_HOME } else { Join-Path $HOME '.lecture-skills' }
$tool = Join-Path $root 'uv-0.11.6.exe'
if (Get-Command uv.exe -ErrorAction SilentlyContinue) {
  $tool = (Get-Command uv.exe).Source
} elseif (!(Test-Path $tool)) {
  $tmp = New-Item -ItemType Directory -Force -Path (Join-Path $root ([guid]::NewGuid().ToString()))
  $zip = Join-Path $tmp.FullName 'uv.zip'
  Invoke-WebRequest -UseBasicParsing -Uri 'https://files.pythonhosted.org/packages/a5/33/1983ce113c538a856f2d620d16e39691962ecceef091a84086c5785e32e5/uv-0.11.6-py3-none-win_amd64.whl' -OutFile $zip
  if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne 'a28bea69c1186303d1200f155c7a28c449f8a4431e458fcf89360cc7ef546e40') { throw 'uv checksum failed' }
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  $archive = [IO.Compression.ZipFile]::OpenRead($zip)
  try {
    $entry = $archive.Entries | Where-Object { $_.FullName -like '*/scripts/uv.exe' } | Select-Object -First 1
    [IO.Compression.ZipFileExtensions]::ExtractToFile($entry,$tool)
  } finally { $archive.Dispose() }
  Remove-Item -LiteralPath $zip
  Remove-Item -LiteralPath $tmp.FullName
}
$env:LECTURE_UV = $tool
if ($args[0] -eq '--uv-path') { Write-Output $tool; exit 0 }
if ($args[0] -notin @('runtime.py','framing.py','pipeline.py','listen.py','plan.py','report.py','export.py','align.py','render.py','transcribe.py')) { throw 'Unknown script' }
$script = Join-Path $PSScriptRoot $args[0]
$rest = @($args | Select-Object -Skip 1)
& $tool run --no-project --no-config --python 3.11 python -B $script @rest
exit $LASTEXITCODE
