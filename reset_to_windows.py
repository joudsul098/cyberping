"""
Put this PC back to stock Windows.

Not the same thing as the app's UNDO button. UNDO restores what was there
BEFORE CyberPing ran - so if another tool had already changed a setting,
UNDO correctly gives that other tool's value back, not Windows'.

This script ignores all of that history and simply sets every setting any
gaming booster normally touches to the value a fresh Windows install uses.
It skips whatever is already correct and prints what it changed.

Two modes:
  1  change everything that is not at the Windows value
  2  ask before each group

Run it as administrator.
"""

import os
import subprocess
import sys

try:
    import winreg
except ImportError:
    winreg = None

CREATE_NO_WINDOW = 0x08000000
BALANCED_GUID = "381b4222-f694-41f0-9685-ff5bb260df2e"
DELETE = "__delete__"

HKLM = "HKLM"
HKCU = "HKCU"

TCPIP_IFACES = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"
MM_PROFILE = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"
MM_GAMES = MM_PROFILE + r"\Tasks\Games"
CDM = r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager"

changed = []
skipped = []
_log = print


def _say(text):
    """Where output goes: the console when run on its own, the app's log
    window when the button inside CyberPing calls it."""
    _log(text)


# --------------------------------------------------------------------------
# plumbing
# --------------------------------------------------------------------------

def run(cmd, timeout=40):
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           timeout=timeout, creationflags=CREATE_NO_WINDOW)
        return p.returncode == 0, (p.stdout or "") + (p.stderr or "")
    except Exception as exc:
        return False, str(exc)


def ps(script, timeout=90):
    try:
        p = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", script],
            capture_output=True, text=True, timeout=timeout,
            creationflags=CREATE_NO_WINDOW)
        return p.returncode == 0, (p.stdout or "").strip()
    except Exception as exc:
        return False, str(exc)


def is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _root(name):
    return winreg.HKEY_LOCAL_MACHINE if name == HKLM else winreg.HKEY_CURRENT_USER


def read(root_name, path, name):
    try:
        with winreg.OpenKey(_root(root_name), path, 0, winreg.KEY_READ) as key:
            return winreg.QueryValueEx(key, name)[0]
    except (FileNotFoundError, OSError):
        return None


def set_value(root_name, path, name, value, kind="dword"):
    """Write the stock value, or delete it when stock means 'not there'.

    Returns True only when something actually had to change.
    """
    current = read(root_name, path, name)
    if value is DELETE:
        if current is None:
            return False
        try:
            with winreg.OpenKey(_root(root_name), path, 0,
                                winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, name)
            return True
        except OSError:
            return False

    if kind == "dword":
        if current is not None and int(current) == int(value):
            return False
        reg_type, data = winreg.REG_DWORD, int(value)
    else:
        if current is not None and str(current).strip() == str(value):
            return False
        reg_type, data = winreg.REG_SZ, str(value)
    try:
        with winreg.CreateKeyEx(_root(root_name), path, 0,
                                winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, reg_type, data)
        return True
    except OSError:
        return False


def note(text):
    changed.append(text)
    _say(f"    changed: {text}")


def adapters():
    ok, out = ps("(Get-NetAdapter -Physical | Where-Object Status -eq 'Up')"
                 ".Name -join '|'")
    return [a.strip() for a in out.split("|") if a.strip()] if ok else []


# --------------------------------------------------------------------------
# the stock values
# --------------------------------------------------------------------------
# (root, path, value name, stock value, kind) - DELETE means a fresh Windows
# does not have that value at all.

