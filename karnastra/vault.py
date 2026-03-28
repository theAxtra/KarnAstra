"""
vault.py
KarnAstra — secure local storage in %APPDATA%/KarnAstra\vault.json
Stores: locked assets, SHA-512 hashes, lock dates, cooldown state.
Never stores plaintext passwords. Ever.
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path


APPDATA = os.environ.get("APPDATA", str(Path.home()))
VAULT_DIR = Path(APPDATA) / "KarnAstra"
VAULT_FILE = VAULT_DIR / "vault.json"

_EMPTY_VAULT = {
    "apps": {},
    "files": {},
    "folders": {},
    "cooldowns": {}
}


def _ensure_vault_dir():
    """Create vault directory silently if it doesn't exist."""
    VAULT_DIR.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(str(VAULT_DIR), 0x02)  # FILE_ATTRIBUTE_HIDDEN
        except Exception:
            pass


def load() -> dict:
    """Load vault from disk. Returns empty vault structure if missing or corrupt."""
    _ensure_vault_dir()
    if not VAULT_FILE.exists():
        return _deep_copy_empty()
    try:
        with open(VAULT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        for key in _EMPTY_VAULT:
            if key not in data:
                data[key] = {}
        return data
    except (json.JSONDecodeError, IOError):
        return _deep_copy_empty()


def save(vault: dict) -> None:
    """Persist vault to disk atomically."""
    _ensure_vault_dir()
    tmp = VAULT_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(vault, f, indent=2, ensure_ascii=False)
    tmp.replace(VAULT_FILE)


def _deep_copy_empty() -> dict:
    return {k: {} for k in _EMPTY_VAULT}


# ── Asset helpers ─────────────────────────────────────────────────────────────

def add_app(name: str, hash512: str) -> None:
    vault = load()
    key = name.strip().lower()
    vault["apps"][key] = {
        "display_name": name.strip(),
        "hash": hash512,
        "locked_at": datetime.now().strftime("%d-%m-%y")
    }
    save(vault)


def add_file(name: str, path: str, hash512: str) -> None:
    vault = load()
    key = path.strip().lower()
    vault["files"][key] = {
        "display_name": name.strip(),
        "path": path.strip(),
        "hash": hash512,
        "locked_at": datetime.now().strftime("%d-%m-%y")
    }
    save(vault)


def add_folder(name: str, path: str, hash512: str) -> None:
    vault = load()
    key = path.strip().lower()
    vault["folders"][key] = {
        "display_name": name.strip(),
        "path": path.strip(),
        "hash": hash512,
        "locked_at": datetime.now().strftime("%d-%m-%y")
    }
    save(vault)


def remove_asset(category: str, key: str) -> None:
    """Permanently delete asset and its hash from vault."""
    vault = load()
    vault[category].pop(key, None)
    vault["cooldowns"].pop(key, None)
    save(vault)


def get_all_assets() -> list[dict]:
    """Return all locked assets sorted alphabetically by display_name."""
    vault = load()
    assets = []
    for app_key, app in vault["apps"].items():
        assets.append({
            "type": "App",
            "key": app_key,
            "category": "apps",
            "display_name": app["display_name"],
            "path": "NA",
            "locked_at": app["locked_at"]
        })
    for f_key, f in vault["files"].items():
        assets.append({
            "type": "File",
            "key": f_key,
            "category": "files",
            "display_name": f["display_name"],
            "path": f["path"],
            "locked_at": f["locked_at"]
        })
    for fo_key, fo in vault["folders"].items():
        assets.append({
            "type": "Folder",
            "key": fo_key,
            "category": "folders",
            "display_name": fo["display_name"],
            "path": fo["path"],
            "locked_at": fo["locked_at"]
        })
    assets.sort(key=lambda a: a["display_name"].lower())
    return assets


def find_assets_by_name(name: str) -> list[dict]:
    """Find all assets matching a display_name (case-insensitive)."""
    target = name.strip().lower()
    return [a for a in get_all_assets() if a["display_name"].lower() == target]


def get_hash(category: str, key: str) -> str | None:
    vault = load()
    entry = vault.get(category, {}).get(key)
    return entry["hash"] if entry else None


# ── Cooldown helpers ──────────────────────────────────────────────────────────

def set_cooldown(key: str, until_iso: str) -> None:
    vault = load()
    vault["cooldowns"][key] = until_iso
    save(vault)


def get_cooldown(key: str) -> str | None:
    vault = load()
    return vault["cooldowns"].get(key)


def clear_cooldown(key: str) -> None:
    vault = load()
    vault["cooldowns"].pop(key, None)
    save(vault)
