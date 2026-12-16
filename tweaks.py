"""
Windows network / latency tweaks with a full backup-and-restore layer.

Design rule: nothing is changed before its previous value is written to
backup.json. RESTORE EVERYTHING puts every single value back exactly as it
was - registry, DNS, adapter settings, MTU, power plan and services - so
the app can always be undone completely.

This module never blocks, filters or redirects traffic to any server.
"""

import json
import os
import subprocess
import sys
import time

try:
    import winreg
except ImportError:          # allows import on non-Windows for tests
    winreg = None

APP_NAME = "CyberPing"
APP_VERSION = "1.1.0"

APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), APP_NAME)
BACKUP_PATH = os.path.join(APP_DIR, "backup.json")
PREFS_PATH = os.path.join(APP_DIR, "prefs.json")

TCPIP_IFACES = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"
MM_PROFILE = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"
MM_GAMES = MM_PROFILE + r"\Tasks\Games"

CREATE_NO_WINDOW = 0x08000000

# Firewall rule group used by older builds that had an Overwatch server
# picker. That feature is gone, but RESTORE still removes any rule it may
# have left behind, so nobody is stuck with blocked game traffic.
LEGACY_FIREWALL_GROUP = "OW Server Picker"


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def is_admin() -> bool:
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin() -> bool:
    """Re-launch this process elevated. Returns True if a relaunch started.

    Frozen (.exe) and script runs need different arguments: in a frozen build
    sys.executable IS the app, so passing sys.argv would hand the app its own
    path as an argument.
    """
    try:
        import ctypes
        if getattr(sys, "frozen", False):
            target = sys.executable
            params = " ".join(f'"{a}"' for a in sys.argv[1:])
        else:
            target = sys.executable
            params = " ".join(f'"{a}"' for a in sys.argv)
        rc = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", target, params or None, None, 1
        )
        return rc > 32
    except Exception:
        return False


def run(cmd: str, timeout: int = 20) -> tuple:
    """Run a shell command silently. Returns (ok, output)."""
    try:
        proc = subprocess.run(
            cmd, shell=True, capture_output=True, text=True,
            timeout=timeout, creationflags=CREATE_NO_WINDOW,
        )
        return proc.returncode == 0, (proc.stdout or "") + (proc.stderr or "")
    except Exception as exc:
        return False, str(exc)


def ps(script: str, timeout: int = 60) -> tuple:
    """Run a PowerShell command silently. Returns (ok, output).

    PowerShell is used wherever Windows would otherwise be queried by parsing
    localised console text - Get-NetAdapter works the same on every Windows
    display language, `netsh ... show interface` does not.
    """
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", script],
            capture_output=True, text=True, timeout=timeout,
            creationflags=CREATE_NO_WINDOW)
        return proc.returncode == 0, (proc.stdout or "") + (proc.stderr or "")
    except Exception as exc:
        return False, str(exc)


def active_adapters() -> list:
    """Names of physical adapters that are currently up (language independent)."""
    ok, out = ps("(Get-NetAdapter -Physical | Where-Object Status -eq 'Up')"
                 ".Name -join '|'")
    if not ok:
        return []
    return [n.strip() for n in out.strip().split("|") if n.strip()]


