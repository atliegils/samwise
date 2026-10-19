"""Tests for agent.config."""

from pathlib import Path

from agent.config import ROOT_DIR, Settings


def test_default_settings() -> None:
    s = Settings(_env_file=None)
    assert s.gemini_model == "gemini-3.5-flash-lite"
    assert s.vault_dir == ROOT_DIR / "vault"
    assert s.soul_file.exists()


def test_env_override(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-pro")
    monkeypatch.setenv("USER_PHONE_NUMBER", "+40700111222")
    monkeypatch.setenv("VAULT_DIR", "/tmp/custom_vault")

    s = Settings(_env_file=None)
    assert s.gemini_model == "gemini-2.5-pro"
    assert s.user_phone_number == "+40700111222"
    assert s.vault_dir == Path("/tmp/custom_vault")
