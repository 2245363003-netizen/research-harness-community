@echo off
setlocal
set "rhPythonFlag="
if not "%RESEARCH_HARNESS_PYTHON%"=="" (
    "%RESEARCH_HARNESS_PYTHON%" -B -c "import sys; sys.exit(sys.version_info < (3, 11))"
    if errorlevel 1 exit /b 2
    set "rhPython=%RESEARCH_HARNESS_PYTHON%"
    goto run
)
where py.exe >nul 2>&1
if not errorlevel 1 (
    py -3 -B -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>nul
    if not errorlevel 1 (
        set "rhPython=py.exe"
        set "rhPythonFlag=-3"
        goto run
    )
)
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python*") do (
    if exist "%%~fD\python.exe" (
        "%%~fD\python.exe" -B -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>nul
        if not errorlevel 1 (
            set "rhPython=%%~fD\python.exe"
            goto run
        )
    )
)
where python.exe >nul 2>&1
if not errorlevel 1 (
    python -B -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>nul
    if not errorlevel 1 (
        set "rhPython=python"
        goto run
    )
)
echo Python 3.11+ required. Set RESEARCH_HARNESS_PYTHON to an existing python.exe. 1>&2
exit /b 2

:run
if not exist "%~dp0harness.py" goto packaged
if "%~1"=="" goto check
"%rhPython%" %rhPythonFlag% -X utf8 -B "%~dp0harness.py" %*
exit /b %errorlevel%

:check
"%rhPython%" %rhPythonFlag% -X utf8 -B "%~dp0harness.py" check
exit /b %errorlevel%

:packaged
if not exist "%~dp0research.pyz" (
    echo Keep research.cmd beside harness.py or research.pyz. 1>&2
    exit /b 2
)
if "%~1"=="" (
    "%rhPython%" %rhPythonFlag% -X utf8 -B "%~dp0research.pyz" --help
    exit /b
)
"%rhPython%" %rhPythonFlag% -X utf8 -B "%~dp0research.pyz" %*
exit /b %errorlevel%
