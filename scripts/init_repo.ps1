# PowerShell script to initialize the git repository.
#
# Run from the project root:
#   cd C:\Users\EgorY\Research_bot
#   powershell -ExecutionPolicy Bypass -File scripts\init_repo.ps1
#
# Why this is needed: trying to run `git init` from the linux sandbox
# left a corrupted .git directory (git's atomic ops break on the mount).
# This script removes that and re-initializes the repository natively
# from Windows.

$ErrorActionPreference = "Stop"

# 0. Make sure we are in the right directory.
if (-not (Test-Path "pyproject.toml") -or -not (Test-Path "app/main.py")) {
    Write-Error "This script must be run from the Research_bot root (pyproject.toml + app/main.py). Current: $(Get-Location)"
}

# 1. Remove the corrupted .git directory if present.
if (Test-Path ".git") {
    Write-Host "Removing existing .git/ directory..."
    Get-ChildItem .git -Recurse -Force | ForEach-Object {
        try { $_.Attributes = 'Normal' } catch {}
    }
    Remove-Item -Recurse -Force .git
}

# 2. Verify git is available.
$gitVersion = git --version
Write-Host "git: $gitVersion"

# 3. Initialize repository with main as default branch.
git init -b main | Out-Null

# 4. Local user.name / user.email (only for this repo).
#    Change to your own data if needed.
git config user.name "Zhora"
git config user.email "egoryanko@gmail.com"

# 5. Safety check: .env (if it exists) must be gitignored.
if (Test-Path ".env") {
    $ignored = git check-ignore .env 2>$null
    if (-not $ignored) {
        Write-Error ".env is NOT ignored by .gitignore. Fix .gitignore before committing."
    }
}

# 6. Stage and commit.
git add .
Write-Host ""
Write-Host "--- Staged files ---"
git status --short

$commitMessage = @"
Stage 1 MVP: Binance announcements -> Telegram

- Async polling Binance CMS endpoint each 30s
- Postgres dedup by (source_id, external_id)
- Telegram main/debug channels via aiogram
- SQLAlchemy 2.0 + Alembic migrations (sources, raw_events, signals, bot_state)
- pydantic-settings config, structlog JSON logging
- systemd unit, logrotate, backup script
- README with step-by-step VPS + keys + deploy instructions
"@

git commit -m $commitMessage | Out-Null

Write-Host ""
Write-Host "--- Log ---"
git log --oneline

Write-Host ""
Write-Host "Done. Repository initialized, first commit created."
Write-Host ""
Write-Host "Next step:"
Write-Host "  1. Create an EMPTY repository on github.com (no README, no .gitignore)."
Write-Host "  2. Copy its URL and run:"
Write-Host ""
Write-Host "       git remote add origin https://github.com/<USER>/<REPO>.git"
Write-Host "       git push -u origin main"
Write-Host ""
Write-Host "On push GitHub will ask for username and password. The password is a"
Write-Host "Personal Access Token (regular account password no longer accepted)."
Write-Host "Create a PAT: https://github.com/settings/tokens (scope: repo)"
