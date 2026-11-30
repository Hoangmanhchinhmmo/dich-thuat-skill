$ErrorActionPreference = 'Stop'
$settings = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path (Split-Path -Parent $PSScriptRoot) 'windows-runtime.json') | ConvertFrom-Json
$env:PYTHONIOENCODING = 'utf-8'
& $settings.python -X utf8 -B (Join-Path $PSScriptRoot 'episode.py') @args
exit $LASTEXITCODE
