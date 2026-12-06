"""Tests for Config and CodingAgent tool-calling loop."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from codemate.agent import CodingAgent
from codemate.config import Config
from codemate.tools import ToolExecutor


def test_config_defaults(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("CODEMATE_PROVIDER", raising=False)
    monkeypatch.delenv("CODEMATE_MODEL", raising=False)
    cfg = Config.from_env(workspace_root=tmp_path)
    assert cfg.provider == "gemini"
    assert cfg.model == "gemini-2.5-flash"
    assert cfg.workspace_root == tmp_path.resolve()


def test_agent_gemini_tool_loop(tmp_path: Path) -> None:
    cfg = Config(
        provider="gemini",
        model="gemini-2.5-flash",
        gemini_api_key="fake-key",
        openai_api_key=None,
        openai_base_url=None,
        workspace_root=tmp_path,
        auto_approve=True,
    )
    executor = ToolExecutor(tmp_path)
    agent = CodingAgent(cfg, executor)

    call_1_resp = SimpleNamespace(
        candidates=[SimpleNamespace(content="model-call-1")],
        function_calls=[
            SimpleNamespace(
                name="write_file",
                args={"path": "hello.py", "content": "print('hi')\n"},
            )
        ],
        text=None,
    )
    call_2_resp = SimpleNamespace(
        candidates=[SimpleNamespace(content="model-call-2")],
        function_calls=None,
        text="Created `hello.py` for you.",
    )

    responses = iter([call_1_resp, call_2_resp])

    class FakeModels:
        def generate_content(self, **_kwargs):
            return next(responses)

    agent._client = SimpleNamespace(models=FakeModels())

    reply = agent.ask("Create hello.py")
    assert "hello.py" in reply
    assert (tmp_path / "hello.py").read_text(encoding="utf-8") == "print('hi')\n"