REGISTRY_DEFAULTS = [
    (HKLM, MM_PROFILE, "NetworkThrottlingIndex", 10, "dword"),
    (HKLM, MM_PROFILE, "SystemResponsiveness", 20, "dword"),
    (HKLM, MM_GAMES, "Priority", 2, "dword"),
    (HKLM, MM_GAMES, "GPU Priority", 8, "dword"),
    (HKLM, MM_GAMES, "Scheduling Category", "Medium", "sz"),
    (HKLM, MM_GAMES, "SFIO Priority", "Normal", "sz"),

    (HKLM, r"SYSTEM\CurrentControlSet\Services\DiagTrack", "Start", 2, "dword"),
    (HKLM, r"SYSTEM\CurrentControlSet\Services\dmwappushservice", "Start", 3, "dword"),
    (HKLM, r"SYSTEM\CurrentControlSet\Services\SysMain", "Start", 2, "dword"),
    (HKLM, r"SOFTWARE\Policies\Microsoft\Windows\DataCollection",
     "AllowTelemetry", DELETE, "dword"),

    (HKLM, r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
     "PowerThrottlingOff", DELETE, "dword"),
    (HKLM, r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
     "HwSchMode", DELETE, "dword"),
    (HKLM, r"SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization",
     "DODownloadMode", DELETE, "dword"),

    (HKCU, r"System\GameConfigStore", "GameDVR_Enabled", 1, "dword"),
    (HKCU, r"Software\Microsoft\Windows\CurrentVersion"
           r"\BackgroundAccessApplications", "GlobalUserDisabled", DELETE, "dword"),

    (HKCU, r"Control Panel\Mouse", "MouseSpeed", "1", "sz"),
    (HKCU, r"Control Panel\Mouse", "MouseThreshold1", "6", "sz"),
    (HKCU, r"Control Panel\Mouse", "MouseThreshold2", "10", "sz"),

    (HKCU, r"Control Panel\Keyboard", "KeyboardDelay", "1", "sz"),
    (HKCU, r"Control Panel\Keyboard", "KeyboardSpeed", "31", "sz"),
    (HKCU, r"Control Panel\Accessibility\Keyboard Response", "Flags", "126", "sz"),

    (HKCU, r"Control Panel\Desktop", "MenuShowDelay", "400", "sz"),
    (HKCU, r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
     "VisualFXSetting", DELETE, "dword"),

    (HKCU, CDM, "SoftLandingEnabled", 1, "dword"),
    (HKCU, CDM, "SubscribedContent-338389Enabled", 1, "dword"),
    (HKCU, CDM, "SystemPaneSuggestionsEnabled", 1, "dword"),
]


# --------------------------------------------------------------------------
# groups
# --------------------------------------------------------------------------

def group_nagle():
    """Nagle lives per network interface, so the whole list has to be walked."""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, TCPIP_IFACES) as root:
            guids, i = [], 0
            while True:
                try:
                    guids.append(winreg.EnumKey(root, i))
                except OSError:
                    break
                i += 1
    except OSError:
        _say("    could not read the interface list")
        return
    hits = 0
    for guid in guids:
        path = f"{TCPIP_IFACES}\\{guid}"
        for name in ("TcpAckFrequency", "TCPNoDelay"):
            if set_value(HKLM, path, name, DELETE):
                hits += 1
    if hits:
        note(f"removed {hits} Nagle value(s) from the network interfaces")


def group_registry():
    for root_name, path, name, value, kind in REGISTRY_DEFAULTS:
        if set_value(root_name, path, name, value, kind):
            shown = "removed" if value is DELETE else f"-> {value}"
            note(f"{name} {shown}")


def group_input_live():
    """Make the restored mouse and keyboard values apply without a logout."""
    try:
        import ctypes
        spi = ctypes.windll.user32.SystemParametersInfoW
        SPIF = 0x01 | 0x02
        values = (ctypes.c_int * 3)(6, 10, 1)       # Windows defaults
        spi(0x0004, 0, ctypes.byref(values), SPIF)  # SPI_SETMOUSE
        spi(0x0017, 1, None, SPIF)                  # keyboard delay
        spi(0x000B, 31, None, SPIF)                 # keyboard speed
        note("mouse and keyboard applied to this session")
    except Exception as exc:
        _say(f"    could not apply input settings: {exc}")


