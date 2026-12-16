"""
Make a Desktop and Start menu shortcut for the app.

Only ever points at a real .exe. When CyberPing is being run from the Python
source there is nothing sensible to point a shortcut at, so it does nothing
and says so.
"""

import os
import subprocess
import sys

CREATE_NO_WINDOW = 0x08000000
NAME = "CyberPing"


def _ps(script, timeout=25):
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", script],
            capture_output=True, text=True, timeout=timeout,
            creationflags=CREATE_NO_WINDOW)
        return proc.returncode == 0, (proc.stdout or "") + (proc.stderr or "")
    except Exception as exc:
        return False, str(exc)


def desktop_dir():
    for path in (os.path.join(os.environ.get("OneDrive", ""), "Desktop"),
                 os.path.join(os.path.expanduser("~"), "Desktop"),
                 os.path.join(os.environ.get("USERPROFILE", ""), "Desktop")):
        if path and os.path.isdir(path):
            return path
    return ""


def start_menu_dir():
    base = os.environ.get("APPDATA", "")
    if not base:
        return ""
    path = os.path.join(base, "Microsoft", "Windows", "Start Menu", "Programs")
    return path if os.path.isdir(path) else ""


def _make(link_path, target, icon):
    script = (
        f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut("
        f"'{link_path}'); "
        f"$s.TargetPath = '{target}'; "
        f"$s.WorkingDirectory = '{os.path.dirname(target)}'; "
        f"$s.IconLocation = '{icon}'; "
        f"$s.Description = 'CyberPing'; "
        f"$s.Save()")
    ok, _ = _ps(script)
    return ok


def create(target=None, log=print):
    """Put a shortcut on the Desktop and in the Start menu.

    Returns the list of shortcuts actually created.
    """
    if target is None:
        if not getattr(sys, "frozen", False):
            log("  Shortcuts are only made for the built .exe.")
            return []
        target = sys.executable
    target = os.path.abspath(target)
    if not os.path.exists(target):
        log(f"  Cannot make a shortcut: {target} is not there.")
        return []

    remove_broken()
    icon = target
    made = []
    for folder in (desktop_dir(), start_menu_dir()):
        if not folder:
            continue
        link = os.path.join(folder, f"{NAME}.lnk")
        if _make(link, target, icon):
            made.append(link)
            log(f"  Shortcut: {link}")
    if not made:
        log("  Could not make the shortcuts.")
    return made


def remove_broken(log=print):
    """Delete a CyberPing shortcut whose target no longer exists.

    A shortcut left pointing at a moved or deleted file makes Windows nag
    every time it is touched, so the stale one is cleared rather than left
    for the user to puzzle over. Old PingBoost shortcuts go the same way.
    """
    removed = []
    for folder in (desktop_dir(), start_menu_dir()):
        if not folder:
            continue
        for stem in (NAME, "PingBoost"):
            link = os.path.join(folder, f"{stem}.lnk")
            if not os.path.exists(link):
                continue
            ok, out = _ps(f"(New-Object -ComObject WScript.Shell)"
                          f".CreateShortcut('{link}').TargetPath")
            target = out.strip().splitlines()[-1] if ok and out.strip() else ""
            if target and os.path.exists(target):
                continue          # still points at something real
            try:
                os.remove(link)
                removed.append(link)
            except OSError:
                pass
    return removed


def exists():
    """True when a Desktop shortcut is already there."""
    folder = desktop_dir()
    return bool(folder) and os.path.exists(os.path.join(folder, f"{NAME}.lnk"))


if __name__ == "__main__":
    create(sys.argv[1] if len(sys.argv) > 1 else None)