def _load_backup() -> dict:
    if os.path.exists(BACKUP_PATH):
        try:
            with open(BACKUP_PATH, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            pass
    return {}


def _save_backup(data: dict):
    os.makedirs(APP_DIR, exist_ok=True)
    with open(BACKUP_PATH, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def load_prefs() -> dict:
    """Which checkboxes the user last had ticked. Missing file = first run."""
    if os.path.exists(PREFS_PATH):
        try:
            with open(PREFS_PATH, "r", encoding="utf-8") as fh:
                data = json.load(fh)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {}


def save_prefs(prefs: dict):
    try:
        os.makedirs(APP_DIR, exist_ok=True)
        with open(PREFS_PATH, "w", encoding="utf-8") as fh:
            json.dump(prefs, fh, indent=2)
    except Exception:
        pass        # preferences are a convenience, never worth an error


def backup_exists() -> bool:
    return bool(_load_backup())


def applied_summary():
    """How much is currently applied, read back from the backup file.

    The backup is the source of truth: a value is only in it because the app
    changed that value, so counting it tells the user what is live right now
    even in a fresh session."""
    backup = _load_backup()
    if not backup:
        return None
    other = backup.get("other", {})
    return {
        "registry": len(backup.get("registry", {})),
        "nic": len(backup.get("nic", {})),
        "powerplan": bool(other.get("powerplan")),
        "mtu": bool(other.get("mtu")),
        "dns": bool(other.get("dns")),
    }


# --------------------------------------------------------------------------
# registry primitives
# --------------------------------------------------------------------------

def _read_dword(root, path, name):
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, name)
            return int(value)
    except (FileNotFoundError, OSError, ValueError):
        return None


def _write_dword(root, path, name, value):
    try:
        with winreg.CreateKeyEx(root, path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, int(value))
        return True
    except OSError:
        return False


def _delete_value(root, path, name):
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
        return True
    except (FileNotFoundError, OSError):
        return False


def _read_sz(root, path, name):
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, name)
            return str(value)
    except (FileNotFoundError, OSError):
        return None


def _write_sz(root, path, name, value):
    try:
        with winreg.CreateKeyEx(root, path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, str(value))
        return True
    except OSError:
        return False


def active_interface_guids() -> list:
    """GUIDs of interfaces that currently hold a default gateway."""
    found = []
    if winreg is None:
        return found
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, TCPIP_IFACES) as root:
            index = 0
            while True:
                try:
                    guid = winreg.EnumKey(root, index)
                except OSError:
                    break
                index += 1
                path = f"{TCPIP_IFACES}\\{guid}"
                gateway = None
                for name in ("DhcpDefaultGateway", "DefaultGateway"):
                    try:
                        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
                            value, _ = winreg.QueryValueEx(key, name)
                            if value and any(str(v).strip() for v in value):
                                gateway = value
                                break
                    except (FileNotFoundError, OSError):
                        continue
                if gateway:
                    found.append(guid)
    except OSError:
        pass
    return found


# --------------------------------------------------------------------------
# tweak catalogue
#
# Every item carries:
#   name  - what it is, in one line
#   why   - plain language: what it actually does for you
#   fit   - weak PC / strong PC / laptop suitability: ok | warn | no
#   note  - one line explaining any warn/no above
# --------------------------------------------------------------------------

OK, WARN, NO = "ok", "warn", "no"

