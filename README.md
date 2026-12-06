# CodeMate

An interactive AI coding assistant CLI powered by Google Gemini (with optional OpenAI-compatible / Ollama support).

## Features
- **Interactive Terminal UI**: Markdown rendering, syntax-highlighted code blocks, command history, and slash-command autocompletion.
- **Workspace File Tools**: List files, read files with line numbers, search text across the codebase, and create or edit files.
- **Safe Diff Previews**: Shows a unified diff and asks for confirmation before modifying files (or pass `--auto-approve` / `/auto`).
- **Multi-Provider Support**: Uses Google Gemini (`google-genai`) by default, and supports OpenAI or local Ollama via `CODEMATE_PROVIDER=openai_compatible`.

## Setup

1. Activate the virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. Copy `.env.example` to `.env` and add your API key:
   ```powershell
   Copy-Item .env.example .env
   ```
   Set `GEMINI_API_KEY` in `.env` (get one from Google AI Studio).
3. Run CodeMate:
   ```powershell
   codemate
   ```
   Or target a specific project folder:
   ```powershell
   codemate --dir "C:\path\to\your\project"
   ```

## Slash Commands
- `/help` — Show available commands
- `/files` — List files in the workspace
- `/model <name>` — Switch model (e.g. `/model gemini-2.5-pro`)
- `/auto` — Toggle auto-approval for file edits
- `/clear` — Reset conversation history
- `/exit` — Exit CodeMate
