param(
    [Parameter(Mandatory = $true)][string]$Target,
    [Parameter(Mandatory = $true)][string]$Destination,
    [Parameter(Mandatory = $true)][string]$Icon,
    [string]$WorkingDirectory = ""
)

$ErrorActionPreference = "Stop"
$targetPath = [IO.Path]::GetFullPath($Target)
$destinationPath = [IO.Path]::GetFullPath($Destination)
$iconPath = [IO.Path]::GetFullPath($Icon)
$workPath = if ($WorkingDirectory) {
    [IO.Path]::GetFullPath($WorkingDirectory)
} else {
    Split-Path -Parent $targetPath
}

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($destinationPath)
$shortcut.TargetPath = $targetPath
$shortcut.WorkingDirectory = $workPath
$shortcut.IconLocation = "$iconPath,0"
$shortcut.Description = "autowzry launcher"
$shortcut.Save()
Write-Output "Shortcut: $destinationPath"