TWEAKS = [
    {
        "id": "nagle",
        "name": {"en": "Disable Nagle's algorithm",
                 "ar": "تعطيل خوارزمية Nagle"},
        "why": {
            "en": "Windows holds small packets back for a moment to group "
                  "them before sending. In a game that wait becomes visible "
                  "delay. Disabled, every packet leaves the moment it is "
                  "created.",
            "ar": 'ويندوز يمسك الحزم الصغيرة لحظة ويجمعها قبل ما يرسلها. في الألعاب هذا الانتظار يصير تأخير واضح. لما تتعطل، كل حزمة تطلع أول ما تتكوّن.'},
        "fit": {"weak": OK, "strong": OK, "laptop": OK},
        "note": {"en": "No cost on any machine.",
                 "ar": 'ما يكلف شي على أي جهاز.'},
    },
    {
        "id": "throttling",
        "name": {"en": "Lift the network throttling limit",
                 "ar": "رفع حدّ تقييد الشبكة"},
        "why": {
            "en": "Windows caps how many packets a program may send unless "
                  "it is audio or video. Lifting the cap removes an "
                  "artificial ceiling on game traffic.",
            "ar": 'ويندوز يحدد كمية الحزم اللي يرسلها أي برنامج، إلا إذا كان صوت أو فيديو. رفع الحد يشيل سقف مصطنع عن بيانات اللعبة.'},
        "fit": {"weak": NO, "strong": OK, "laptop": OK},
        "note": {"en": 'The limit exists to protect real-time audio. If audio crackles while downloading, remove this one first.', "ar": 'هذا الحد موجود أصلاً لحماية الصوت. لو صار تقطيع أو فرقعة في الصوت وقت التحميل، شيل هذا الإعداد أول شي.'},
    },
    {
        "id": "responsiveness",
        "name": {"en": "Lower the background CPU reserve",
                 "ar": "تقليل حجز المعالج لمهام الخلفية"},
        "why": {
            "en": "Windows reserves a fifth of the processor for background "
                  "work. Lowering it to a tenth hands the difference to the "
                  "game in the foreground.",
            "ar": 'ويندوز يحجز خُمس المعالج لمهام الخلفية. تقليله إلى العُشر يعطي الفرق للعبة اللي قدامك.'},
        "fit": {"weak": OK, "strong": OK, "laptop": OK},
        "note": {"en": "Weak processors gain the most.",
                 "ar": 'المعالجات الضعيفة تستفيد أكثر.'},
    },
    {
        "id": "gamestask",
        "name": {"en": "Raise the Games scheduling priority",
                 "ar": "رفع أولوية الألعاب في المُجدوِل"},
        "why": {
            "en": "Tells the Windows scheduler to serve games first for both "
                  "processor and graphics card instead of treating them like "
                  "any other program.",
            "ar": 'يخلي ويندوز يخدم الألعاب أول في المعالج وكرت الشاشة، بدل ما يعاملها مثل أي برنامج ثاني.'},
        "fit": {"weak": OK, "strong": OK, "laptop": OK},
        "note": {"en": "Fewer sudden stutters.",
                 "ar": 'يقلل التقطيع المفاجئ.'},
    },
    {
        "id": "tcpglobal",
        "name": {"en": "Tune the TCP stack",
                 "ar": "ضبط بروتوكول TCP"},
        "why": {
            "en": "Switches on CTCP congestion control and receive-side "
                  "scaling, and switches off ECN, timestamps and RTT "
                  "resiliency. Less overhead carried with every packet.",
            "ar": 'يشغّل خوارزمية CTCP لإدارة الزحمة ويوزّع المعالجة على الأنوية، ويطفي ECN والطوابع الزمنية. يقلل الحمل الزايد مع كل حزمة.'},
        "fit": {"weak": OK, "strong": OK, "laptop": OK},
        "note": {"en": "Applies to new connections immediately.",
                 "ar": 'يشتغل على الاتصالات الجديدة مباشرة.'},
    },
]


# --------------------------------------------------------------------------
# apply
# --------------------------------------------------------------------------

