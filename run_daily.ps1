$ProjectRoot = $PSScriptRoot
Set-Location $ProjectRoot

Get-Content "$ProjectRoot\.env" -ErrorAction Stop | ForEach-Object {
    if ($_ -and $_ -notmatch '^#') {
        $name, $value = $_ -split '=', 2
        [Environment]::SetEnvironmentVariable($name.Trim(), $value.Trim(), "Process")
    }
}

& "$ProjectRoot\.venv\Scripts\python.exe" "$ProjectRoot\news_agent.py"


