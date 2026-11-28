$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Dest = Join-Path $Root "tools\downloads"
New-Item -ItemType Directory -Force -Path $Dest | Out-Null

function Get-LatestAsset($repo, $pattern) {
    $rel = Invoke-RestMethod -Uri "https://api.github.com/repos/$repo/releases/latest" -Headers @{ "User-Agent" = "a6700fw" }
    $asset = $rel.assets | Where-Object { $_.name -like $pattern } | Select-Object -First 1
    if (-not $asset) { throw "No asset matching $pattern in $($rel.tag_name)" }
    return @{ Tag = $rel.tag_name; Asset = $asset }
}

$targets = @(
    @{ Repo = "xyzhangxin/sony-a6700-powerful"; Pattern = "*Windows*x64*"; Out = "Powerful6700-win.zip" },
    @{ Repo = "Dant5/ShutterUnlock-a6700"; Pattern = "*.zip"; Out = "ShutterUnlock-a6700.zip" }
)

foreach ($t in $targets) {
    try {
        $info = Get-LatestAsset $t.Repo $t.Pattern
        $url = $info.Asset.browser_download_url
        $outFile = Join-Path $Dest ("{0}_{1}_{2}" -f ($t.Repo -replace "/", "_"), $info.Tag, $t.Out)
        Write-Host "Downloading $($info.Tag) -> $outFile"
        Invoke-WebRequest -Uri $url -OutFile $outFile -Headers @{ "User-Agent" = "a6700fw" }
    } catch {
        Write-Warning "$($t.Repo): $_"
    }
}

Write-Host "Done. Extract installers manually from tools\downloads"