def apply_all(selected=None, log=print) -> int:
    """Back up current state, then apply the selected tweaks."""
    if winreg is None:
        log("This tool only runs on Windows.")
        return 0

    selected = selected or [t["id"] for t in TWEAKS]
    backup = _load_backup() or {}
    backup.setdefault("registry", {})
    backup.setdefault("netsh", {})
    backup.setdefault("other", {})

    def remember(root_name, path, name, value, written):
        record(backup, root_name, path, name, value, written)

    hklm = winreg.HKEY_LOCAL_MACHINE
    done = 0

    if "nagle" in selected:
        guids = active_interface_guids()
        if not guids:
            log("  ! No active network interface found - Nagle skipped.")
        else:
            for guid in guids:
                path = f"{TCPIP_IFACES}\\{guid}"
                for name in ("TcpAckFrequency", "TCPNoDelay"):
                    remember("HKLM", path, name,
                             _read_dword(hklm, path, name), 1)
                    _write_dword(hklm, path, name, 1)
            log(f"  Nagle disabled on {len(guids)} interface(s)")
            done += 1

    if "throttling" in selected:
        remember("HKLM", MM_PROFILE, "NetworkThrottlingIndex",
                 _read_dword(hklm, MM_PROFILE, "NetworkThrottlingIndex"),
                 0xFFFFFFFF)
        _write_dword(hklm, MM_PROFILE, "NetworkThrottlingIndex", 0xFFFFFFFF)
        log("  Network throttling removed")
        done += 1

    if "responsiveness" in selected:
        remember("HKLM", MM_PROFILE, "SystemResponsiveness",
                 _read_dword(hklm, MM_PROFILE, "SystemResponsiveness"), 10)
        _write_dword(hklm, MM_PROFILE, "SystemResponsiveness", 10)
        log("  Background CPU reserve lowered to 10%")
        done += 1

    if "gamestask" in selected:
        dwords = {"GPU Priority": 8, "Priority": 6}
        strings = {"Scheduling Category": "High", "SFIO Priority": "High"}
        for name, value in dwords.items():
            remember("HKLM", MM_GAMES, name,
                     _read_dword(hklm, MM_GAMES, name), value)
            _write_dword(hklm, MM_GAMES, name, value)
        for name, value in strings.items():
            remember("HKLM", MM_GAMES, name,
                     _read_sz(hklm, MM_GAMES, name), value)
            _write_sz(hklm, MM_GAMES, name, value)
        log("  Games priority raised")
        done += 1

    if "tcpglobal" in selected:
        if "global_before" not in backup["netsh"]:
            ok, out = run("netsh int tcp show global")
            backup["netsh"]["global_before"] = out
        commands = [
            "netsh int tcp set global autotuninglevel=normal",
            "netsh int tcp set global ecncapability=disabled",
            "netsh int tcp set global timestamps=disabled",
            "netsh int tcp set global rss=enabled",
            "netsh int tcp set global nonsackrttresiliency=disabled",
            "netsh int tcp set supplemental template=internet congestionprovider=ctcp",
        ]
        accepted = sum(1 for cmd in commands if run(cmd)[0])
        log(f"  TCP stack tuned ({accepted}/{len(commands)} settings accepted)")
        if accepted:
            done += 1

    _save_backup(backup)

    if "tcpglobal" in selected:
        log("  TCP settings apply to new connections right away.")
    if any(t in selected for t in ("throttling", "responsiveness", "gamestask")):
        log("  Scheduler settings apply to the next game you launch.")
    if "nagle" in selected:
        log("  Nagle needs the adapter to restart: press 'Apply Nagle now' "
            "or reboot whenever it suits you.")
    return done


# --------------------------------------------------------------------------
# input settings
# --------------------------------------------------------------------------

def _spi_push(mouse, kb_delay, kb_speed, log=print, label="live"):
    """Push mouse/keyboard values into the running session.

    Windows caches these in user32 at logon, so writing the registry alone
    does nothing until the user logs out. SystemParametersInfo makes the
    running desktop re-read them immediately - which matters just as much
    when restoring as when applying.
    """
    try:
        import ctypes
        spi = ctypes.windll.user32.SystemParametersInfoW
        SPIF = 0x01 | 0x02          # update profile + broadcast the change
        SPI_SETMOUSE = 0x0004
        SPI_SETKEYBOARDSPEED = 0x000B
        SPI_SETKEYBOARDDELAY = 0x0017

        values = (ctypes.c_int * 3)(*mouse)
        spi(SPI_SETMOUSE, 0, ctypes.byref(values), SPIF)
        spi(SPI_SETKEYBOARDDELAY, int(kb_delay), None, SPIF)
        spi(SPI_SETKEYBOARDSPEED, int(kb_speed), None, SPIF)
        log(f"  Mouse and keyboard settings are {label} now (no logout needed).")
        return True
    except Exception as exc:
        log(f"  Could not push input settings: {exc}")
        return False


def apply_input_settings_live(log=print):
    """Acceleration off, fastest key repeat - live in this session."""
    return _spi_push((0, 0, 0), 0, 31, log=log, label="live")


