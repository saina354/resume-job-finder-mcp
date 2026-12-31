# Run from the project folder:  powershell -ExecutionPolicy Bypass -File .\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Check { if ($LASTEXITCODE -ne 0) { throw "The last command failed. See the message above." } }

if (-not (Test-Path ".venv")) { py -3 -m venv .venv; Check }
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $python -c "import sys; sys.exit(sys.version_info < (3, 11))"; Check
& $python -m pip install -r requirements.txt; Check
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
& $python -m pytest -q; Check

$config = @{ mcpServers = @{ "resume-job-finder" = @{ command = $python; args = @((Join-Path $PSScriptRoot "main.py")) } } }
Write-Host "`nAdd this to claude_desktop_config.json (Edit config):`n"
$config | ConvertTo-Json -Depth 5
