@echo off
cd /d "%~dp0"
title Compilando ang Widgets...

set "PYCMD="
python --version >nul 2>&1
if not errorlevel 1 (
    set "PYCMD=python"
) else (
    py --version >nul 2>&1
    if not errorlevel 1 (
        set "PYCMD=py"
    )
)

if "%PYCMD%"=="" (
    echo ERROR: No responde ni el comando python ni py.
    pause
    exit /b 1
)

echo [1/4] Usando comando: %PYCMD%
%PYCMD% --version

echo [2/4] Comprobando PyQt6 y PyInstaller...
%PYCMD% -m pip install --upgrade PyQt6 pyinstaller
if errorlevel 1 (
    echo ERROR: Fallo al instalar o actualizar PyQt6 o PyInstaller.
    pause
    exit /b 1
)

if not exist "ang_widgets.py" (
    echo ERROR: No se encuentra ang_widgets.py en esta carpeta.
    pause
    exit /b 1
)

set "ICON_ARGS="
if exist "logo.ico" set "ICON_ARGS=--icon=logo.ico --add-data logo.ico;."
if exist "logo.png" set "ICON_ARGS=%ICON_ARGS% --add-data logo.png;."

echo [3/4] Compilando angWidgets.exe...
%PYCMD% -m PyInstaller --noconsole --onefile --clean --name "angWidgets" %ICON_ARGS% "ang_widgets.py"
if errorlevel 1 (
    echo ERROR: Fallo al compilar con PyInstaller.
    pause
    exit /b 1
)

if not exist "dist\angWidgets.exe" (
    echo ERROR: No aparece dist\angWidgets.exe.
    echo Comprueba si Windows Defender u otro antivirus bloqueo el archivo.
    pause
    exit /b 1
)

echo [4/4] Creando acceso directo en el Escritorio...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\ang Widgets.lnk'); $s.TargetPath = '%~dp0dist\angWidgets.exe'; $s.IconLocation = '%~dp0dist\angWidgets.exe,0'; $s.Save()"

echo Listo! Abriendo angWidgets.exe...
start "" "%~dp0dist\angWidgets.exe"
pause