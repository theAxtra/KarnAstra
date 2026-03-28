# KarnAstra

```
  ██╗  ██╗ █████╗ ██████╗ ███╗   ██╗ █████╗ ███████╗████████╗██████╗  █████╗
  ██║ ██╔╝██╔══██╗██╔══██╗████╗  ██║██╔══██╗██╔════╝╚══██╔══╝██╔══██╗██╔══██╗
  █████╔╝ ███████║██████╔╝██╔██╗ ██║███████║███████╗   ██║   ██████╔╝███████║
  ██╔═██╗ ██╔══██║██╔══██╗██║╚██╗██║██╔══██║╚════██║   ██║   ██╔══██╗██╔══██║
  ██║  ██╗██║  ██║██║  ██║██║ ╚████║██║  ██║███████║   ██║   ██║  ██║██║  ██║
  ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝╚═╝  ╚═╝╚══════╝   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═╝
```

**Personal Windows Security Tool — CLI, Offline, SHA-512 Protected**

---

## What is KarnAstra?

KarnAstra is a personal security tool for Windows that lets you lock applications, files, and folders behind SHA-512 password protection. It runs silently in the background as a Windows service. No internet. No cloud. Everything stored locally.

---

## Installation

### Requirements
- Windows 10 / 11
- Python 3.10 or higher
- Administrator privileges (for Windows service registration)

### Step 1 — Clone the repo

```cmd
git clone https://github.com/theAxtra/KarnAstra-v1.0.0.git
cd KarnAstra-v1.0.0
```

Or rename the folder after cloning for convenience:

```cmd
git clone https://github.com/theAxtra/KarnAstra-v1.0.0.git karnastra
cd karnastra
```

### Step 2 — Install dependencies

```cmd
pip install -r requirements.txt
```

### Step 3 — Register the command

```cmd
pip install -e .
```

This registers `Arise Karnastra` globally. You can now open any CMD window and type:

```cmd
Arise Karnastra
```

### Step 4 — Install and start the background service

```cmd
python karnastra\daemon.py install
python karnastra\daemon.py start
```

The service starts automatically on every boot from now on.

---

## Launch

Open any Windows Command Prompt and type:

```
Arise Karnastra
```

The logo appears and the main menu loads.

---

## Menu Options

### [1] Lock Apps
Lock any application by name. Once locked, KarnAstra intercepts every launch attempt and demands a password before allowing the app to open.

Example: Lock `Brave Browser`, `VS Code`, `WhatsApp`.

### [2] Lock Files and Folders
Lock a specific file or folder by name and full path. Path is mandatory to avoid conflicts with identically named assets in different locations.

- Locking a **folder** does not auto-lock its contents (Rule 9)
- Locking a **file** does not lock its parent folder (Rule 10)
- Drives are never locked under any circumstance (Rule 11)

### [3] View Locked Assets
Displays all locked assets in a formatted table, sorted alphabetically:

```
┌───────┬────────────────────────────┬──────────┬──────────────┬──────────────────────────────────────────────────┐
│ Sr.   │ Asset Name                 │ Type     │ Date Locked  │ Path                                             │
├───────┼────────────────────────────┼──────────┼──────────────┼──────────────────────────────────────────────────┤
│ 1     │ Brave Browser              │ App      │ 17-02-26     │ NA                                               │
│ 2     │ Image.png                  │ File     │ 01-01-26     │ C:\Users\John Doe\Downloads\Image.png            │
└───────┴────────────────────────────┴──────────┴──────────────┴──────────────────────────────────────────────────┘
```

### [4] Unlock Assets
Enter the asset name and its password. If correct, the asset is permanently unlocked and its hash is deleted from storage. If two assets share the same name, KarnAstra asks you to choose.

---

## Security Model

| Feature | Detail |
|---|---|
| Password storage | SHA-512 hash only — plaintext never stored or logged |
| Attempt limit | 4 attempts per session per asset |
| Cooldown | 15-minute lockout after 4 failed attempts |
| Cooldown persistence | Survives reboots — stored in vault.json |
| Admin bypass | None — even admins cannot bypass the gate |
| Deletion protection | Locked assets cannot be deleted without the password |

### Re-lock triggers
KarnAstra re-locks an asset when:
- The asset window is closed via the close button (X)
- The device is put to sleep
- The device is shut down, restarted, or hibernated
- The screen turns off due to inactivity

KarnAstra does **not** re-lock when:
- The asset is minimized
- The user switches to another application

---

## Data Storage

All data is stored in:

```
%APPDATA%\KarnAstra\vault.json
```

The directory is marked as **hidden** on Windows. It contains:
- Asset entries (name, path, date locked)
- SHA-512 hashes (no plaintext)
- Cooldown timestamps

Logs are stored in:

```
%APPDATA%\KarnAstra\logs\karnastra.log
```

---

## Service Management

```cmd
python karnastra\daemon.py install    # Register as Windows service
python karnastra\daemon.py start      # Start the service
python karnastra\daemon.py stop       # Stop the service
python karnastra\daemon.py remove     # Unregister the service
python karnastra\daemon.py run        # Run interactively (no service)
```

---

## Project Structure

```
KarnAstra/
├── karnastra/
│   ├── __init__.py
│   ├── cli.py                ← Main shell and menu
│   ├── vault.py              ← AppData storage layer
│   ├── password_manager.py   ← SHA-512, attempt gate, cooldown
│   ├── violation_handler.py  ← Access enforcement engine
│   ├── daemon.py             ← Windows service + guard supervisor
│   └── guards/
│       ├── __init__.py
│       ├── app_guard.py      ← Process launch interception
│       ├── file_guard.py     ← File access monitoring
│       └── folder_guard.py   ← Folder access monitoring
├── setup.py                  ← Registers 'Arise Karnastra' command
├── requirements.txt
└── README.md
```

---

## Repository

[https://github.com/theAxtra/KarnAstra-v1.0.0](https://github.com/theAxtra/KarnAstra-v1.0.0)

---

## License

MIT License — see `LICENSE` for details.
