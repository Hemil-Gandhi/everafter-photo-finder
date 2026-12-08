param(
  [Parameter(Mandatory = $true, Position = 0)]
  [string]$Url
)

$ErrorActionPreference = "Stop"
$Url = $Url.Trim().TrimEnd('/')

if ($Url -notmatch '^https?://[^/\s]+') {
  throw "Pass the backend origin, for example https://everafter-api.onrender.com"
}

$configPath = Join-Path $PSScriptRoot "..\frontend\vercel.json"
$config = Get-Content -Raw -Path $configPath | ConvertFrom-Json

$apiRewrite = $config.rewrites | Where-Object { $_.source -eq '/api/:path*' } | Select-Object -First 1
if (-not $apiRewrite) {
  throw "Could not find the /api rewrite in frontend/vercel.json"
}

$apiRewrite.destination = "$Url/api/:path*"
$json = $config | ConvertTo-Json -Depth 20
[System.IO.File]::WriteAllText(
  (Resolve-Path $configPath),
  $json,
  (New-Object System.Text.UTF8Encoding($false))
)

Write-Host "Vercel /api now points at $Url" -ForegroundColor Green
Write-Host "Next: review frontend/vercel.json, commit it, and redeploy the UI."
