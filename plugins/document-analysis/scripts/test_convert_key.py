#!/usr/bin/env python3
"""XE-090: --use-llm takes the AI Gateway key and never an OpenRouter one. Run: python3 test_convert_key.py"""
import os
import sys
import tempfile
import types
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import convert  # noqa: E402

seen = {}
fake = {"openai": types.SimpleNamespace(OpenAI=lambda **kw: seen.update(kw)),
        "markitdown": types.SimpleNamespace(MarkItDown=lambda **kw: kw)}
with tempfile.TemporaryDirectory() as d, mock.patch.dict(sys.modules, fake):
    env_file = Path(d) / "aigateway.env"
    env_file.write_text("# team key\nAI_GATEWAY_API_KEY='vck_file'")   # the vault's file has no final newline
    with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "sk-or-v1-old"}, clear=True):
        assert convert.make_markitdown(True, "openai/gpt-4o", None)[1] is False, "an OpenRouter key must not turn the LLM on"
        assert convert.make_markitdown(True, "openai/gpt-4o", str(env_file))[1] is True
    assert seen == {"base_url": "https://ai-gateway.vercel.sh/v1", "api_key": "vck_file"}, seen.get("base_url")
print("ok")
