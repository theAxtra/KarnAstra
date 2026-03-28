"""
cli.py
KarnAstra — main interactive shell.
Launch with: Arise Karnastra
"""

import os
import sys
import getpass

from karnastra import vault
from karnastra.password_manager import hash_password, verify_password_for_unlock


# ── ANSI colour helpers ───────────────────────────────────────────────────────

R  = "\033[91m"   # red
Y  = "\033[93m"   # yellow
G  = "\033[92m"   # green
C  = "\033[96m"   # cyan
W  = "\033[97m"   # white
DIM = "\033[90m"  # dim grey
RESET = "\033[0m"


# ── Screen helpers ────────────────────────────────────────────────────────────

def clear():
    os.system("cls" if os.name == "nt" else "clear")


def pause():
    input(f"\n  {DIM}Press Enter to continue...{RESET}")


def divider(char="─", width=64, color=DIM):
    print(f"  {color}{char * width}{RESET}")


# ── ASCII Logo ────────────────────────────────────────────────────────────────

LOGO = f"""
{R}
  ██╗  ██╗ █████╗ ██████╗ ███╗   ██╗ █████╗ ███████╗████████╗██████╗  █████╗
  ██║ ██╔╝██╔══██╗██╔══██╗████╗  ██║██╔══██╗██╔════╝╚══██╔══╝██╔══██╗██╔══██╗
  █████╔╝ ███████║██████╔╝██╔██╗ ██║███████║███████╗   ██║   ██████╔╝███████║
  ██╔═██╗ ██╔══██║██╔══██╗██║╚██╗██║██╔══██║╚════██║   ██║   ██╔══██╗██╔══██║
  ██║  ██╗██║  ██║██║  ██║██║ ╚████║██║  ██║███████║   ██║   ██║  ██║██║  ██║
  ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝╚═╝  ╚═╝╚══════╝   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═╝
{RESET}
  {DIM}Personal Security Tool  •  Windows  •  Offline  •  SHA-512 Protected{RESET}
"""

def print_logo():
    print(LOGO)


# ── Main Menu ─────────────────────────────────────────────────────────────────

def main_menu():
    clear()
    print_logo()
    divider("═")
    print(f"\n  {W}Choose an option:{RESET}\n")
    print(f"  {Y}[1]{RESET}  Lock Apps")
    print(f"  {Y}[2]{RESET}  Lock Files and Folders")
    print(f"  {Y}[3]{RESET}  View Locked Assets")
    print(f"  {Y}[4]{RESET}  Unlock Assets")
    print(f"  {Y}[0]{RESET}  Exit KarnAstra\n")
    divider()
    choice = input(f"  {C}> {RESET}").strip()
    return choice


# ── Option 1: Lock Apps ───────────────────────────────────────────────────────

def lock_apps():
    clear()
    print_logo()
    divider("═")
    print(f"\n  {W}LOCK APPS{RESET}")
    divider()
    print(f"\n  Enter the application name to lock.")
    print(f"  {DIM}(e.g. Brave Browser, VS Code, WhatsApp){RESET}\n")
    name = input(f"  {C}App Name:{RESET} ").strip()
    if not name:
        print(f"\n  {R}No name entered. Returning to menu.{RESET}")
        pause()
        return

    print(f"\n  Set a password for {Y}{name}{RESET}.")
    print(f"  {DIM}(Password will be converted to SHA-512 hash — never stored in plaintext){RESET}\n")
    try:
        pw = getpass.getpass(f"  Enter Password: ")
        pw2 = getpass.getpass(f"  Confirm Password: ")
    except (KeyboardInterrupt, EOFError):
        print(f"\n  {R}Cancelled.{RESET}")
        pause()
        return

    if pw != pw2:
        print(f"\n  {R}Passwords do not match. Try again.{RESET}")
        pause()
        return

    if not pw:
        print(f"\n  {R}Password cannot be empty.{RESET}")
        pause()
        return

    vault.add_app(name, hash_password(pw))
    clear()
    print_logo()
    divider("═")
    print(f"\n  {G}App Locked Successfully!{RESET}")
    print(f"\n  {Y}{name}{RESET} is now protected by KarnAstra.")
    print(f"  {DIM}SHA-512 hash stored. Plaintext discarded.{RESET}\n")
    divider()
    pause()


