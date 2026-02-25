param(
  [string]$Root = (Get-Location).Path
)

Set-StrictMode -Version Latest

$excludeDirs = @(
  'node_modules','.git','.next','dist','build','coverage',
  '__pycache__','.venv','venv','.mypy_cache','.pytest_cache','.ruff_cache'
)

$sourceExt = @(
  '.py','.ts','.tsx','.js','.jsx','.java','.kt','.go','.rs',
  '.c','.cpp','.h','.hpp','.cs','.php','.rb','.swift','.scala',
  '.sql','.html','.css','.scss','.sass','.less'
)

$docConfigExt = @(
  '.md','.txt','.json','.yml','.yaml','.toml','.ini','.cfg','.conf',
  '.env','.sh','.ps1','.bat','.cmd'
)

function Get-Category([string]$path) {
  $name = [System.IO.Path]::GetFileName($path)
  $ext = [System.IO.Path]::GetExtension($path).ToLowerInvariant()
  if ($name -ieq 'Dockerfile') { return 'source' }
  if ($sourceExt -contains $ext) { return 'source' }
  if ($docConfigExt -contains $ext) { return 'doc/config' }
  return $null
}

function Is-Excluded([string]$path) {
  foreach ($d in $excludeDirs) {
    $needle = "${([System.IO.Path]::DirectorySeparatorChar)}$d${([System.IO.Path]::DirectorySeparatorChar)}"
    if ($path -like "*$needle*") { return $true }
  }
  return $false
}

$rootFull = (Resolve-Path -LiteralPath $Root).Path

$items = Get-ChildItem -LiteralPath $rootFull -Recurse -File -Force -ErrorAction SilentlyContinue |
  Where-Object { -not (Is-Excluded $_.FullName) } |
  ForEach-Object {
    $cat = Get-Category $_.FullName
    if ($null -eq $cat) { return }
    [PSCustomObject]@{
      Path = $_.FullName
      Name = $_.Name
      Ext  = ([System.IO.Path]::GetExtension($_.FullName).ToLowerInvariant())
      Category = $cat
    }
  } |
  Where-Object { $_ -ne $null }

$totals = @{}
$byType = @{}

foreach ($f in $items) {
  if (-not $totals.ContainsKey($f.Category)) {
    $totals[$f.Category] = [PSCustomObject]@{ Files = 0; Lines = 0; NonEmpty = 0 }
  }
  $totals[$f.Category].Files++

  $typeKey = if ($f.Name -ieq 'Dockerfile') {
    'Dockerfile'
  } elseif ([string]::IsNullOrWhiteSpace($f.Ext)) {
    '(no ext)'
  } else {
    $f.Ext
  }

  if (-not $byType.ContainsKey($typeKey)) {
    $byType[$typeKey] = [PSCustomObject]@{ Files = 0; Lines = 0; NonEmpty = 0; Category = $f.Category }
  }
  $byType[$typeKey].Files++

  try {
    foreach ($line in [System.IO.File]::ReadLines($f.Path)) {
      $totals[$f.Category].Lines++; $byType[$typeKey].Lines++
      if ($line.Trim().Length -gt 0) { $totals[$f.Category].NonEmpty++; $byType[$typeKey].NonEmpty++ }
    }
  } catch {
    # ignore unreadable files
  }
}

$all = [PSCustomObject]@{ Files = 0; Lines = 0; NonEmpty = 0 }
foreach ($k in $totals.Keys) {
  $all.Files += $totals[$k].Files
  $all.Lines += $totals[$k].Lines
  $all.NonEmpty += $totals[$k].NonEmpty
}

Write-Output "TOTAL (included files): files=$($all.Files) lines=$($all.Lines) nonEmpty=$($all.NonEmpty)"
foreach ($k in @('source','doc/config')) {
  if ($totals.ContainsKey($k)) {
    $v = $totals[$k]
    Write-Output "${k}: files=$($v.Files) lines=$($v.Lines) nonEmpty=$($v.NonEmpty)"
  }
}

Write-Output ""
Write-Output "Top file types by non-empty lines:"
$byType.GetEnumerator() |
  ForEach-Object {
    [PSCustomObject]@{ Type = $_.Key; Category = $_.Value.Category; Files = $_.Value.Files; Lines = $_.Value.Lines; NonEmpty = $_.Value.NonEmpty }
  } |
  Sort-Object NonEmpty -Descending |
  Select-Object -First 15 |
  Format-Table -AutoSize
