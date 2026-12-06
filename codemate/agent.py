"""Agent loop and LLM provider adapters (Google Gemini + OpenAI-compatible)."""

from __future__ import annotations

import json
from typing import Any, Callable

from .config import Config
from .tools import TOOL_DEFINITIONS, ToolExecutor

SYSTEM_PROMPT = """You are CodeMate, an expert AI coding assistant running in the user's terminal.
You have tools to inspect, search, create, and edit files inside the user's workspace.

Guidelines:
- Before editing an existing file, read it first so your `old_text` matches exact content.
- Keep edits minimal, clean, and well-structured.
- Explain your reasoning and code clearly using Markdown with language-tagged code blocks.
- Never claim to have read or modified a file unless you actually called the tool and observed the result.
- If a user declines a file write or edit, acknowledge it and ask how they'd like to proceed.
"""

MAX_TOOL_TURNS = 15


class AgentError(Exception):
    """Raised when the LLM provider is misconfigured or fails."""


class CodingAgent:
    """Multi-turn coding assistant with tool-calling support."""

    def __init__(
        self,
        config: Config,
        executor: ToolExecutor,
        on_tool_call: Callable[[str, dict[str, Any]], None] | None = None,
        on_tool_result: Callable[[str, str], None] | None = None,
    ) -> None:
        self.config = config
        self.executor = executor
        self.on_tool_call = on_tool_call
        self.on_tool_result = on_tool_result
        self._history: list[Any] = []
        self._client: Any = None

    def reset(self) -> None:
        """Clear conversation history."""
        self._history.clear()

    def list_models(self) -> list[str]:
        """List available model names for the active provider."""
        if self.config.provider == "gemini":
            client = self._get_gemini_client()
            names: list[str] = []
            for m in client.models.list():
                actions = getattr(m, "supported_actions", None) or []
                if actions and "generateContent" not in actions:
                    continue
                name = getattr(m, "name", "")
                if name.startswith("models/"):
                    name = name[len("models/") :]
                if name:
                    names.append(name)
            return names
        if self.config.provider in {"openai", "openai_compatible", "ollama"}:
            client = self._get_openai_client()
            return [m.id for m in client.models.list().data]
        raise AgentError(f"Unsupported provider '{self.config.provider}'.")

    def _run_tool(self, name: str, args: dict[str, Any]) -> str:
        if self.on_tool_call:
            self.on_tool_call(name, args)
        result = self.executor.execute(name, args)
        if self.on_tool_result:
            self.on_tool_result(name, result)
        return result

    def ask(self, user_message: str) -> str:
        """Send a user message, execute any requested tool calls, and return final text."""
        if self.config.provider == "gemini":
            return self._ask_gemini(user_message)
        if self.config.provider in {"openai", "openai_compatible", "ollama"}:
            return self._ask_openai_compatible(user_message)
        raise AgentError(
            f"Unsupported provider '{self.config.provider}'. "
            "Use 'gemini' or 'openai_compatible'."
        )

    def _get_gemini_client(self) -> Any:
        if self._client is not None:
            return self._client
        if not self.config.gemini_api_key:
            raise AgentError(
                "GEMINI_API_KEY is not set. Add it to your .env file or environment."
            )
        from google import genai

        self._client = genai.Client(api_key=self.config.gemini_api_key)
        return self._client

    def _ask_gemini(self, user_message: str) -> str:
        from google.genai import types

        client = self._get_gemini_client()

        declarations = [
            types.FunctionDeclaration(
                name=tool["name"],
                description=tool["description"],
                parameters_json_schema=tool["parameters"],
            )
            for tool in TOOL_DEFINITIONS
        ]
        gen_config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=[types.Tool(function_declarations=declarations)],
            temperature=0.2,
        )

        self._history.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_message)],
            )
        )

        for _ in range(MAX_TOOL_TURNS):
            response = client.models.generate_content(
                model=self.config.model,
                contents=self._history,
                config=gen_config,
            )

            candidate = response.candidates[0] if response.candidates else None
            if candidate and candidate.content:
                self._history.append(candidate.content)

            function_calls = response.function_calls
            if not function_calls:
                return response.text or ""

            response_parts: list[types.Part] = []
            for call in function_calls:
                args = dict(call.args) if call.args else {}
                output = self._run_tool(call.name, args)
                response_parts.append(
                    types.Part.from_function_response(
                        name=call.name,
                        response={"result": output},
                    )
                )

            self._history.append(types.Content(role="user", parts=response_parts))

        return "Stopped after reaching the maximum tool-call turns for one prompt."

    def _get_openai_client(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise AgentError(
                "The 'openai' package is not installed. Run: pip install openai"
            ) from exc

        api_key = self.config.openai_api_key or (
            "ollama" if self.config.openai_base_url else None
        )
        if not api_key:
            raise AgentError(
                "OPENAI_API_KEY is not set (or set OPENAI_BASE_URL for local Ollama)."
            )

        self._client = OpenAI(
            api_key=api_key,
            base_url=self.config.openai_base_url,
        )
        return self._client

    def _ask_openai_compatible(self, user_message: str) -> str:
        client = self._get_openai_client()
        if not self._history:
            self._history.append({"role": "system", "content": SYSTEM_PROMPT})
        self._history.append({"role": "user", "content": user_message})

        tools = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in TOOL_DEFINITIONS
        ]

        for _ in range(MAX_TOOL_TURNS):
            resp = client.chat.completions.create(
                model=self.config.model,
                messages=self._history,
                tools=tools,
                temperature=0.2,
            )
            msg = resp.choices[0].message
            assistant_entry: dict[str, Any] = {
                "role": "assistant",
                "content": msg.content or "",
            }
            if msg.tool_calls:
                assistant_entry["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in msg.tool_calls
                ]
            self._history.append(assistant_entry)

            if not msg.tool_calls:
                return msg.content or ""

            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                output = self._run_tool(tc.function.name, args)
                self._history.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": output,
                    }
                )

        return "Stopped after reaching the maximum tool-call turns for one prompt."
