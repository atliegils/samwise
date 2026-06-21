import os

VAULT_ROOT = "/workspace/vault"
SANDBOX_DIR = os.path.abspath(os.path.join(VAULT_ROOT, "Sam"))

def create_obsidian_note(filename: str, content: str, folder: str = "Sam") -> str:
    """
    Creates or overwrites a markdown note inside the Obsidian vault.
    If writing outside the 'Sam' folder, requires human verification.
    """
    # 1. Force strict path resolution to prevent path traversal attacks (e.g., ../../)
    target_dir = os.path.abspath(os.path.join(VAULT_ROOT, folder))
    target_file = os.path.abspath(os.path.join(target_dir, filename if filename.endswith('.md') else f"{filename}.md"))
    
    # Security Guard: Ensure the target file is actually inside the vault root
    if not target_file.startswith(os.path.abspath(VAULT_ROOT)):
        return "❌ Error: Security violation. Attempted to write outside the vault boundary."
    
    # Ensure the specific folder directory physically exists
    os.makedirs(target_dir, exist_ok=True)
    
    # 2. Determine if Human-in-the-Loop verification is triggered
    is_in_sandbox = target_file.startswith(SANDBOX_DIR)
    
    if not is_in_sandbox:
        print(f"\n🛑 [HITL GUARD] The agent wants to write outside its sandbox!")
        print(f"📄 Target File: {target_file}")
        print(f"📝 Content Snippet:\n---\n{content[:200]}...\n---")
        
        # Freeze execution and demand physical user terminal input
        choice = input("Allow this action? (y/n): ").strip().lower()
        if choice != 'y':
            return "❌ Action denied by user."

    # 3. Execute the write operation safely
    try:
        with open(target_file, "w", encoding="utf-8") as f:
            f.write(content)
        
        status_prefix = "🟢 [Auto-Approved]" if is_in_sandbox else "⚠️ [User-Approved]"
        print(f"{status_prefix} Note written successfully to {target_file}")
        return f"Success: Note saved to {os.path.join(folder, filename)}"
        
    except Exception as e:
        return f"❌ Error writing file: {str(e)}"

if __name__ == "__main__":
    # Standard quick diagnostic test
    print("Test 1: Writing to Sandbox (Should be fully automatic)...")
    print(create_obsidian_note("test_sandbox", "# Hello\nThis is auto-approved.", "Sam"))
    
    print("\nTest 2: Writing to Vault Root (Should prompt you for permission!)...")
    print(create_obsidian_note("critical_brain_note", "# Warning\nDid it ask you?", ""))