# ── Option 2: Lock Files and Folders ─────────────────────────────────────────

def lock_files_folders():
    clear()
    print_logo()
    divider("═")
    print(f"\n  {W}LOCK FILES AND FOLDERS{RESET}")
    divider()
    print(f"\n  {Y}[1]{RESET}  Lock a File")
    print(f"  {Y}[2]{RESET}  Lock a Folder\n")
    sub = input(f"  {C}> {RESET}").strip()
    if sub not in ("1", "2"):
        print(f"\n  {R}Invalid option.{RESET}")
        pause()
        return

    is_file = (sub == "1")
    kind = "File" if is_file else "Folder"

    clear()
    print_logo()
    divider("═")
    print(f"\n  {W}LOCK {kind.upper()}{RESET}")
    divider()

    name = input(f"\n  {kind} Name: ").strip()
    if not name:
        print(f"\n  {R}No name entered.{RESET}")
        pause()
        return

    print(f"\n  {DIM}Specifying the full path is compulsory to avoid name conflicts.{RESET}")
    path = input(f"  Full Path (e.g. C:\\Users\\You\\{kind}): ").strip()
    if not path:
        print(f"\n  {R}Path cannot be empty.{RESET}")
        pause()
        return

    print(f"\n  Set a password for {Y}{name}{RESET}.")
    print(f"  {DIM}(Password will be converted to SHA-512 hash — never stored in plaintext){RESET}\n")
    try:
        pw = getpass.getpass(f"  Enter Password: ")
        pw2 = getpass.getpass(f"  Confirm Password: ")
    except (KeyboardInterrupt, EOFError):
        print(f"\n  {R}Cancelled.{RESET}")
        pause()
        return

    if pw != pw2:
        print(f"\n  {R}Passwords do not match.{RESET}")
        pause()
        return
    if not pw:
        print(f"\n  {R}Password cannot be empty.{RESET}")
        pause()
        return

    h = hash_password(pw)
    if is_file:
        vault.add_file(name, path, h)
    else:
        vault.add_folder(name, path, h)

    clear()
    print_logo()
    divider("═")
    print(f"\n  {G}{kind} Locked Successfully!{RESET}")
    print(f"\n  {Y}{name}{RESET}")
    print(f"  {DIM}Path: {path}{RESET}")
    print(f"  {DIM}SHA-512 hash stored. Plaintext discarded.{RESET}\n")
    divider()
    pause()


# ── Option 3: View Locked Assets ──────────────────────────────────────────────

