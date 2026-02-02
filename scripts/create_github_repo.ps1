<#
PowerShell helper to create a GitHub repo and push current project.
Requires either:
  - GitHub CLI (`gh`) already authenticated OR
  - an environment variable GITHUB_TOKEN containing a personal access token (repo scope)

Usage (PowerShell):
  # With gh
  .\scripts\create_github_repo.ps1 -Name "resume_ats_analyzer" -Private:$false

  # With token
  $env:GITHUB_TOKEN = '<your token>'
  .\scripts\create_github_repo.ps1 -Name "resume_ats_analyzer" -Private:$true
#>
param(
  [string]$Name = "resume_ats_analyzer",
  [switch]$Private
)

function Exec([string]$cmd) { Write-Host "> $cmd"; iex $cmd }

# Ensure git is initialized
if (-not (Test-Path .git)) {
  Exec "git init"
  Exec "git add ."
  Exec "git commit -m 'Initial commit'"
}

if (Get-Command gh -ErrorAction SilentlyContinue) {
  $visibility = $Private.IsPresent ? '--private' : '--public'
  Write-Host "Creating repo via gh..."
  Exec "gh repo create $Name $visibility --source=. --remote=origin --push"
  Write-Host "Done. Remote origin set to $(git remote get-url origin)"
  return
}

# fallback: use REST API with GITHUB_TOKEN (env var)
$token = $env:GITHUB_TOKEN
if (-not $token) { Write-Error "No gh CLI and no GITHUB_TOKEN environment variable found. Install gh or set GITHUB_TOKEN."; exit 1 }

$body = @{ name = $Name; private = $Private.IsPresent } | ConvertTo-Json
$resp = Invoke-RestMethod -Uri https://api.github.com/user/repos -Method Post -Body $body -Headers @{ Authorization = "token $token"; 'User-Agent' = 'create-script' }
$remote = $resp.clone_url
Exec "git remote add origin $remote"
Exec "git push -u origin master"
Write-Host "Repository created: $remote"