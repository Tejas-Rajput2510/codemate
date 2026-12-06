# CodeMate

An interactive AI coding assistant CLI powered by Google Gemini (with optional OpenAI-compatible / Ollama support).
Note: To run it, make sure you have python installed on your hardware

## Features
- **Interactive Terminal UI**: Markdown rendering, syntax-highlighted code blocks, command history, and slash-command autocompletion.
- **Workspace File Tools**: List files, read files with line numbers, search text across the codebase, and create or edit files.
- **Safe Diff Previews**: Shows a unified diff and asks for confirmation before modifying files (or pass `--auto-approve` / `/auto`).
- **Multi-Provider Support**: Uses Google Gemini (`google-genai`) by default, and supports OpenAI or local Ollama via `CODEMATE_PROVIDER=openai_compatible`.

## Setup

### Setup via the installer script

Copy this code:
```Cmd
@echo off
setlocal EnableDelayedExpansion

echo ==================================================
echo   Welcome to CodeMate Setup
echo ==================================================
echo Make sure Python is already installed on your PC.
echo If not, download it from https://python.org
echo.
pause
cls

:: 1. Verify Python is installed before continuing
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not added to PATH!
    echo Please install Python from python.org and check "Add Python to PATH".
    pause
    exit /b 1
)

:: 2. Install Git if not already available
git --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing Git...
    winget install --id Git.Git -e --source winget
    set "PATH=%PATH%;C:\Program Files\Git\cmd"
)

:: 3. Clone repository directly into LocalAppData\Programs\codemate
set "INSTALL_DIR=%LOCALAPPDATA%\Programs\codemate"
if not exist "%LOCALAPPDATA%\Programs" mkdir "%LOCALAPPDATA%\Programs"

if exist "%INSTALL_DIR%" (
    echo Updating existing CodeMate folder...
    cd /d "%INSTALL_DIR%"
    git pull
) else (
    echo Downloading CodeMate...
    git clone https://github.com/Tejas-Rajput2510/Codemate "%INSTALL_DIR%"
    cd /d "%INSTALL_DIR%"
)

:: 4. Set up Virtual Environment and install CodeMate
echo Setting up Python environment and installing dependencies...
python -m venv .venv
".venv\Scripts\python.exe" -m pip install -e .

:: 5. Configure .env and Prompt for Gemini API Key
cls
echo ==================================================
echo   API Key Configuration
echo ==================================================
echo Get a free Gemini API key from Google AI Studio.
echo (Press Enter without typing anything to skip and configure later)
echo.
set "USER_KEY="
set /p "USER_KEY=Paste your GEMINI_API_KEY here: "

if not "%USER_KEY%"=="" (
    (
        echo GEMINI_API_KEY=%USER_KEY%
        echo CODEMATE_MODEL=gemini-3.5-flash-lite
    ) > .env
    echo.
    echo [OK] API key saved to .env!
) else (
    if not exist ".env" copy .env.example .env >nul
    echo.
    echo [SKIPPED] You can add your key later in:
    echo %INSTALL_DIR%\.env
)

:: 6. Add right-click context menu entries (HKCU requires no admin rights)
echo.
echo Adding "Run Codemate here" to Windows right-click menu...

reg add "HKCU\Software\Classes\Directory\shell\Codemate" /ve /d "Run Codemate here" /f >nul
reg add "HKCU\Software\Classes\Directory\shell\Codemate" /v "Icon" /t REG_SZ /d "cmd.exe" /f >nul
reg add "HKCU\Software\Classes\Directory\shell\Codemate\command" /ve /d "cmd.exe /k \"\"%INSTALL_DIR%\.venv\Scripts\codemate.exe\" --dir \"%%1\"\"" /f >nul

reg add "HKCU\Software\Classes\Directory\Background\shell\Codemate" /ve /d "Run Codemate here" /f >nul
reg add "HKCU\Software\Classes\Directory\Background\shell\Codemate" /v "Icon" /t REG_SZ /d "cmd.exe" /f >nul
reg add "HKCU\Software\Classes\Directory\Background\shell\Codemate\command" /ve /d "cmd.exe /k \"\"%INSTALL_DIR%\.venv\Scripts\codemate.exe\" --dir \"%%V\"\"" /f >nul

:: 7. Generate uninstall.bat inside the installation folder
echo Creating uninstaller...
(
    echo @echo off
    echo setlocal
    echo set "INSTALL_DIR=%%LOCALAPPDATA%%\Programs\codemate"
    echo echo ==================================================
    echo echo   CodeMate Uninstaller
    echo echo ==================================================
    echo set /p "CONFIRM=Are you sure you want to uninstall CodeMate? (Y/N): "
    echo if /i not "%%CONFIRM%%"=="Y" exit /b 0
    echo echo Removing right-click context menu entries...
    echo reg delete "HKCU\Software\Classes\Directory\shell\Codemate" /f ^>nul 2^>^&1
    echo reg delete "HKCU\Software\Classes\Directory\Background\shell\Codemate" /f ^>nul 2^>^&1
    echo echo Removing Windows Installed Apps entry...
    echo reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\CodeMate" /f ^>nul 2^>^&1
    echo echo Removing CodeMate files...
    echo cd /d "%%LOCALAPPDATA%%\Programs"
    echo start "" /b cmd /c "timeout /t 1 /nobreak >nul & rmdir /s /q "%%INSTALL_DIR%%""
    echo echo Uninstallation Complete!
    echo pause
) > "%INSTALL_DIR%\uninstall.bat"

:: 8. Register CodeMate in Windows "Installed Apps" (Add or Remove Programs)
echo Registering in Windows Installed Apps...
set "UNINSTALL_REG=HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\CodeMate"
reg add "%UNINSTALL_REG%" /v "DisplayName" /t REG_SZ /d "CodeMate CLI" /f >nul
reg add "%UNINSTALL_REG%" /v "UninstallString" /t REG_SZ /d "cmd.exe /c \"\"%INSTALL_DIR%\uninstall.bat\"\"" /f >nul
reg add "%UNINSTALL_REG%" /v "InstallLocation" /t REG_SZ /d "%INSTALL_DIR%" /f >nul
reg add "%UNINSTALL_REG%" /v "Publisher" /t REG_SZ /d "Tejas-Rajput2510" /f >nul
reg add "%UNINSTALL_REG%" /v "DisplayIcon" /t REG_SZ /d "cmd.exe" /f >nul
reg add "%UNINSTALL_REG%" /v "NoModify" /t REG_DWORD /d 1 /f >nul
reg add "%UNINSTALL_REG%" /v "NoRepair" /t REG_DWORD /d 1 /f >nul

echo.
echo ==================================================
echo   Installation Complete!
echo ==================================================
echo - Right-click any folder and select "Run Codemate here" to start.
echo - Uninstall anytime via Windows Settings ^> Installed Apps.
echo.
pause
```
and then open notepad --> paste this code --> save it as Installer.bat file on desktop --> run it and follow the steps to install CodeMate easily.

