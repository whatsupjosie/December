<#
.SYNOPSIS
  Downloads a registered local AI model into this program's models folder and proves it is the right file.

.DESCRIPTION
  Default: Gemma 4 E2B at Q4, the local model chosen on 2026-11-30 for Alex's reader and offline use.
  The download resumes if the connection drops; run the same command again to continue.
  The finished file is checked against its SHA-256 (the same value pinned in modules/model_registry.py)
  and is only moved into models\ if it matches. Nothing is installed at program startup; this script
  runs only when you run it.

  Works in Windows PowerShell 5.1 and in PowerShell 7.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\install_local_model.ps1
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\install_local_model.ps1 -Alias gemma4-e2b-uncensored
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\install_local_model.ps1 -List
#>
[CmdletBinding()]
param(
    [string]$Alias = 'gemma4-e2b',
    [string]$ModelsDir = '',
    [switch]$List
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

# Each entry's file and sha256 must equal the same alias in modules/model_registry.py
# (tests/test_install_local_model.py checks this).
$Models = [ordered]@{
    'gemma4-e2b' = @{
        File   = 'gemma-4-E2B-it-Q4_0.gguf'
        Url    = 'https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF/resolve/main/gemma-4-E2B-it-Q4_0.gguf'
        Sha256 = '8e30dff3ac4c8434c49a7036fa15564bdbb6044e42bf04550bf1a096ad7e6a52'
        Bytes  = [int64]2841481184
        About  = 'Gemma 4 E2B, Q4. The chosen local model. About 2.8 GB; needs about 3 GB of free memory to run.'
    }
    'gemma4-e2b-uncensored' = @{
        File   = 'Huihui-gemma-4-E2B-it-qat-q4_0-unquantized-abliterated-Q4_K.gguf'
        Url    = 'https://huggingface.co/huihui-ai/Huihui-gemma-4-E2B-it-qat-q4_0-unquantized-abliterated-GGUF/resolve/main/Huihui-gemma-4-E2B-it-qat-q4_0-unquantized-abliterated-Q4_K.gguf'
        Sha256 = '6bc1f421ba870b01a2efbb6904a28bda0ae3ccde57b18eb5e9203c3db05effe9'
        Bytes  = [int64]3416118240
        About  = 'Gemma 4 E2B, uncensored (abliterated) by huihui-ai. About 3.4 GB. Not yet tested in the lab.'
    }
    'gemma4-e2b-q6' = @{
        File   = 'gemma-4-E2B-it-Q6_K.gguf'
        Url    = 'https://huggingface.co/unsloth/gemma-4-E2B-it-GGUF/resolve/main/gemma-4-E2B-it-Q6_K.gguf'
        Sha256 = 'f7b8980ecc1c115898fd8d9a3d421d90becbac984194a44b478669c26815843d'
        Bytes  = [int64]4501721184
        About  = 'Gemma 4 E2B, Q6. Closer to the full model, about twice as slow. About 4.5 GB.'
    }
    'gemma4-e4b' = @{
        File   = 'gemma-4-E4B-it-Q4_0.gguf'
        Url    = 'https://huggingface.co/ggml-org/gemma-4-E4B-it-GGUF/resolve/main/gemma-4-E4B-it-Q4_0.gguf'
        Sha256 = 'a555b900214b477d8880e7832e0b8925e139b0159640036b09fe472b6f2097f2'
        Bytes  = [int64]4590807392
        About  = 'Gemma 4 E4B, Q4. Larger and slower; for a computer with 8 GB of memory or more. About 4.6 GB.'
    }
    'llama3.2-3b' = @{
        File   = 'Llama-3.2-3B-Instruct-Q4_K_M.gguf'
        Url    = 'https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf'
        Sha256 = '6c1a2b41161032677be168d354123594c0e6e67d2b9227c84f296ad037c728ff'
        Bytes  = [int64]2019377696
        About  = 'Llama 3.2 3B, Q4. The previous reader. About 2.0 GB.'
    }
}

if ($List) {
    foreach ($name in $Models.Keys) {
        Write-Host ('{0,-24} {1}' -f $name, $Models[$name].About)
    }
    return
}

if (-not $Models.Contains($Alias)) {
    throw ("Unknown model '{0}'. Run with -List to see the choices." -f $Alias)
}
$entry = $Models[$Alias]

if ([string]::IsNullOrWhiteSpace($ModelsDir)) {
    $ModelsDir = Join-Path (Split-Path -Parent $PSScriptRoot) 'models'
}
if (-not (Test-Path -LiteralPath $ModelsDir)) {
    New-Item -ItemType Directory -Path $ModelsDir | Out-Null
}
$ModelsDir = (Resolve-Path -LiteralPath $ModelsDir).Path
$target = Join-Path $ModelsDir $entry.File
$partial = $target + '.part'

function Get-Sha256([string]$Path) {
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

if (Test-Path -LiteralPath $target) {
    Write-Host ('Checking the model already in {0} ...' -f $ModelsDir)
    if ((Get-Sha256 $target) -eq $entry.Sha256) {
        Write-Host ('Already installed and verified: {0}' -f $entry.File) -ForegroundColor Green
        return
    }
    throw ('{0} is in the models folder but is not the registered file. Move or rename it, then run this again.' -f $entry.File)
}

# Free space: the whole file plus a little room.
$drive = New-Object System.IO.DriveInfo ([System.IO.Path]::GetPathRoot($ModelsDir))
$have = 0
if (Test-Path -LiteralPath $partial) { $have = (Get-Item -LiteralPath $partial).Length }
$needed = $entry.Bytes - $have + 100MB
if ($drive.AvailableFreeSpace -lt $needed) {
    throw ('Not enough free space on {0}: about {1:N1} GB needed, {2:N1} GB free.' -f $drive.Name, ($needed / 1GB), ($drive.AvailableFreeSpace / 1GB))
}

Write-Host $entry.About
Write-Host ('Downloading to {0}' -f $partial)
Write-Host 'This is a large download. Wi-Fi is best. If it stops, run the same command again and it picks up where it left off.'

$curl = Get-Command 'curl.exe' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if ($null -eq $curl -and $PSVersionTable.PSVersion.Major -ge 6 -and -not $IsWindows) {
    $curl = Get-Command 'curl' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
}
if ($null -ne $curl) {
    # -C - resumes a partial file; --retry rides out short drops; -f fails on HTTP errors instead of saving them.
    & $curl.Source -L -f --retry 5 --retry-delay 5 -C - -o $partial $entry.Url
    if ($LASTEXITCODE -ne 0) {
        throw ('The download stopped (curl exit code {0}). Run the same command again to continue.' -f $LASTEXITCODE)
    }
} else {
    Import-Module BitsTransfer
    if (Test-Path -LiteralPath $partial) { Remove-Item -LiteralPath $partial }
    Start-BitsTransfer -Source $entry.Url -Destination $partial -DisplayName ('PubCast model ' + $Alias)
}

$size = (Get-Item -LiteralPath $partial).Length
if ($size -ne $entry.Bytes) {
    throw ('The download is {0:N0} bytes; the model is {1:N0}. Run the same command again to continue.' -f $size, $entry.Bytes)
}
Write-Host 'Checking the file (this takes a minute) ...'
$digest = Get-Sha256 $partial
if ($digest -ne $entry.Sha256) {
    Remove-Item -LiteralPath $partial
    throw 'The downloaded file does not match the registered model and was deleted. Run the command again for a fresh download.'
}
Move-Item -LiteralPath $partial -Destination $target
Write-Host ('Installed and verified: {0}' -f $target) -ForegroundColor Green
if ($Alias -eq 'gemma4-e2b') {
    Write-Host 'This is already the default model for Alex''s reader.'
} else {
    Write-Host ('To use it for Alex''s reader, set PUBCAST_AFFECT_MODEL={0}' -f $Alias)
}
Write-Host ('To chat with it through the local launcher: python run_smollm.py --model {0}' -f $Alias)
