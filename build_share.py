"""
Build CyberPing.exe and wrap it in a zip ready to send to someone.

All of the work lives here rather than in the .bat file: batch scripts break
on long commands, line continuations and non-English file names, and the
failure messages they produce ("'Building' is not recognized") point nowhere
near the real cause. Python does the same job and says what actually failed.

Result: CyberPing.zip on the Desktop, holding the .exe and the readme.
"""

import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "dist", "CyberPing.exe")
SHARE = os.path.join(HERE, "share")



def step(number, total, text):
    print()
    print(f"[{number}/{total}] {text}")
    print("-" * 60)


def run(args, what):
    print(f"      {' '.join(args[1:4])} ...")
    result = subprocess.run(args)
    if result.returncode != 0:
        print()
        print(f"  FAILED: {what}")
        return False
    return True


def desktop_path():
    """Where the user's Desktop actually is - OneDrive moves it."""
    candidates = [
        os.path.join(os.path.expanduser("~"), "Desktop"),
        os.path.join(os.environ.get("OneDrive", ""), "Desktop"),
        os.path.join(os.environ.get("USERPROFILE", ""), "Desktop"),
    ]
    for path in candidates:
        if path and os.path.isdir(path):
            return path
    return HERE


def main():
    os.chdir(HERE)
    print()
    print("  Building CyberPing")
    print(f"  Python: {sys.version.split()[0]}")

    step(1, 4, "Installing what is needed")
    if not run([sys.executable, "-m", "pip", "install", "--upgrade",
                "-r", "requirements.txt", "pyinstaller"],
               "pip could not install the requirements"):
        return 1

    step(2, 4, "Building the app (this takes a minute)")
    if not run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                "CyberPing.spec"], "PyInstaller could not build the app"):
        return 1

    if not os.path.exists(DIST):
        print()
        print(f"  FAILED: the build finished but {DIST} is not there.")
        return 1

    step(3, 4, "Collecting the files")
    if os.path.isdir(SHARE):
        shutil.rmtree(SHARE, ignore_errors=True)
    os.makedirs(SHARE, exist_ok=True)
    shutil.copy2(DIST, os.path.join(SHARE, "CyberPing.exe"))
    print("      CyberPing.exe")

    step(4, 4, "Zipping")
    target = os.path.join(desktop_path(), "CyberPing.zip")
    try:
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
            for name in sorted(os.listdir(SHARE)):
                zf.write(os.path.join(SHARE, name), name)
    except Exception as exc:
        print()
        print(f"  FAILED: could not write the zip - {exc}")
        return 1

    size = os.path.getsize(target) / (1024 * 1024)
    print()
    print("  " + "=" * 58)
    print("  Done. Send this one file:")
    print(f"    {target}")
    print(f"    ({size:.1f} MB)")
    print("  " + "=" * 58)
    print()
    print("  The person opening it does not need Python or anything else.")
    print("  Windows shows a warning the first time: More info, Run anyway.")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