def group_services():
    for svc in ("DiagTrack", "SysMain"):
        path = rf"SYSTEM\CurrentControlSet\Services\{svc}"
        start = read(HKLM, path, "Start")
        if start is None or start == 4:
            continue
        ok, out = ps(f"(Get-Service -Name {svc} -ErrorAction SilentlyContinue)"
                     f".Status")
        if ok and out.strip().lower() == "running":
            continue
        if run(f"sc start {svc}")[0]:
            note(f"service {svc} started")


def group_adapter():
    names = adapters()
    if not names:
        _say("    no active network adapter")
        return
    for name in names:
        for prop in ("Interrupt Moderation", "Interrupt Moderation Rate",
                     "Energy-Efficient Ethernet", "Energy Efficient Ethernet",
                     "EEE", "Green Ethernet", "Advanced EEE", "Gigabit Lite",
                     "Flow Control"):
            ok, out = ps(f"(Get-NetAdapterAdvancedProperty -Name '{name}' "
                         f"-DisplayName '{prop}' -ErrorAction SilentlyContinue)"
                         f".DisplayValue")
            value = out.strip()
            if not ok or value.lower() != "disabled":
                continue
            target = "Rx & Tx Enabled" if prop == "Flow Control" else "Enabled"
            set_ok, _ = ps(f"Set-NetAdapterAdvancedProperty -Name '{name}' "
                           f"-DisplayName '{prop}' -DisplayValue '{target}' "
                           f"-NoRestart -ErrorAction SilentlyContinue")
            if set_ok:
                note(f"{name}: {prop} -> {target}")

        ok, out = ps(f"(Get-NetAdapterPowerManagement -Name '{name}' "
                     f"-ErrorAction SilentlyContinue)"
                     f".AllowComputerToTurnOffDevice")
        if ok and out.strip().lower() == "disabled":
            ps(f"Set-NetAdapterPowerManagement -Name '{name}' "
               f"-AllowComputerToTurnOffDevice Enabled "
               f"-ErrorAction SilentlyContinue")
            note(f"{name}: power saving allowed again")


def group_mtu():
    for name in adapters():
        ok, out = ps(f"(Get-NetIPInterface -InterfaceAlias '{name}' "
                     f"-AddressFamily IPv4).NlMtu")
        try:
            mtu = int(out.splitlines()[-1].strip())
        except (ValueError, IndexError):
            continue
        if mtu != 1500:
            run(f'netsh interface ipv4 set subinterface "{name}" '
                f'mtu=1500 store=persistent')
            note(f"{name}: MTU {mtu} -> 1500")


def group_dns():
    for name in adapters():
        ok, out = ps(f"(Get-NetIPInterface -InterfaceAlias '{name}' "
                     f"-AddressFamily IPv4).Dhcp")
        if ok and not out.strip().lower().startswith("enabled"):
            ps(f"Set-DnsClientServerAddress -InterfaceAlias '{name}' "
               f"-ResetServerAddresses -ErrorAction SilentlyContinue")
            note(f"{name}: DNS back to automatic")
    run("ipconfig /flushdns")


def group_power_plan():
    ok, out = ps("(Get-CimInstance -Namespace root\\cimv2\\power "
                 "-ClassName Win32_PowerPlan -Filter \"IsActive = true\")"
                 ".ElementName")
    plan = out.strip()
    stock = ("balanced", "متوازن")
    if plan and not any(w in plan.lower() for w in stock):
        if run(f"powercfg /setactive {BALANCED_GUID}")[0]:
            note(f"power plan '{plan}' -> Balanced")


def group_tcp():
    ok, out = ps("(Get-NetTCPSetting -SettingName Internet).CongestionProvider")
    provider = out.strip().upper()
    commands = [
        "netsh int tcp set supplemental template=internet congestionprovider=default",
        "netsh int tcp set global ecncapability=default",
        "netsh int tcp set global timestamps=default",
        "netsh int tcp set global nonsackrttresiliency=default",
        "netsh int tcp set global rss=default",
        "netsh int tcp set global autotuninglevel=normal",
    ]
    for cmd in commands:
        run(cmd)
    if provider and provider != "CUBIC":
        note(f"TCP congestion control {provider} -> Windows default")
    else:
        note("TCP settings set to Windows defaults")