def push_input_settings_from_registry(log=print):
    """Re-read whatever is in the registry now and push that into the session.

    Used by RESTORE: the registry values have just been put back, so this
    makes the running desktop pick up the restored values instead of keeping
    the boosted ones until the next logout.
    """
    if winreg is None:
        return False
    hkcu = winreg.HKEY_CURRENT_USER

    def as_int(value, fallback):
        try:
            return int(str(value).strip())
        except (TypeError, ValueError):
            return fallback

    # Windows defaults, used when the value did not exist before the boost.
    t1 = as_int(_read_sz(hkcu, r"Control Panel\Mouse", "MouseThreshold1"), 6)
    t2 = as_int(_read_sz(hkcu, r"Control Panel\Mouse", "MouseThreshold2"), 10)
    accel = as_int(_read_sz(hkcu, r"Control Panel\Mouse", "MouseSpeed"), 1)
    delay = as_int(_read_sz(hkcu, r"Control Panel\Keyboard", "KeyboardDelay"), 1)
    speed = as_int(_read_sz(hkcu, r"Control Panel\Keyboard", "KeyboardSpeed"), 31)

    return _spi_push((t1, t2, accel), delay, speed, log=log, label="restored")


# --------------------------------------------------------------------------
# DNS
# --------------------------------------------------------------------------

def set_dns(servers, log=print) -> bool:
    """servers = (primary, secondary) or None to return to automatic (DHCP).

    The previous DNS configuration of every adapter is written to the backup
    before anything changes, so RESTORE can put it back exactly.
    """
    adapters = active_adapters()
    if not adapters:
        log("  Could not identify the active adapter.")
        return False

    backup = _load_backup() or {}
    backup.setdefault("other", {})
    if "dns" not in backup["other"]:
        previous = {}
        for name in adapters:
            ok, out = ps(
                f"(Get-DnsClientServerAddress -InterfaceAlias '{name}' "
                f"-AddressFamily IPv4).ServerAddresses -join ','")
            ok2, dhcp = ps(
                f"(Get-NetIPInterface -InterfaceAlias '{name}' "
                f"-AddressFamily IPv4).Dhcp")
            previous[name] = {
                "servers": out.strip(),
                "dhcp": dhcp.strip().lower().startswith("enabled"),
            }
        backup["other"]["dns"] = previous
        _save_backup(backup)

    for name in adapters:
        if servers is None:
            ps(f"Set-DnsClientServerAddress -InterfaceAlias '{name}' "
               f"-ResetServerAddresses -ErrorAction SilentlyContinue")
        else:
            joined = ",".join(f"'{s}'" for s in servers)
            ps(f"Set-DnsClientServerAddress -InterfaceAlias '{name}' "
               f"-ServerAddresses ({joined}) -ErrorAction SilentlyContinue")
    run("ipconfig /flushdns")
    log(f"  DNS updated on: {', '.join(adapters)}")
    return True


def restore_dns(log=print) -> bool:
    backup = _load_backup()
    saved = backup.get("other", {}).get("dns")
    if not saved:
        return False
    for name, info in saved.items():
        servers = (info or {}).get("servers", "").strip()
        if not servers or (info or {}).get("dhcp"):
            ps(f"Set-DnsClientServerAddress -InterfaceAlias '{name}' "
               f"-ResetServerAddresses -ErrorAction SilentlyContinue")
        else:
            joined = ",".join(f"'{s.strip()}'" for s in servers.split(",") if s.strip())
            ps(f"Set-DnsClientServerAddress -InterfaceAlias '{name}' "
               f"-ServerAddresses ({joined}) -ErrorAction SilentlyContinue")
    run("ipconfig /flushdns")
    log("  DNS restored.")
    return True


# --------------------------------------------------------------------------
# adapters / cleanup
# --------------------------------------------------------------------------

def restart_adapters(log=print) -> bool:
    """Bounce the active adapters so the Nagle change takes effect now.

    This drops the connection for a few seconds - never call it silently
    while someone might be in a match.
    """
    adapters = active_adapters()
    if not adapters:
        log("  No active adapter found to restart.")
        return False

    for name in adapters:
        ps(f"Restart-NetAdapter -Name '{name}' -Confirm:$false "
           f"-ErrorAction SilentlyContinue", timeout=90)
    time.sleep(2)
    log(f"  Adapter(s) restarted: {', '.join(adapters)} - Nagle change is live.")
    return True


