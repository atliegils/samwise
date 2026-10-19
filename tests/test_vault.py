"""Tests for the Obsidian vault tool."""

from pathlib import Path

from agent.config import settings
from agent.tools.vault import (
    append_obsidian_note,
    create_obsidian_note,
    delete_obsidian_note,
    list_obsidian_notes,
    read_obsidian_note,
)


def test_create_note_in_default_folder(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "vault_dir", tmp_path)

    result = create_obsidian_note("log_2026_10_17", "# Hello Sam")
    assert result == "Success: Note saved to Sam/log_2026_10_17.md"

    saved_file = tmp_path / "Sam" / "log_2026_10_17.md"
    assert saved_file.exists()
    assert saved_file.read_text(encoding="utf-8") == "# Hello Sam"


def test_create_note_with_md_extension_and_subfolder(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "vault_dir", tmp_path)

    result = create_obsidian_note("atli.md", "Software Engineer", folder="Sam/People")
    assert result == "Success: Note saved to Sam/People/atli.md"
    assert (tmp_path / "Sam" / "People" / "atli.md").read_text(
        encoding="utf-8"
    ) == "Software Engineer"


def test_append_read_list_and_delete_notes(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "vault_dir", tmp_path)

    assert list_obsidian_notes() == "No notes found in 'Sam'."

    create_obsidian_note("Places/Home", "# Home\n- Address: Geirþrúðarhagi 6A")
    append_res = append_obsidian_note("Sam/Places/Home.md", "- Notes: Confirmed")
    assert append_res == "Success: Content appended to Sam/Places/Home.md"

    content = read_obsidian_note("Sam/Places/Home.md")
    assert content == "# Home\n- Address: Geirþrúðarhagi 6A\n- Notes: Confirmed"

    listed = list_obsidian_notes()
    assert listed == "Sam/Places/Home.md"

    del_res = delete_obsidian_note("Places/Home")
    assert del_res == "Success: Deleted note Sam/Places/Home.md"
    assert read_obsidian_note("Places/Home").startswith("Error: Note 'Sam/Places/Home.md'")


def test_vault_tools_block_path_traversal(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "vault_dir", tmp_path / "vault")

    assert create_obsidian_note("../../evil", "hacked", folder="Sam").startswith(
        "Error: Security violation"
    )
    assert append_obsidian_note("../../evil", "hacked", folder="Sam").startswith(
        "Error: Security violation"
    )
    assert read_obsidian_note("../../evil", folder="Sam").startswith("Error: Security violation")
    assert list_obsidian_notes(folder="../../").startswith("Error: Security violation")
    assert delete_obsidian_note("../../evil", folder="Sam").startswith(
        "Error: Security violation"
    )
    assert not (tmp_path / "evil.md").exists()
