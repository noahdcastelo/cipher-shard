@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "NoDefaultCurrentDirectoryInExePath=1"
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "CS_MODE=--run"
set "CS_PY="
set "CS_OPT="
set "CS_FLAGS=-I -B -X utf8 installer\setup_env.py"
if "%~1"=="-n" goto length
if "%~1"=="--length" goto length
if not "%~2"=="" goto invalid
if "%~1"=="" goto begin
if "%~1"=="--help" goto help
if "%~1"=="-h" goto help
for %%A in (--check --check-cli --install-only --install-cli --new-salt --confirm --verbose -v) do if "%~1"=="%%A" set "CS_MODE=%%A"
if "%CS_MODE%"=="--run" goto invalid
goto begin

:length
if not "%~3"=="" goto invalid
for /L %%N in (1,1,88) do if "%~2"=="%%N" set "CS_MODE=-n %%N"
if "%CS_MODE%"=="--run" goto invalid

:begin
pushd "%~dp0.." || exit /b 1
for %%F in (generator.py requirements.txt installer\setup_env.py) do if not exist "%%F" goto missing
if "%CS_MODE%"=="--check-cli" (
    if not exist "%LOCALAPPDATA%\Programs\CipherShard\.ciphershard-install" goto nocli
    if not exist "%LOCALAPPDATA%\Programs\CipherShard\.venv\Scripts\python.exe" goto nocli
    set "CS_PY=%LOCALAPPDATA%\Programs\CipherShard\.venv\Scripts\python.exe"
    goto launch
)
for %%D in (.venv .venv-ciphershard) do (
    if not defined CS_PY if exist "%%D\Scripts\python.exe" (
        "%%D\Scripts\python.exe" %CS_FLAGS% --probe-env >nul 2>&1
        if not errorlevel 1 if errorlevel 0 set "CS_PY=%%D\Scripts\python.exe"
    )
)
if defined CS_PY goto launch
if "%CS_MODE%"=="--check" goto notready

call :detect
if defined CS_PY goto launch
echo Could not find 64-bit CPython 3.11 or later with venv support.
echo Setting up CPython 3.13 for the current user...
where.exe /q pymanager.exe
if not errorlevel 1 goto manager
where.exe /q winget.exe
if errorlevel 1 goto getmanager
set "CS_ARCH=x64"
if /i "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "CS_ARCH=arm64"
if /i "%PROCESSOR_ARCHITEW6432%"=="ARM64" set "CS_ARCH=arm64"
winget.exe install --id Python.Python.3.13 --exact --source winget --scope user --architecture %CS_ARCH% --silent
if not "%ERRORLEVEL%"=="0" goto installerror
call :detect
if defined CS_PY goto launch
goto restart

:getmanager
echo WinGet is unavailable. Installing Python Install Manager from the Python Software Foundation...
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; Add-AppxPackage -AppInstallerFile 'https://www.python.org/ftp/python/pymanager/pymanager.appinstaller'"
if not "%ERRORLEVEL%"=="0" goto installerror
set "PATH=%PATH%;%LOCALAPPDATA%\Microsoft\WindowsApps"

:manager
pymanager.exe install 3.13
if not "%ERRORLEVEL%"=="0" goto installerror
pymanager.exe exec -V:3.13 %CS_FLAGS% --probe >nul 2>&1
if not "%ERRORLEVEL%"=="0" goto restart
set "CS_PY=pymanager.exe"
set "CS_OPT=exec -V:3.13"
goto launch

:detect
rem Do not launch the Microsoft Store placeholder for python.exe.
where.exe /q py.exe
if not errorlevel 1 (
    for %%V in (3 3.13 3.14 3.12 3.11 3.15) do if not defined CS_PY (
        py.exe -%%V %CS_FLAGS% --probe >nul 2>&1
        if not errorlevel 1 if errorlevel 0 (
            set "CS_PY=py.exe"
            set "CS_OPT=-%%V"
        )
    )
)
if defined CS_PY exit /b 0
for /f "delims=" %%P in ('where.exe $PATH:python.exe 2^>nul ^| findstr.exe /i /v /l /c:"\Microsoft\WindowsApps\python.exe"') do (
    if not defined CS_PY (
        "%%P" %CS_FLAGS% --probe >nul 2>&1
        if not errorlevel 1 if errorlevel 0 set "CS_PY=%%P"
    )
)
if defined CS_PY exit /b 0
for %%V in (313 314 312 311 315) do (
    for %%P in ("%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" "%ProgramFiles%\Python%%V\python.exe") do (
        if not defined CS_PY if exist "%%~P" (
            "%%~P" %CS_FLAGS% --probe >nul 2>&1
            if not errorlevel 1 if errorlevel 0 set "CS_PY=%%~P"
        )
    )
)
exit /b 0

:launch
"%CS_PY%" %CS_OPT% %CS_FLAGS% %CS_MODE%
set "CS_CODE=%ERRORLEVEL%"
goto done

:missing
echo Check the project files. Keep the installer directory alongside generator.py and requirements.txt.
goto failed
:nocli
echo The ciphershard command is unavailable. Use --install-cli.
goto failed
:notready
echo No local environment found. Use --install-only to create one or --check-cli to check the installed command.
goto failed
:restart
echo Python is now installed. Reopen the terminal and run win.bat again.
goto failed
:installerror
echo Could not install Python. Check your internet connection and Windows permissions.
echo If needed, install 64-bit Python from https://www.python.org/downloads/windows/
:failed
set "CS_CODE=1"
:done
popd
exit /b %CS_CODE%

:invalid
echo Invalid option. Never pass passwords on the command line.
exit /b 2
:help
echo CipherShard - Windows
echo   win.bat --install-cli    Install or update the ciphershard command.
echo   win.bat --check-cli      Check the installed command against this copy.
echo   win.bat --install-only   Set up the project directory only.
echo   win.bat --check          Check the project directory only.
echo   win.bat [--confirm ^| --new-salt ^| --verbose ^| -n N ^| --length N]
echo Use one option at a time. Never pass passwords as command-line arguments.
exit /b 0