### Setup with Github

1. **Clone the repository** (or download the ZIP from GitHub and extract it):
   ```powershell
   git clone https://github.com/Tejas-Rajput2510/codemate.git
   cd codemate
   ```
2. **Create a virtual environment and install CodeMate:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -e .
   ```
3. **Configure your API key:**
   Get a free Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey), then copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
   Open `.env` and set your key and model:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   CODEMATE_MODEL=gemini-3.5-flash-lite
   ```
4. **Run CodeMate:**
   ```powershell
   .\.venv\Scripts\codemate.exe
   ```
   Or target a specific project folder:
   ```powershell
   .\.venv\Scripts\codemate.exe --dir "C:\path\to\your\project"
   ```

   For easier access, you can also add CodeMate to the PATH temporarily. Open Powershell as administrator and run:
   ```powershell
   & "$env:USERPROFILE\Downloads\codemate-main\codemate-main\.venv\Scripts\Activate.ps1"
   ```
   After that, you can just type:
   ```powershell
   codemate --dir "C:\path\to\your\project"
   ```
   and then you can work with it easily.
## Slash Commands
- `/help` — Show available commands
- `/files` — List files in the workspace
- `/models` — List available models for your API key
- `/model <name>` — Switch model (e.g. `/model gemini-3.5-flash-lite`)
- `/auto` — Toggle auto-approval for file edits
- `/clear` — Reset conversation history
- `/exit` — Exit CodeMate

