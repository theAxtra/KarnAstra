"""
password_manager.py
KarnAstra — password hashing and enforcement engine.

Rules enforced here:
  - Plaintext → SHA-512 immediately, never stored
  - 4 attempts per session per asset
  - 15-minute cooldown after 4 failures (persisted across reboots)
  - Cooldown cannot be bypassed by anyone, including admin
"""

import hashlib
import getpass
from datetime import datetime, timedelta

from karnastra import vault


def hash_password(plaintext: str) -> str:
    """Convert plaintext to SHA-512 hex digest. Plaintext is discarded immediately."""
    return hashlib.sha512(plaintext.encode("utf-8")).hexdigest()


def _cooldown_key(category: str, key: str) -> str:
    return f"{category}::{key}"


def is_on_cooldown(category: str, key: str) -> tuple[bool, int]:
    """
    Returns (on_cooldown: bool, seconds_remaining: int).
    If not on cooldown, returns (False, 0).
    """
    cd_key = _cooldown_key(category, key)
    until_iso = vault.get_cooldown(cd_key)
    if not until_iso:
        return False, 0
    until = datetime.fromisoformat(until_iso)
    now = datetime.now()
    if now >= until:
        vault.clear_cooldown(cd_key)
        return False, 0
    remaining = int((until - now).total_seconds())
    return True, remaining


def _start_cooldown(category: str, key: str) -> None:
    cd_key = _cooldown_key(category, key)
    until = datetime.now() + timedelta(minutes=15)
    vault.set_cooldown(cd_key, until.isoformat())


def prompt_password_gate(category: str, key: str, asset_name: str) -> bool:
    """
    Opens the 4-attempt password gate in the current terminal.
    Returns True if access is granted, False if all attempts exhausted.
    Enforces cooldown before allowing any attempts.
    """
    on_cd, remaining = is_on_cooldown(category, key)
    if on_cd:
        mins = remaining // 60
        secs = remaining % 60
        _print_locked_banner(asset_name)
        print(f"\n  All attempts exhausted. Try again after {mins}m {secs}s.\n")
        return False

    stored_hash = vault.get_hash(category, key)
    if stored_hash is None:
        return True  # Asset was unlocked/removed

    MAX_ATTEMPTS = 4
    for attempt in range(1, MAX_ATTEMPTS + 1):
        _print_locked_banner(asset_name)
        try:
            entered = getpass.getpass(f"\n  Enter Password ({attempt}/{MAX_ATTEMPTS}): ")
        except (KeyboardInterrupt, EOFError):
            print("\n\n  Access denied.\n")
            return False

        if hash_password(entered) == stored_hash:
            _print_unlocked_banner(asset_name)
            return True
        else:
            if attempt < MAX_ATTEMPTS:
                print(f"\n  Incorrect password.\n")
            else:
                _start_cooldown(category, key)
                print(f"\n  All attempts exhausted. Try again after 15 Minutes.\n")
                return False

    return False


def verify_password_for_unlock(category: str, key: str, asset_name: str) -> bool:
    """
    Single password verification used in the Unlock Assets menu.
    No attempt counter here — the user is intentionally unlocking.
    Returns True if password matches.
    """
    stored_hash = vault.get_hash(category, key)
    if stored_hash is None:
        return False
    try:
        entered = getpass.getpass(f"  Enter Password: ")
    except (KeyboardInterrupt, EOFError):
        return False
    return hash_password(entered) == stored_hash


# ── Terminal banners ──────────────────────────────────────────────────────────

def _print_locked_banner(asset_name: str) -> None:
    import os
    os.system("cls" if os.name == "nt" else "clear")
    print("""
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


def _print_unlocked_banner(asset_name: str) -> None:
    import os
    os.system("cls" if os.name == "nt" else "clear")
    print("""
\033[92m
  ██╗   ██╗███╗   ██╗██╗      ██████╗  ██████╗██╗  ██╗███████╗██████╗
  ██║   ██║████╗  ██║██║     ██╔═══██╗██╔════╝██║ ██╔╝██╔════╝██╔══██╗
  ██║   ██║██╔██╗ ██║██║     ██║   ██║██║     █████╔╝ █████╗  ██║  ██║
  ██║   ██║██║╚██╗██║██║     ██║   ██║██║     ██╔═██╗ ██╔══╝  ██║  ██║
  ╚██████╔╝██║ ╚████║███████╗╚██████╔╝╚██████╗██║  ██╗███████╗██████╔╝
   ╚═════╝ ╚═╝  ╚═══╝╚══════╝ ╚═════╝  ╚═════╝╚═╝  ╚═╝╚══════╝╚═════╝
\033[0m""")
    print(f"  Asset Unlocked: \033[92m{asset_name}\033[0m\n")