def view_locked_assets():
    clear()
    print_logo()
    divider("═")
    print(f"\n  {W}LOCKED ASSETS{RESET}\n")

    assets = vault.get_all_assets()
    if not assets:
        print(f"  {DIM}No locked assets found.{RESET}\n")
        divider()
        pause()
        return

    # Column widths
    W_SR   = 6
    W_NAME = 26
    W_TYPE = 8
    W_DATE = 12
    W_PATH = 44

    def row(sr, name, typ, date, path):
        sr_s   = str(sr).ljust(W_SR)
        name_s = name[:W_NAME].ljust(W_NAME)
        type_s = typ[:W_TYPE].ljust(W_TYPE)
        date_s = date[:W_DATE].ljust(W_DATE)
        path_s = path[:W_PATH].ljust(W_PATH)
        return f"  │ {sr_s}│ {name_s}│ {type_s}│ {date_s}│ {path_s}│"

    border_top    = f"  ┌{'─'*(W_SR+2)}┬{'─'*(W_NAME+2)}┬{'─'*(W_TYPE+2)}┬{'─'*(W_DATE+2)}┬{'─'*(W_PATH+2)}┐"
    border_head   = f"  ├{'─'*(W_SR+2)}┼{'─'*(W_NAME+2)}┼{'─'*(W_TYPE+2)}┼{'─'*(W_DATE+2)}┼{'─'*(W_PATH+2)}┤"
    border_bottom = f"  └{'─'*(W_SR+2)}┴{'─'*(W_NAME+2)}┴{'─'*(W_TYPE+2)}┴{'─'*(W_DATE+2)}┴{'─'*(W_PATH+2)}┘"

    print(f"{DIM}{border_top}{RESET}")
    print(f"{Y}{row('Sr.','Asset Name','Type','Date Locked','Path')}{RESET}")
    print(f"{DIM}{border_head}{RESET}")

    for i, asset in enumerate(assets, 1):
        line = row(i, asset["display_name"], asset["type"], asset["locked_at"], asset["path"])
        color = W if i % 2 == 0 else C
        print(f"{color}{line}{RESET}")

    print(f"{DIM}{border_bottom}{RESET}")
    print(f"\n  {DIM}Total: {len(assets)} asset(s) locked.{RESET}\n")
    divider()
    pause()


# ── Option 4: Unlock Assets ───────────────────────────────────────────────────

def unlock_assets():
    clear()
    print_logo()
    divider("═")
    print(f"\n  {W}UNLOCK ASSETS{RESET}")
    divider()

    name = input(f"\n  Enter Asset Name: ").strip()
    if not name:
        print(f"\n  {R}No name entered.{RESET}")
        pause()
        return

    matches = vault.find_assets_by_name(name)
    if not matches:
        print(f"\n  {R}No locked asset found with name '{name}'.{RESET}")
        pause()
        return

    # If multiple assets share the same name, ask user to disambiguate
    if len(matches) > 1:
        print(f"\n  {Y}Multiple assets found with that name. Choose which to unlock:{RESET}\n")
        for i, m in enumerate(matches, 1):
            path_display = m["path"] if m["path"] != "NA" else "(App — no path)"
            print(f"  {Y}[{i}]{RESET}  {m['display_name']}  {DIM}({m['type']}) — {path_display}{RESET}")
        print()
        try:
            idx = int(input(f"  {C}Enter number: {RESET}").strip()) - 1
            if idx < 0 or idx >= len(matches):
                raise ValueError
        except (ValueError, KeyboardInterrupt):
            print(f"\n  {R}Invalid selection.{RESET}")
            pause()
            return
        target = matches[idx]
    else:
        target = matches[0]

    print(f"\n  Unlocking: {Y}{target['display_name']}{RESET}  {DIM}({target['type']}){RESET}\n")
    granted = verify_password_for_unlock(target["category"], target["key"], target["display_name"])

    if granted:
        vault.remove_asset(target["category"], target["key"])
        clear()
        print_logo()
        divider("═")
        print(f"\n  {G}Asset Unlocked Permanently.{RESET}")
        print(f"\n  {Y}{target['display_name']}{RESET} has been removed from KarnAstra.")
        print(f"  {DIM}Hash deleted. Asset is now fully accessible.{RESET}\n")
        divider()
    else:
        print(f"\n  {R}Incorrect password. Asset remains locked.{RESET}")

    pause()


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    try:
        while True:
            choice = main_menu()
            if choice == "1":
                lock_apps()
            elif choice == "2":
                lock_files_folders()
            elif choice == "3":
                view_locked_assets()
            elif choice == "4":
                unlock_assets()
            elif choice == "0":
                clear()
                print_logo()
                print(f"  {DIM}KarnAstra deactivated. Stay protected.{RESET}\n")
                sys.exit(0)
            else:
                pass  # Invalid input — loop silently
    except KeyboardInterrupt:
        clear()
        print_logo()
        print(f"  {DIM}KarnAstra deactivated.{RESET}\n")
        sys.exit(0)


if __name__ == "__main__":
    main()