def group_firewall():
    ok, out = ps("$r = Get-NetFirewallRule -Group 'OW Server Picker' "
                 "-ErrorAction SilentlyContinue; "
                 "if ($r) { $n = @($r).Count; $r | Remove-NetFirewallRule "
                 "-ErrorAction SilentlyContinue; $n } else { 0 }")
    try:
        count = int(out.splitlines()[-1].strip())
    except (ValueError, IndexError):
        count = 0
    if count:
        note(f"removed {count} leftover firewall rule(s)")


def group_backup_file():
    path = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                        "CyberPing", "backup.json")
    if os.path.exists(path):
        try:
            os.remove(path)
            note("cleared CyberPing's saved backup (it no longer matches)")
        except OSError:
            _say("    could not remove the backup file")


def reset_everything(log=print):
    """Run every group with no questions asked. Used by the button inside
    CyberPing; returns the list of things that actually changed."""
    global _log, changed, skipped
    _log, changed, skipped = log, [], []

    if not is_admin():
        log("Administrator rights are needed for this.")
        return []

    log("Putting this PC back to stock Windows...")
    for title, fn in GROUPS:
        log(f"{title}:")
        try:
            fn()
        except Exception as exc:
            log(f"    error: {exc}")

    if changed:
        log(f"{len(changed)} change(s) made. Restart the PC to finish.")
    else:
        log("Nothing needed changing - already at the Windows values.")
    return list(changed)


GROUPS = [
    ("Nagle values on the network interfaces", group_nagle),
    ("Windows settings (scheduler, telemetry, Game DVR, mouse, keyboard, "
     "appearance, tips)", group_registry),
    ("Apply mouse and keyboard to this session", group_input_live),
    ("Services", group_services),
    ("Network card settings", group_adapter),
    ("Packet size (MTU)", group_mtu),
    ("DNS", group_dns),
    ("Power plan", group_power_plan),
    ("TCP settings", group_tcp),
    ("Leftover firewall rules", group_firewall),
    ("CyberPing's own backup file", group_backup_file),
]


# --------------------------------------------------------------------------

def main():
    global _log
    _log = print
    if winreg is None:
        print("This only runs on Windows.")
        return 1
    if not is_admin():
        print("Run this as administrator: right-click the .bat file and")
        print("choose 'Run as administrator'.")
        return 1

    print()
    print("  Back to stock Windows")
    print("  Sets every setting a gaming booster normally touches to the")
    print("  value a fresh Windows uses. Anything already correct is left")
    print("  alone.")
    print()
    print("  1  change everything   (الكل بدون أسئلة)")
    print("  2  ask before each group   (اسألني عن كل مجموعة)")
    print()
    try:
        mode = input("  Choose 1 or 2: ").strip()
    except EOFError:
        mode = "2"
    ask_each = mode != "1"
    print()

    for title, fn in GROUPS:
        print(f"[ {title} ]")
        if ask_each:
            try:
                answer = input("  do this group? [y/n]: ").strip().lower()
            except EOFError:
                answer = "n"
            if answer not in ("y", "yes", "نعم", "ن"):
                skipped.append(title)
                print("  skipped\n")
                continue
        try:
            fn()
        except Exception as exc:
            print(f"    error: {exc}")
        print()

    print("  " + "-" * 68)
    if changed:
        print(f"  {len(changed)} change(s) made:")
        for line in changed:
            print(f"    - {line}")
    else:
        print("  Nothing needed changing - this PC was already at the Windows")
        print("  values for everything checked.")
    if skipped:
        print(f"  Skipped: {', '.join(skipped)}")
    print("  " + "-" * 68)
    print()
    print("  Restart the PC, then run فحص-الحالة.bat to confirm.")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
