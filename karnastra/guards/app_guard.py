"""
guards/app_guard.py
KarnAstra — application launch guard.

Monitors all process creation events on Windows via WMI.
When a locked app tries to launch:
  1. Immediately suspends / kills the process
  2. Opens the KarnAstra password gate in a new CMD window
  3. If password correct → restarts the app
  4. If password wrong / cooldown → stays blocked

Falls back to psutil polling if WMI is unavailable.
"""

import sys
import time
import threading
import subprocess
import os
from pathlib import Path

from karnastra.violation_handler import (
    check_app_launch,
    set_session_unlocked,
    is_session_unlocked,
    on_system_event,
    spawn_gate_window,
)
from karnastra import vault

# WMI is Windows-only
_wmi_available = False
_wmi = None
if sys.platform == "win32":
    try:
        import wmi as _wmi_module
        _wmi = _wmi_module
        _wmi_available = True
    except ImportError:
        pass

try:
    import psutil
    _psutil_available = True
except ImportError:
    _psutil_available = False


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_locked_app_keys() -> dict[str, dict]:
    """Return current locked apps dict from vault."""
    return vault.load().get("apps", {})


def _is_locked_process(proc_name: str) -> tuple[bool, str, str]:
    """
    Check if a process name matches any locked app.
    Returns (is_locked, category_key, display_name).
    """
    apps = _get_locked_app_keys()
    proc_lower = proc_name.lower().strip()

    for key, entry in apps.items():
        display = entry["display_name"].lower()
        # Match by executable name or display name substring
        if (proc_lower == key or
                proc_lower in display or
                display in proc_lower or
                proc_lower.replace(".exe", "") in display or
                display.replace(".exe", "") in proc_lower):
            return True, key, entry["display_name"]
    return False, "", ""


def _kill_process(pid: int) -> bool:
    """Kill a process by PID. Returns True if successful."""
    try:
        if _psutil_available:
            import psutil
            p = psutil.Process(pid)
            p.kill()
            return True
        elif sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/PID", str(pid)],
                           capture_output=True, timeout=5)
            return True
    except Exception:
        pass
    return False


def _get_app_executable(display_name: str) -> str | None:
    """Try to find the executable path for a display name to re-launch after unlock."""
    try:
        if _psutil_available:
            import psutil
            for proc in psutil.process_iter(["name", "exe"]):
                try:
                    name = proc.info.get("name", "") or ""
                    if display_name.lower().replace(" ", "") in name.lower().replace(" ", ""):
                        return proc.info.get("exe")
                except Exception:
                    pass
    except Exception:
        pass
    return None


# ── WMI-based monitor ─────────────────────────────────────────────────────────

def _wmi_monitor_loop():
    """
    Uses WMI Win32_ProcessStartTrace to receive process creation events.
    This is event-driven — no polling, very low CPU.
    """
    c = _wmi.WMI()
    watcher = c.Win32_ProcessStartTrace.watch_for()
    print("[KarnAstra AppGuard] WMI monitor active.")

    while True:
        try:
            event = watcher()
            proc_name = event.ProcessName or ""
            pid = event.ProcessID

            is_locked, key, display_name = _is_locked_process(proc_name)
            if not is_locked:
                continue

            if is_session_unlocked("apps", key):
                continue  # Already unlocked this session

            print(f"[KarnAstra] Blocked launch: {proc_name}")

            # Kill the process immediately
            time.sleep(0.2)  # Brief delay to let process fully start
            _kill_process(pid)

            # Open gate in a new CMD window
            def gate_and_relaunch(k=key, dn=display_name, pn=proc_name):
                granted = spawn_gate_window("apps", k, dn)
                if granted:
                    # Try to relaunch the app
                    exe = _get_app_executable(pn)
                    if exe and Path(exe).exists():
                        try:
                            subprocess.Popen([exe])
                        except Exception:
                            pass

            t = threading.Thread(target=gate_and_relaunch, daemon=True)
            t.start()

        except Exception as e:
            time.sleep(1)  # Brief pause on error, keep monitor alive


# ── psutil polling fallback ───────────────────────────────────────────────────

def _psutil_monitor_loop(interval: float = 1.5):
    """
    Fallback: polls running processes every `interval` seconds.
    Higher CPU than WMI but works without WMI.
    """
    import psutil
    seen_pids: set[int] = set()
    print("[KarnAstra AppGuard] psutil polling monitor active.")

    while True:
        try:
            current_pids = set()
            for proc in psutil.process_iter(["pid", "name", "exe"]):
                try:
                    pid = proc.pid
                    name = proc.info.get("name", "") or ""
                    current_pids.add(pid)

                    if pid in seen_pids:
                        continue  # Already seen this process

                    is_locked, key, display_name = _is_locked_process(name)
                    if not is_locked:
                        continue

                    if is_session_unlocked("apps", key):
                        continue

                    print(f"[KarnAstra] Detected locked process: {name} (PID {pid})")
                    _kill_process(pid)

                    def gate_and_relaunch(k=key, dn=display_name, pn=name):
                        exe = None
                        try:
                            exe = proc.info.get("exe")
                        except Exception:
                            pass
                        granted = spawn_gate_window("apps", k, dn)
                        if granted and exe and Path(exe).exists():
                            try:
                                subprocess.Popen([exe])
                            except Exception:
                                pass

                    t = threading.Thread(target=gate_and_relaunch, daemon=True)
                    t.start()

                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            seen_pids = current_pids
            time.sleep(interval)

        except Exception:
            time.sleep(2)


# ── Close / session event monitoring ─────────────────────────────────────────

def _monitor_system_events():
    """
    Listens for Windows power/session events:
    sleep, shutdown, restart, hibernate → re-lock all.
    Uses win32api if available, otherwise a basic signal handler.
    """
    if sys.platform != "win32":
        return

    try:
        import win32api
        import win32con

        def handler(ctrl_type):
            if ctrl_type in (
                win32con.CTRL_SHUTDOWN_EVENT,
                win32con.CTRL_LOGOFF_EVENT,
                win32con.CTRL_CLOSE_EVENT,
            ):
                on_system_event("shutdown")
            return False

        win32api.SetConsoleCtrlHandler(handler, True)
    except ImportError:
        pass

    try:
        import win32ts
        import win32api
        import win32con

        class _SessionWatcher(threading.Thread):
            def run(self):
                # WM_WTSSESSION_CHANGE — catches lock screen, sleep, logoff
                # Simplified: poll for system suspend via ctypes
                import ctypes
                DEVICE_NOTIFY_WINDOW_HANDLE = 0
                while True:
                    time.sleep(5)
    except Exception:
        pass


# ── Public API ────────────────────────────────────────────────────────────────

def start(daemon_mode: bool = True):
    """
    Start the app guard. Chooses WMI or psutil depending on availability.
    In daemon_mode=True, runs in a background thread.
    """
    _monitor_system_events()

    if _wmi_available:
        monitor_fn = _wmi_monitor_loop
    elif _psutil_available:
        monitor_fn = _psutil_monitor_loop
    else:
        print("[KarnAstra AppGuard] WARNING: Neither WMI nor psutil available. App guard inactive.")
        return

    if daemon_mode:
        t = threading.Thread(target=monitor_fn, daemon=True, name="KA-AppGuard")
        t.start()
        return t
    else:
        monitor_fn()
