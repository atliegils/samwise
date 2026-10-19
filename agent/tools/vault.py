"""Obsidian vault tool using standard pathlib."""

from pathlib import Path

from agent.config import settings


def check_vault() -> tuple[bool, str]:
    """Verifies that the Obsidian vault sandbox directory is accessible and writable."""
    try:
        sandbox = (settings.vault_dir / "Sam").resolve()
        sandbox.mkdir(parents=True, exist_ok=True)
        return True, f"Vault writable at {sandbox}"
    except Exception as e:
        return False, f"Vault directory error: {e}"


def _resolve_note_path(filename: str, folder: str = "Sam") -> tuple[Path, Path] | None:
    """Resolves a note path inside the vault and verifies it stays within the vault boundary."""
    vault_root = settings.vault_dir.resolve()
    safe_name = filename if filename.endswith(".md") else f"{filename}.md"
    norm_folder = folder.strip("/\\").replace("\\", "/")
    norm_name = safe_name.replace("\\", "/").lstrip("/")

    if norm_folder and norm_name.startswith(f"{norm_folder}/"):
        target_path = (vault_root / norm_name).resolve()
    else:
        target_path = (vault_root / folder / safe_name).resolve()

    if not target_path.is_relative_to(vault_root):
        return None
    return vault_root, target_path


def create_obsidian_note(filename: str, content: str, folder: str = "Sam") -> str:
    """Creates or overwrites a markdown note in the Obsidian vault.

    Args:
        filename: Name of the note file (e.g., 'daily_log' or 'Places/Home.md').
        content: Full markdown content to write inside the note.
        folder: Subdirectory inside the vault. Defaults to 'Sam'.

    Returns:
        Confirmation message with the relative path of the saved note, or an error string.
    """
    resolved = _resolve_note_path(filename, folder)
    if resolved is None:
        return "Error: Security violation. Attempted to write outside the vault boundary."

    vault_root, target_path = resolved
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(content, encoding="utf-8")

    rel_path = target_path.relative_to(vault_root).as_posix()
    return f"Success: Note saved to {rel_path}"


def append_obsidian_note(filename: str, content: str, folder: str = "Sam") -> str:
    """Appends markdown content to an existing note, or creates it if it does not exist.

    Args:
        filename: Name of the note file (e.g., 'daily_log' or 'Places/Home.md').
        content: Markdown content to append to the note.
        folder: Subdirectory inside the vault. Defaults to 'Sam'.

    Returns:
        Confirmation message with the relative path of the updated note, or an error string.
    """
    resolved = _resolve_note_path(filename, folder)
    if resolved is None:
        return "Error: Security violation. Attempted to write outside the vault boundary."

    vault_root, target_path = resolved
    target_path.parent.mkdir(parents=True, exist_ok=True)
    if target_path.exists():
        existing = target_path.read_text(encoding="utf-8")
        separator = "" if existing.endswith("\n") or not existing else "\n"
        target_path.write_text(f"{existing}{separator}{content}", encoding="utf-8")
    else:
        target_path.write_text(content, encoding="utf-8")

    rel_path = target_path.relative_to(vault_root).as_posix()
    return f"Success: Content appended to {rel_path}"


def read_obsidian_note(filename: str, folder: str = "Sam") -> str:
    """Reads the markdown content of a note in the Obsidian vault.

    Args:
        filename: Name or relative path of the note file (e.g., 'Places/Home.md').
        folder: Subdirectory inside the vault. Defaults to 'Sam'.

    Returns:
        The markdown content of the note, or an error string if not found.
    """
    resolved = _resolve_note_path(filename, folder)
    if resolved is None:
        return "Error: Security violation. Attempted to read outside the vault boundary."

    vault_root, target_path = resolved
    if not target_path.exists() or not target_path.is_file():
        rel_path = target_path.relative_to(vault_root).as_posix()
        return f"Error: Note '{rel_path}' does not exist."

    return target_path.read_text(encoding="utf-8")


def list_obsidian_notes(folder: str = "Sam") -> str:
    """Lists all markdown notes inside the specified vault folder recursively.

    Args:
        folder: Subdirectory inside the vault to list. Defaults to 'Sam'.

    Returns:
        Newline-separated list of relative note paths, or a message if none exist.
    """
    vault_root = settings.vault_dir.resolve()
    target_dir = (vault_root / folder).resolve()

    if not target_dir.is_relative_to(vault_root):
        return "Error: Security violation. Attempted to list outside the vault boundary."

    if not target_dir.exists():
        return f"No notes found in '{folder}'."

    notes = sorted(p.relative_to(vault_root).as_posix() for p in target_dir.rglob("*.md"))
    if not notes:
        return f"No notes found in '{folder}'."
    return "\n".join(notes)


def delete_obsidian_note(filename: str, folder: str = "Sam") -> str:
    """Deletes a markdown note from the Obsidian vault.

    Args:
        filename: Name or relative path of the note file to delete.
        folder: Subdirectory inside the vault. Defaults to 'Sam'.

    Returns:
        Confirmation message or an error string if the note does not exist.
    """
    resolved = _resolve_note_path(filename, folder)
    if resolved is None:
        return "Error: Security violation. Attempted to delete outside the vault boundary."

    vault_root, target_path = resolved
    rel_path = target_path.relative_to(vault_root).as_posix()
    if not target_path.exists() or not target_path.is_file():
        return f"Error: Note '{rel_path}' does not exist."

    target_path.unlink()
    return f"Success: Deleted note {rel_path}"
