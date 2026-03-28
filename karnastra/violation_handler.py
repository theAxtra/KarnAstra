"""
violation_handler.py
KarnAstra — violation enforcement engine.

When a locked asset is accessed:
  1. Opens a Windows CMD window (or uses current terminal)
  2. Runs the 4-attempt password gate
  3. Grants or permanently blocks access for this session
  4. Re-locks when the asset is closed / device sleeps / shuts down

Rules enforced (from spec):
  - Strictly blocks all access until correct password given
  - 15-minute cooldown after 4 failures — persists across reboots
  - No admin bypass
  - Re-locks on: close button, sleep, shutdown, restart, hibernate, screen timeout
  - Does NOT re-lock on: minimize, switching to another app
  - If someone tries to DELETE a locked asset, same gate applies
"""

import os
import sys
import subprocess
import threading
from pathlib import Path

from karnastra.password_manager import prompt_password_gate, is_on_cooldown
from karnastra import vault


# ── Session unlock registry ───────────────────────────────────────────────────
# Maps (category, key) → True while asset is open in this session.
# Re-lock clears the entry.

_session_unlocked: dict[tuple[str, str], bool] = {}
_lock = threading.Lock()


def is_session_unlocked(category: str, key: str) -> bool:
    with _lock:
        return _session_unlocked.get((category, key), False)


def set_session_unlocked(category: str, key: str, value: bool) -> None:
    with _lock:
        if value:
            _session_unlocked[(category, key)] = True
        else:
            _session_unlocked.pop((category, key), None)


# ── Core gate ─────────────────────────────────────────────────────────────────

def enforce_gate(category: str, key: str, asset_name: str) -> bool:
    """
    Called whenever a locked asset is about to be accessed.
    Returns True if access is permitted, False if denied.

    If already unlocked for this session, passes through immediately.
    """
    if is_session_unlocked(category, key):
        return True

    on_cd, remaining = is_on_cooldown(category, key)
    if on_cd:
        mins = remaining // 60
        secs = remaining % 60
        _show_cooldown_window(asset_name, mins, secs)
        return False

    granted = prompt_password_gate(category, key, asset_name)
    if granted:
        set_session_unlocked(category, key, True)
    return granted


def on_asset_closed(category: str, key: str) -> None:
    """
    Call this when the asset's window is closed via the close button.
    Re-locks immediately.
    """
    set_session_unlocked(category, key, False)


def on_system_event(event: str) -> None:
    """
    Call this on system events: 'sleep', 'shutdown', 'restart', 'hibernate', 'screen_off'.
    Re-locks ALL currently open assets.
    """
    with _lock:
        _session_unlocked.clear()


# ── App-specific enforcement ──────────────────────────────────────────────────

def check_app_launch(process_name: str) -> bool:
    """
    Called by app_guard when a new process is detected.
    process_name: the executable name e.g. "brave.exe"

    Returns True if launch should be ALLOWED, False if it must be BLOCKED.
    """
    app_key = process_name.strip().lower()
    vault_data = vault.load()

    # Check direct key match
    if app_key in vault_data["apps"]:
        entry = vault_data["apps"][app_key]
        display = entry["display_name"]
        return enforce_gate("apps", app_key, display)

    # Check display_name match (user may have typed "Brave Browser" not "brave.exe")
    for key, entry in vault_data["apps"].items():
        if entry["display_name"].lower() in process_name.lower() or process_name.lower() in entry["display_name"].lower():
            return enforce_gate("apps", key, entry["display_name"])

    return True  # Not a locked app — allow


def check_file_access(file_path: str) -> bool:
    """
    Called by file_guard when a file access event fires.
    Returns True if access is ALLOWED, False if BLOCKED.
    """
    key = file_path.strip().lower()
    vault_data = vault.load()
    if key in vault_data["files"]:
        entry = vault_data["files"][key]
        return enforce_gate("files", key, entry["display_name"])
    return True


