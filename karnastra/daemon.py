"""
daemon.py
KarnAstra — Windows background service.

Registers as a Windows Service that:
  - Starts automatically at system boot
  - Launches all guards (app, file, folder)
  - Handles system events (sleep, shutdown, hibernate → re-lock)
  - Restarts guards if they crash

Install as service:   python daemon.py install
Start service:        python daemon.py start
Stop service:         python daemon.py stop
Remove service:       python daemon.py remove
Run interactively:    python daemon.py run
"""

import sys
import os
import time
import threading
import logging
from pathlib import Path

# ── Logging setup ─────────────────────────────────────────────────────────────
LOG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "KarnAstra" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "karnastra.log"

logging.basicConfig(
    filename=str(LOG_FILE),
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
log = logging.getLogger("KarnAstra")


# ── Guard imports ─────────────────────────────────────────────────────────────
from karnastra.guards import app_guard, file_guard, folder_guard
from karnastra.violation_handler import on_system_event


# ── System event listener ─────────────────────────────────────────────────────

def _listen_for_system_events():
    """
    On Windows, listens for sleep/hibernate/shutdown events using
    win32api power notification. Re-locks all assets on these events.
    """
    if sys.platform != "win32":
        return

    try:
        import win32api
        import win32con
        import ctypes

        HWND_MESSAGE = -3

        def wnd_proc(hwnd, msg, wparam, lparam):
            WM_POWERBROADCAST = 0x0218
            PBT_APMSUSPEND     = 0x0004
            PBT_APMHIBERNATE   = 0x0007
            PBT_APMPOWERSTATUSCHANGE = 0x000A

            if msg == WM_POWERBROADCAST:
                if wparam in (PBT_APMSUSPEND, PBT_APMHIBERNATE):
                    log.info("System sleep/hibernate detected — re-locking all assets.")
                    on_system_event("sleep")

            WM_ENDSESSION = 0x0016
            WM_QUERYENDSESSION = 0x0011
            if msg in (WM_ENDSESSION, WM_QUERYENDSESSION):
                log.info("System shutdown/restart detected — re-locking all assets.")
                on_system_event("shutdown")

            return ctypes.windll.user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        # Create message-only window to receive system messages
        wc = win32api.WNDCLASS()
        wc.lpszClassName = "KarnAstraMessageWindow"
        wc.lpfnWndProc   = wnd_proc
        win32api.RegisterClass(wc)
        hwnd = win32api.CreateWindowEx(
            0, "KarnAstraMessageWindow", None, 0,
            0, 0, 0, 0, HWND_MESSAGE, None, None, None
        )
        # Register for power notifications
        ctypes.windll.user32.RegisterPowerSettingNotification(
            hwnd, ctypes.byref(ctypes.c_char * 16), 0
        )

        import win32gui
        win32gui.PumpMessages()

    except Exception as e:
        log.warning(f"System event listener unavailable: {e}")


# ── Guard supervisor ──────────────────────────────────────────────────────────

def _supervised_start(guard_module, name: str, interval: int = 5):
    """Start a guard and automatically restart it if it crashes."""
    while True:
        try:
            log.info(f"Starting {name}...")
            guard_module.start(daemon_mode=False)
        except Exception as e:
            log.error(f"{name} crashed: {e}. Restarting in {interval}s...")
            time.sleep(interval)


def _start_all_guards():
    guards = [
        (app_guard,    "AppGuard"),
        (file_guard,   "FileGuard"),
        (folder_guard, "FolderGuard"),
    ]
    threads = []
    for module, name in guards:
        t = threading.Thread(
            target=_supervised_start,
            args=(module, name),
            daemon=True,
            name=f"KA-{name}-Supervisor"
        )
        t.start()
        threads.append(t)
        log.info(f"{name} supervisor thread started.")
    return threads


# ── Windows Service (via pywin32) ─────────────────────────────────────────────

_service_available = False
if sys.platform == "win32":
    try:
        import win32serviceutil
        import win32service
        import win32event
        import servicemanager
        _service_available = True
    except ImportError:
        pass

if _service_available:
    class KarnAstraService(win32serviceutil.ServiceFramework):
        _svc_name_         = "KarnAstra"
        _svc_display_name_ = "KarnAstra Security Service"
        _svc_description_  = "KarnAstra personal lock system — protects apps, files, and folders."

        def __init__(self, args):
            win32serviceutil.ServiceFramework.__init__(self, args)
            self._stop_event = win32event.CreateEvent(None, 0, 0, None)
            self._threads = []

        def SvcStop(self):
            log.info("KarnAstra service stopping...")
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            win32event.SetEvent(self._stop_event)
            file_guard.stop()
            folder_guard.stop()

        def SvcDoRun(self):
            servicemanager.LogMsg(
                servicemanager.EVENTLOG_INFORMATION_TYPE,
                servicemanager.PYS_SERVICE_STARTED,
                (self._svc_name_, "")
            )
            log.info("KarnAstra service started.")
            self._run()

        def _run(self):
            # Start system event listener
            evt_thread = threading.Thread(
                target=_listen_for_system_events, daemon=True, name="KA-SysEvents"
            )
            evt_thread.start()

            # Start all guards
            self._threads = _start_all_guards()

            # Keep service alive
            win32event.WaitForSingleObject(self._stop_event, win32event.INFINITE)
            log.info("KarnAstra service stopped.")


# ── Interactive / standalone run ──────────────────────────────────────────────

def run_interactive():
    """Run all guards in the current process (no Windows service required)."""
    print("[KarnAstra Daemon] Running in interactive mode.")
    log.info("KarnAstra daemon starting in interactive mode.")

    evt_thread = threading.Thread(
        target=_listen_for_system_events, daemon=True, name="KA-SysEvents"
    )
    evt_thread.start()

    threads = _start_all_guards()
    log.info("All guards started.")

    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        log.info("KarnAstra daemon stopped by user.")
        file_guard.stop()
        folder_guard.stop()
        print("\n[KarnAstra Daemon] Stopped.")


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    args = sys.argv[1:]

    if not args or args[0] == "run":
        run_interactive()
    elif sys.platform == "win32" and _service_available:
        if args[0] in ("install", "start", "stop", "remove", "restart", "debug"):
            win32serviceutil.HandleCommandLine(KarnAstraService)
        else:
            print(f"Unknown command: {args[0]}")
            print("Usage: daemon.py [install|start|stop|remove|run]")
    else:
        print("Windows service management requires pywin32.")
        print("Running in interactive mode instead.")
        run_interactive()
