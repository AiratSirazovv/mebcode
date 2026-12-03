@echo off
setlocal

REM ============================================================
REM  install.bat для dockur/windows
REM  Выполняется один раз вручную от администратора.
REM  Настраивает:
REM   1. Отключение сна, гибернации, парковки дисков
REM   2. Отключение уведомлений
REM   3. Блокировку Windows Update
REM   4. Автосинхронизацию папки bazis с /shared при каждом логине
REM   5. Автозапуск "База Мебельщик"
REM ============================================================

net session >nul 2>&1
if %errorLevel% neq 0 (
    echo [ERROR] install.bat must be run as Administrator.
    exit /b 1
)

REM --- Пути (при необходимости отредактируйте) ---
set BAZIS_SRC=C:\Users\app\Desktop\Shared\bazis
set BAZIS_DST=C:\Scripts\bazis
set WORKER_SCRIPT=redis_worker.py
set RUNNER=C:\Scripts\run_redis_worker.bat
set PYTHON_EXE=C:\Users\app\AppData\Local\Python\pythoncore-3.15-64\python.exe
set BAZIS_EXE=C:\Program Files (x86)\BazisSoft\Bazis\Bazis.exe

echo [1/5] Disabling sleep, hibernation and disk spin-down...
powercfg /h off
powercfg /change standby-timeout-ac 0
powercfg /change monitor-timeout-ac 0
powercfg /change disk-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
reg add "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Power" /v HiberbootEnabled /t REG_DWORD /d 0 /f

echo [2/5] Disabling notifications and Action Center...
reg add "HKCU\Software\Policies\Microsoft\Windows\Explorer" /v DisableNotificationCenter /t REG_DWORD /d 1 /f
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager" /v SubscribedContent-310093Enabled /t REG_DWORD /d 0 /f
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager" /v SubscribedContent-338389Enabled /t REG_DWORD /d 0 /f
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager" /v SubscribedContent-353694Enabled /t REG_DWORD /d 0 /f
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager" /v SubscribedContent-353696Enabled /t REG_DWORD /d 0 /f
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager" /v SoftLandingEnabled /t REG_DWORD /d 0 /f
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager" /v SystemPaneSuggestionsEnabled /t REG_DWORD /d 0 /f
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows Defender Security Center\Notifications" /v DisableNotifications /t REG_DWORD /d 1 /f

echo [3/5] Blocking Windows Update...
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU" /v NoAutoUpdate /t REG_DWORD /d 1 /f
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU" /v AUOptions /t REG_DWORD /d 2 /f
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate" /v DeferFeatureUpdates /t REG_DWORD /d 1 /f
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate" /v DeferFeatureUpdatesPeriodInDays /t REG_DWORD /d 365 /f

sc stop wuauserv >nul 2>&1
sc config wuauserv start= disabled >nul 2>&1
sc stop bits >nul 2>&1
sc config bits start= disabled >nul 2>&1
sc stop dosvc >nul 2>&1
sc config dosvc start= disabled >nul 2>&1

powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-ScheduledTask -TaskPath '\Microsoft\Windows\UpdateOrchestrator\*' -ErrorAction SilentlyContinue | Disable-ScheduledTask -ErrorAction SilentlyContinue; Get-ScheduledTask -TaskPath '\Microsoft\Windows\WindowsUpdate\*' -ErrorAction SilentlyContinue | Disable-ScheduledTask -ErrorAction SilentlyContinue; Get-ScheduledTask -TaskPath '\Microsoft\Windows\InstallService\*' -ErrorAction SilentlyContinue | Disable-ScheduledTask -ErrorAction SilentlyContinue"

echo [4/5] Setting up redis_worker.py with auto-sync on each login...

REM --- Ищем python.exe, если стандартный путь неверный ---
if not exist "%PYTHON_EXE%" (
    echo [WARN] %PYTHON_EXE% not found. Trying PATH lookup...
    for /f "delims=" %%i in ('where python.exe 2^>nul') do (
        set PYTHON_EXE=%%i
        goto :python_found
    )
    echo [ERROR] python.exe not found. Autostart of redis_worker will be skipped.
    goto after_worker
)
:python_found

REM --- Создаём папку и обёртку run_redis_worker.bat ---
mkdir C:\Scripts 2>nul

REM --- Генерируем обёртку с логированием, подставляя актуальные пути ---
> "%RUNNER%" echo @echo off
>> "%RUNNER%" echo set LOG=C:\Scripts\redis_worker.log
>> "%RUNNER%" echo echo [%%date%% %%time%%] === Starting redis_worker.py === ^>^> "%%LOG%%"
>> "%RUNNER%" echo if exist "%BAZIS_SRC%" robocopy "%BAZIS_SRC%" "%BAZIS_DST%" /MIR /R:1 /W:1 /NFL /NDL /NJH /NJS ^>nul
>> "%RUNNER%" echo cd /d "%BAZIS_DST%"
>> "%RUNNER%" echo "%PYTHON_EXE%" -u "%WORKER_SCRIPT%" ^>^> "%%LOG%%" 2^>^&1
>> "%RUNNER%" echo echo [%%date%% %%time%%] === Exited with code %%errorlevel%% === ^>^> "%%LOG%%"

REM --- Первичное копирование всей папки bazis (если шара уже доступна) ---
if exist "%BAZIS_SRC%" (
    echo [INFO] Mirroring bazis folder from shared drive...
    robocopy "%BAZIS_SRC%" "%BAZIS_DST%" /MIR /R:2 /W:1 /NFL /NDL /NJH /NJS >nul
    echo [INFO] Initial copy of bazis folder done.
) else (
    echo [WARN] %BAZIS_SRC% not accessible right now. Will be synced on next login.
)

REM --- Регистрируем задачу, запускающую обёртку при каждом логине ---
schtasks /Create /TN "RedisWorkerAutostart" /TR "\"%RUNNER%\"" /SC ONLOGON /RL HIGHEST /F >nul
echo [INFO] Scheduled task "RedisWorkerAutostart" created.

REM --- Настраиваем автоматический перезапуск при падении ---
echo [INFO] Configuring auto-restart on failure for RedisWorkerAutostart...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t = Get-ScheduledTask -TaskName 'RedisWorkerAutostart'; $s = $t.Settings; $s.RestartCount = 999; $s.RestartInterval = 'PT1M'; $s.ExecutionTimeLimit = 'PT0S'; $s.DisallowStartIfOnBatteries = $false; $s.StopIfGoingOnBatteries = $false; $s.MultipleInstances = 'IgnoreNew'; Set-ScheduledTask -TaskName 'RedisWorkerAutostart' -Settings $s | Out-Null"
if %errorLevel% neq 0 (
    echo [WARN] Failed to configure auto-restart. Check PowerShell execution policy.
) else (
    echo [INFO] Auto-restart configured: 999 retries, 1 min interval, no time limit.
)

:after_worker

echo [5/5] Setting up "Bazis Mebelshchik" autostart...
if not exist "%BAZIS_EXE%" (
    echo [WARN] Bazis executables not found in expected locations. Update BAZIS_EXE manually.
    goto after_bazis
)
schtasks /Create /TN "BazisMebelshchik_Autostart" /TR "\"%BAZIS_EXE%\"" /SC ONLOGON /RL HIGHEST /F >nul
echo [INFO] Scheduled task "BazisMebelshchik_Autostart" created.
:after_bazis

echo.
echo ============================================================
echo  install.bat completed successfully.
echo  NOTE: Reboot the VM for all policy changes to take effect.
echo ============================================================
endlocal
exit /b 0