def check_folder_access(folder_path: str) -> bool:
    """
    Called by folder_guard when a directory access event fires.
    Returns True if access is ALLOWED, False if BLOCKED.
    Only the folder itself is checked — not individual files inside.
    """
    key = folder_path.strip().lower()
    vault_data = vault.load()

    # Exact match
    if key in vault_data["folders"]:
        entry = vault_data["folders"][key]
        return enforce_gate("folders", key, entry["display_name"])

    # Check if path is the locked folder itself (normalize separators)
    normalized = key.replace("/", "\\")
    for locked_key, entry in vault_data["folders"].items():
        if locked_key.replace("/", "\\") == normalized:
            return enforce_gate("folders", locked_key, entry["display_name"])

    return True


def check_delete_attempt(category: str, key: str) -> bool:
    """
    Called when someone tries to delete or uninstall a locked asset.
    Same gate as access. No bypass.
    """
    vault_data = vault.load()
    entry = vault_data.get(category, {}).get(key)
    if not entry:
        return True
    return enforce_gate(category, key, entry["display_name"])


# ── UI helpers for blocked state ──────────────────────────────────────────────

def _show_cooldown_window(asset_name: str, mins: int, secs: int) -> None:
    """Print cooldown message to current terminal."""
    print(f"""
\033[91m
  ██╗  ██╗ █████╗ ██████╗ ███╗   ██╗ █████╗ ███████╗████████╗██████╗  █████╗
  ██║ ██╔╝██╔══██╗██╔══██╗████╗  ██║██╔══██╗██╔════╝╚══██╔══╝██╔══██╗██╔══██╗
  █████╔╝ ███████║██████╔╝██╔██╗ ██║███████║███████╗   ██║   ██████╔╝███████║
  ██╔═██╗ ██╔══██║██╔══██╗██║╚██╗██║██╔══██║╚════██║   ██║   ██╔══██╗██╔══██║
  ██║  ██╗██║  ██║██║  ██║██║ ╚████║██║  ██║███████║   ██║   ██║  ██║██║  ██║
  ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝╚═╝  ╚═╝╚══════╝   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═╝
\033[0m""")
    print(f"  This asset is locked: \033[93m{asset_name}\033[0m")
    print(f"  \033[90m{'─' * 60}\033[0m")
    print(f"\n  \033[91mAll attempts exhausted.\033[0m")
    print(f"  Try again after \033[93m{mins}m {secs}s\033[0m.\n")


def spawn_gate_window(category: str, key: str, asset_name: str) -> bool:
    """
    For use by guards running in background threads:
    Opens a new cmd.exe window to run the password gate,
    then waits for result via a temp result file.

    Returns True if access granted.
    """
    if is_session_unlocked(category, key):
        return True

    # Build a small inline Python script that runs the gate and writes result
    import tempfile
    result_file = Path(tempfile.mktemp(suffix=".ka_result"))

    script = f"""
import sys
sys.path.insert(0, r'{Path(__file__).parent.parent}')
from karnastra.password_manager import prompt_password_gate
result = prompt_password_gate({repr(category)}, {repr(key)}, {repr(asset_name)})
with open(r'{result_file}', 'w') as f:
    f.write('1' if result else '0')
input()
"""
    script_file = result_file.with_suffix(".py")
    script_file.write_text(script)

    try:
        if os.name == "nt":
            subprocess.Popen(
                ["cmd.exe", "/c", "start", "cmd.exe", "/k",
                 f'python "{script_file}"'],
                shell=False
            )
        else:
            subprocess.Popen(["python3", str(script_file)])

        # Wait up to 5 minutes for user to respond
        import time
        timeout = 300
        elapsed = 0
        while not result_file.exists() and elapsed < timeout:
            time.sleep(1)
            elapsed += 1

        if result_file.exists():
            outcome = result_file.read_text().strip() == "1"
            result_file.unlink(missing_ok=True)
            script_file.unlink(missing_ok=True)
            if outcome:
                set_session_unlocked(category, key, True)
            return outcome

    except Exception:
        pass
    finally:
        script_file.unlink(missing_ok=True)

    return False
