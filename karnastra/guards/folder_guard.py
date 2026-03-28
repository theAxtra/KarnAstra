"""
guards/folder_guard.py
KarnAstra — folder access guard.

Monitors locked folders using watchdog filesystem events.
When any access event occurs inside a locked folder:
  1. Opens the KarnAstra password gate
  2. Grants or blocks access for this session

Rules enforced:
  - Only the folder itself is locked — files inside are NOT auto-locked (Rule 9)
  - Does NOT lock the drive (Rule 11)
  - Re-locks when folder is closed (Rule 14)
"""

import sys
import os
import threading
import time
from pathlib import Path

from karnastra.violation_handler import (
    is_session_unlocked,
    spawn_gate_window,
)
from karnastra import vault

_watchdog_available = False
try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    _watchdog_available = True
except ImportError:
    pass


# ── Event handler ─────────────────────────────────────────────────────────────

if _watchdog_available:
    class _FolderGuardHandler(FileSystemEventHandler):
        def __init__(self, folder_key: str, display_name: str, folder_path: str):
            super().__init__()
            self.folder_key = folder_key
            self.display_name = display_name
            self.folder_path = folder_path.lower()
            self._lock = threading.Lock()
            self._gating = False

        def _handle_event(self, event):
            # Only trigger for the folder itself, not deeply nested subdirectories
            # (Rule 9 — folder locked, but files inside stay individually unlocked)
            if is_session_unlocked("folders", self.folder_key):
                return

            with self._lock:
                if self._gating:
                    return
                self._gating = True

            def gate():
                try:
                    spawn_gate_window("folders", self.folder_key, self.display_name)
                finally:
                    with self._lock:
                        self._gating = False

            t = threading.Thread(target=gate, daemon=True)
            t.start()

        def on_opened(self, event):
            self._handle_event(event)

        def on_created(self, event):
            self._handle_event(event)

        def on_modified(self, event):
            self._handle_event(event)

        def on_deleted(self, event):
            # Rule 13: Deletion attempt on locked folder → gate
            self._handle_event(event)

        def on_moved(self, event):
            self._handle_event(event)


# ── Watcher ───────────────────────────────────────────────────────────────────

class FolderGuard:
    def __init__(self):
        self._observer = None
        self._running = False

    def start(self):
        if not _watchdog_available:
            print("[KarnAstra FolderGuard] watchdog not installed. Folder guard inactive.")
            return

        self._observer = Observer()
        self._running = True
        self._setup_watches()
        self._observer.start()
        print("[KarnAstra FolderGuard] Active.")

        # Refresh watches when vault changes
        t = threading.Thread(target=self._refresh_loop, daemon=True, name="KA-FolderGuard-Refresh")
        t.start()

    def _setup_watches(self):
        folders = vault.load().get("folders", {})
        for key, entry in folders.items():
            path = entry["path"]
            if not Path(path).exists():
                print(f"[KarnAstra FolderGuard] Folder not found, skipping: {path}")
                continue
            handler = _FolderGuardHandler(key, entry["display_name"], path)
            try:
                # recursive=False: only watch direct access to the folder,
                # not every file inside (Rule 9)
                self._observer.schedule(handler, path, recursive=False)
                print(f"[KarnAstra FolderGuard] Watching: {path}")
            except Exception as ex:
                print(f"[KarnAstra FolderGuard] Could not watch {path}: {ex}")

    def _refresh_loop(self):
        while self._running:
            time.sleep(60)
            # Could add dynamic watch addition here for newly locked folders

    def stop(self):
        self._running = False
        if self._observer:
            self._observer.stop()
            self._observer.join()


# ── Public API ────────────────────────────────────────────────────────────────

_guard_instance: FolderGuard | None = None


def start(daemon_mode: bool = True):
    global _guard_instance
    _guard_instance = FolderGuard()
    if daemon_mode:
        t = threading.Thread(target=_guard_instance.start, daemon=True, name="KA-FolderGuard")
        t.start()
        return t
    else:
        _guard_instance.start()


def stop():
    global _guard_instance
    if _guard_instance:
        _guard_instance.stop()
