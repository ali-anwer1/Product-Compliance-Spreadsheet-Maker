# Copies the shareable files of compliance-filler into the repository folder with robocopy - ONLY the files on the
# allow-list in tools\sync_repo.py, and only after its check for private data passes (user, 27 Nov).
# Run from the working folder (PowerShell):
#     powershell -ExecutionPolicy Bypass -File tools\publish_repo.ps1
# The repository folder is Documents\repos\Product-Compliance-Spreadsheet-Maker unless -Dest "<folder>" names another.
# Nothing in the repository folder is ever deleted: files there that are not on the allow-list are listed at the
# end so you can remove them yourself (git rm / GitHub Desktop). Commit and push yourself afterwards.

param([string]$Dest = (Join-Path $env:USERPROFILE "Documents\repos\Product-Compliance-Spreadsheet-Maker"))

$root = (Split-Path -Parent $PSScriptRoot).TrimEnd('\')
$dest = [IO.Path]::GetFullPath($Dest).TrimEnd('\')
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$sync = Join-Path $root "tools\sync_repo.py"

if ($dest -ieq $root -or $dest.StartsWith("$root\", 'OrdinalIgnoreCase') -or $root.StartsWith("$dest\", 'OrdinalIgnoreCase')) {
    Write-Host "Refused: $dest is the working folder, inside it or above it. Use the separate repository folder."
    exit 2
}
if (-not (Test-Path -LiteralPath $dest -PathType Container)) {
    Write-Host "Refused: $dest doesn't exist - create it (or clone the repository there) first."
    exit 2
}

# 1. The check for API keys, client names, e-mails, IC / phone numbers and local paths
& $py $sync --check
if ($LASTEXITCODE -ne 0) { Write-Host "`nNothing copied - fix the problems above in the working folder first."; exit 1 }

# 2. The allow-list, copied folder by folder (robocopy copies only new or changed files)
$files = @(& $py $sync --list)
if ($LASTEXITCODE -ne 0 -or $files.Count -eq 0) { Write-Host "Could not read the allow-list."; exit 1 }
$failed = $false
foreach ($g in ($files | Group-Object { Split-Path -Parent $_ })) {
    $src = if ($g.Name) { Join-Path $root $g.Name } else { $root }
    $dst = if ($g.Name) { Join-Path $dest $g.Name } else { $dest }
    $names = @($g.Group | ForEach-Object { Split-Path -Leaf $_ })
    robocopy $src $dst @names /NJH /NJS /NDL /NP /R:1 /W:1 | Out-Host
    if ($LASTEXITCODE -ge 8) { $failed = $true }   # robocopy: 0-7 = fine, 8+ = something failed
}

# 3. Files in the repository that are not on the allow-list (never deleted here)
$listed = @{}
foreach ($f in $files) { $listed[$f.ToLower()] = $true }
$extra = @(Get-ChildItem -LiteralPath $dest -Recurse -File -Force |
    Where-Object { $_.FullName -notmatch '\\\.git(\\|$)' } |
    ForEach-Object { $_.FullName.Substring($dest.Length + 1) } |
    Where-Object { -not $listed.ContainsKey($_.ToLower()) })
if ($extra.Count) {
    Write-Host "`nIn the repository folder but NOT on the allow-list ($($extra.Count)) - remove them unless you added them on purpose:"
    $extra | ForEach-Object { Write-Host "  ? $_" }
}

if ($failed) { Write-Host "`nSome files could not be copied - see robocopy's lines above."; exit 1 }
Write-Host "`nDone: $($files.Count) allowed files are up to date in $dest. Look at the changes in GitHub Desktop, then commit."
exit 0
