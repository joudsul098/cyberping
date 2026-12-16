"""
Check whether a newer build exists, and say so. Nothing is downloaded or
replaced here.

The app reads one small file over HTTPS that holds the latest version
number and a link. If that number is higher than this build's, the window
shows a line offering to open the download page in the browser. The user
decides from there.

Deliberately not a self-updating executable: a program that downloads and
overwrites its own .exe is the exact behaviour antivirus software treats as
suspicious, and it would put an unsigned binary on someone else's machine
without them choosing to.

The file it reads looks like this:

    {"version": "1.2.0",
     "url": "https://github.com/<user>/cyberping/releases/latest",
     "notes": "ما الجديد في هذه النسخة"}
"""

import json
import re
import threading
import urllib.request

# Where the version file lives. Changing these two lines is all it takes to
# move the hosting somewhere else.
VERSION_URL = ("https://raw.githubusercontent.com/joodaljufer-dot/"
               "cyberping/main/version.json")
FALLBACK_PAGE = "https://github.com/joodaljufer-dot/cyberping"

TIMEOUT = 6          # seconds; a slow or missing host must not delay startup


def _parse(version):
    """'1.2.0' -> (1, 2, 0). Anything unparsable sorts lowest."""
    parts = re.findall(r"\d+", str(version))[:4]
    return tuple(int(p) for p in parts) if parts else (0,)


def is_newer(remote, current):
    return _parse(remote) > _parse(current)


def fetch(url=None):
    """Read the version file. Returns the parsed dict, or None on any
    failure - offline, no host yet, bad JSON. A failed check is never worth
    bothering the user about."""
    try:
        request = urllib.request.Request(
            url or VERSION_URL,
            headers={"User-Agent": "CyberPing", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            if response.status != 200:
                return None
            data = json.loads(response.read(64 * 1024).decode("utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def check(current_version, url=None):
    """Return (version, link, notes) when a newer build exists, else None."""
    data = fetch(url)
    if not data:
        return None
    remote = str(data.get("version", "")).strip()
    if not remote or not is_newer(remote, current_version):
        return None
    link = str(data.get("url") or FALLBACK_PAGE)
    if not link.startswith("https://"):
        link = FALLBACK_PAGE          # never follow a plain-http link
    return remote, link, str(data.get("notes") or "")


def check_async(current_version, callback):
    """Run the check off the main thread and hand the result to callback."""
    def worker():
        try:
            callback(check(current_version))
        except Exception:
            pass
    threading.Thread(target=worker, daemon=True).start()


def open_page(link):
    """Open the download page in the default browser."""
    import webbrowser
    if str(link).startswith("https://"):
        webbrowser.open(link)
        return True
    return False