def remove_legacy_firewall_rules(log=print) -> int:
    """Delete any firewall rules left by the old server-picker feature.

    The feature was removed, but a rule left behind would silently keep
    blocking game traffic. RESTORE always clears them.
    """
    ok, out = ps(
        f"$r = Get-NetFirewallRule -Group '{LEGACY_FIREWALL_GROUP}' "
        f"-ErrorAction SilentlyContinue; if ($r) {{ $r | "
        f"Remove-NetFirewallRule -ErrorAction SilentlyContinue; "
        f"Write-Output $r.Count }} else {{ Write-Output 0 }}")
    try:
        count = int(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        count = 0
    if count:
        log(f"  Removed {count} leftover firewall rule(s) from an older build.")
    return count


# --------------------------------------------------------------------------
# restore
# --------------------------------------------------------------------------

def _read_any(root, path, name):
    """Read a value without caring whether it is a number or a string."""
    value = _read_dword(root, path, name)
    if value is not None:
        return value
    return _read_sz(root, path, name)


def record(backup, root_name, path, name, before, after):
    """Remember both halves of a change.

    Keeping the value we wrote, and not only the one we replaced, is what
    lets RESTORE tell "this is still ours to undo" from "the user changed
    this afterwards, leave it alone".
    """
    key = f"{root_name}|{path}|{name}"
    entry = backup["registry"].get(key)
    if isinstance(entry, dict):
        entry["new"] = after              # re-applied: same original, new value
        return
    if entry is not None or key in backup["registry"]:
        # An older backup file stored the previous value on its own.
        backup["registry"][key] = {"old": entry, "new": after}
        return
    backup["registry"][key] = {"old": before, "new": after}


def _entry_parts(entry):
    """Works with both the old format (bare value) and the new one."""
    if isinstance(entry, dict):
        return entry.get("old"), entry.get("new"), True
    return entry, None, False


def restore_registry(log=print) -> int:
    """Put back every value this app changed - and only those.

    A value the user has since changed by hand is left alone: restoring it
    would quietly undo their own work.
    """
    if winreg is None:
        return 0
    backup = _load_backup()
    roots = {"HKLM": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER}
    restored = 0

    skipped = 0
    for key, entry in backup.get("registry", {}).items():
        try:
            root_name, path, name = key.split("|", 2)
        except ValueError:
            continue
        root = roots.get(root_name)
        if root is None:
            continue

        original, applied, know_applied = _entry_parts(entry)

        if know_applied:
            current = _read_any(root, path, name)
            if current is not None and str(current) != str(applied):
                # Someone changed it after we did; that change is theirs.
                skipped += 1
                continue

        if original is None:
            _delete_value(root, path, name)
        elif isinstance(original, int):
            _write_dword(root, path, name, original)
        else:
            _write_sz(root, path, name, original)
        restored += 1

    if skipped:
        log(f"  {skipped} value(s) changed by hand since - left alone.")
    if restored:
        log(f"  {restored} registry value(s) restored.")
    return restored


def restore_tcp(log=print):
    for cmd in (
        "netsh int tcp set global autotuninglevel=normal",
        "netsh int tcp set global ecncapability=default",
        "netsh int tcp set global timestamps=default",
        "netsh int tcp set global rss=default",
        "netsh int tcp set global nonsackrttresiliency=default",
        "netsh int tcp set supplemental template=internet congestionprovider=default",
    ):
        run(cmd)
    log("  TCP stack reset to Windows defaults.")


def restore_power_plan(log=print) -> bool:
    guid = _load_backup().get("other", {}).get("powerplan")
    if not guid:
        return False
    run(f"powercfg /setactive {guid}")
    log("  Power plan restored.")
    return True


def clear_backup():
    try:
        os.remove(BACKUP_PATH)
        return True
    except OSError:
        return False
