"""Configuration management for CodeMate."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class Config:
    """Runtime configuration for the coding assistant."""

    provider: str
    model: str
    gemini_api_key: str | None
    openai_api_key: str | None
    openai_base_url: str | None
    workspace_root: Path
    auto_approve: bool = False

    @classmethod
    def from_env(
        cls,
        workspace_root: Path | None = None,
        provider: str | None = None,
        model: str | None = None,
        auto_approve: bool = False,
    ) -> Config:
        """Load configuration from environment variables and .env file."""
        root = (workspace_root or Path.cwd()).resolve()
        load_dotenv(root / ".env")
        load_dotenv()

        resolved_provider = (
            provider or os.getenv("CODEMATE_PROVIDER") or "gemini"
        ).strip().lower()

        default_model = (
            "gemini-2.5-flash" if resolved_provider == "gemini" else "gpt-4o-mini"
        )
        resolved_model = (model or os.getenv("CODEMATE_MODEL") or default_model).strip()

        return cls(
            provider=resolved_provider,
            model=resolved_model,
            gemini_api_key=os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"),
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            openai_base_url=os.getenv("OPENAI_BASE_URL"),
            workspace_root=root,
            auto_approve=auto_approve,
        )
