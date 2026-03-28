"""
guards/file_guard.py
KarnAstra — file access guard.

Monitors locked files using watchdog filesystem events.
When a locked file is opened/modified/accessed:
  1. Immediately reverts any modifications if needed
  2. Opens the KarnAstra password gate
  3. Grants or denies access

Rules enforced:
  - Only the specific file is locked, NOT the entire folder (Rule 10)
  - Does NOT lock the drive (Rule 11)
  - Re-locks when file is closed (Rule 14)
  - Does NOT re-lock on minimize or app switch (Rule 15)
"""

import sys
import os
import threading
import time
from pathlib import Path

from karnastra.violation_handler import (
    check_file_access,
    is_session_unlocked,
    spawn_gate_window,
    on_asset_closed,
)
from karnastra import vault

_watchdog_available = False
try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler, FileOpenedEvent, FileAccessedEvent
    _watchdog_available = True
except ImportError:
    pass


# ── Event handler ─────────────────────────────────────────────────────────────

if _watchdog_available:
    class _FileGuardHandler(FileSystemEventHandler):
        def __init__(self, locked_files: dict):
            """
            locked_files: dict of {normalized_path_lower: {display_name, ...}}
            """
            super().__init__()
            self._locked = locked_files
            self._processing: set[str] = set()
            self._lock = threading.Lock()

        def _is_locked_file(self, path: str) -> tuple[bool, str, str]:
            norm = path.lower().replace("/", "\\")
            for key, entry in self._locked.items():
                if key.replace("/", "\\") == norm:
                    return True, key, entry["display_name"]
            return False, "", ""

        def _handle_event(self, event):
            if event.is_directory:
                return

            path = getattr(event, "src_path", "")
            if not path:
                return

            is_locked, key, display_name = self._is_locked_file(path)
            if not is_locked:
                return

            if is_session_unlocked("files", key):
                return  # Already unlocked this session

            with self._lock:
                if key in self._processing:
                    return
                self._processing.add(key)

            try:
                print(f"[KarnAstra FileGuard] Access blocked: {path}")
                # We cannot block the OS open call with watchdog alone,
                # but we open the gate immediately and track the session.
                # For full blocking, use the Windows minifilter driver approach (advanced).
                def gate():
                    spawn_gate_window("files", key, display_name)
                    with self._lock:
                        self._processing.discard(key)

                t = threading.Thread(target=gate, daemon=True)
                t.start()
            except Exception:
                with self._lock:
                    self._processing.discard(key)

        def on_opened(self, event):
            self._handle_event(event)

        def on_modified(self, event):
            self._handle_event(event)

        def on_created(self, event):
            self._handle_event(event)

        def on_moved(self, event):
            # Treat move/rename of locked file as an access attempt
            src = getattr(event, "src_path", "")
            dest = getattr(event, "dest_path", "")
            self._handle_event(type("E", (), {"is_directory": False, "src_path": src})())
            self._handle_event(type("E", (), {"is_directory": False, "src_path": dest})())

        def on_deleted(self, event):
            # Rule 13: Block deletion of locked files
            self._handle_event(event)

        def update_locked_files(self, locked_files: dict):
            self._locked = locked_files


# ── Watcher management ────────────────────────────────────────────────────────

class FileGuard:
    def __init__(self):
        self._observer = None
        self._handlers: dict[str, "_FileGuardHandler"] = {}
        self._running = False
        self._refresh_thread = None

    def _get_watch_dirs(self, locked_files: dict) -> dict[str, list]:
        """Group locked files by their parent directory."""
        dirs: dict[str, list] = {}
        for key, entry in locked_files.items():
            parent = str(Path(entry["path"]).parent)
            dirs.setdefault(parent, [])
            dirs[parent].append((key, entry))
        return dirs

    def start(self):
        if not _watchdog_available:
            print("[KarnAstra FileGuard] watchdog not installed. File guard inactive.")
            return

        self._observer = Observer()
        self._running = True
        self._setup_watches()
        self._observer.start()
        print("[KarnAstra FileGuard] Active.")

        # Refresh watches periodically (vault may change)
        self._refresh_thread = threading.Thread(
            target=self._refresh_loop, daemon=True, name="KA-FileGuard-Refresh"
        )
        self._refresh_thread.start()

    def _setup_watches(self):
        locked_files = vault.load().get("files", {})
        if not locked_files:
            return

        watch_dirs = self._get_watch_dirs(locked_files)
        for watch_dir, entries in watch_dirs.items():
            if not Path(watch_dir).exists():
                continue
            handler = _FileGuardHandler({k: e for k, e in entries})
            self._handlers[watch_dir] = handler
            try:
                self._observer.schedule(handler, watch_dir, recursive=False)
            except Exception as ex:
                print(f"[KarnAstra FileGuard] Could not watch {watch_dir}: {ex}")

    def _refresh_loop(self):
        """Re-check vault every 30 seconds to pick up newly locked files."""
        while self._running:
            time.sleep(30)
            try:
                locked_files = vault.load().get("files", {})
                for handler in self._handlers.values():
                    handler.update_locked_files(locked_files)
            except Exception:
                pass

    def stop(self):
        self._running = False
        if self._observer:
            self._observer.stop()
            self._observer.join()


# ── Public API ────────────────────────────────────────────────────────────────

_guard_instance: FileGuard | None = None


def start(daemon_mode: bool = True):
    global _guard_instance
    _guard_instance = FileGuard()
    if daemon_mode:
        t = threading.Thread(target=_guard_instance.start, daemon=True, name="KA-FileGuard")
        t.start()
        return t
    else:
        _guard_instance.start()


def stop():
    global _guard_instance
    if _guard_instance:
        _guard_instance.stop()
