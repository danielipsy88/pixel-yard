# התקנה במחשב Windows: יוצר משימה מתוזמנת שרצה בכל כניסה למחשב, וכל שעה אחר כך.
# הרצה: לחיצה ימנית על הקובץ → "Run with PowerShell", או מתוך PowerShell:
#   powershell -ExecutionPolicy Bypass -File install\windows.ps1
$ErrorActionPreference = 'Stop'
$dir = Split-Path -Parent $PSScriptRoot
$node = (Get-Command node -ErrorAction SilentlyContinue).Source
if (-not $node) { Write-Host 'לא נמצא Node.js. התקן מ-https://nodejs.org (גרסת LTS) ונסה שוב.'; exit 1 }
if (-not (Test-Path "$dir\.env")) { Write-Host 'חסר קובץ .env. העתק את .env.example ל-.env ומלא את הפרטים.'; exit 1 }

Push-Location $dir
npm ci
npx playwright install chromium
Pop-Location
New-Item -ItemType Directory -Force "$dir\debug" | Out-Null

$action = New-ScheduledTaskAction -Execute 'cmd.exe' `
  -Argument "/c `"`"$node`" --env-file-if-exists=.env src\local.js >> debug\log.txt 2>&1`"" `
  -WorkingDirectory $dir
$atLogon = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$hourly = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
  -ExecutionTimeLimit (New-TimeSpan -Minutes 20)
Register-ScheduledTask -TaskName 'HoursBot' -Action $action -Trigger @($atLogon, $hourly) -Settings $settings -Force | Out-Null
Write-Host 'מותקן! המשימה HoursBot תרוץ בכל כניסה למחשב וכל שעה. יומן: debug\log.txt'
Write-Host 'להסרה: Unregister-ScheduledTask -TaskName HoursBot'
