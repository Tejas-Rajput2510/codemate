# CodeMate

An interactive AI coding assistant CLI powered by Google Gemini (with optional OpenAI-compatible / Ollama support).
Note: To run it, make sure you have python installed on your hardware

## Features
- **Interactive Terminal UI**: Markdown rendering, syntax-highlighted code blocks, command history, and slash-command autocompletion.
- **Workspace File Tools**: List files, read files with line numbers, search text across the codebase, and create or edit files.
- **Safe Diff Previews**: Shows a unified diff and asks for confirmation before modifying files (or pass `--auto-approve` / `/auto`).
- **Multi-Provider Support**: Uses Google Gemini (`google-genai`) by default, and supports OpenAI or local Ollama via `CODEMATE_PROVIDER=openai_compatible`.

## Setup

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

If you want to create files, make sure that you type '/auto' first so that it can auto-approve file creations.
