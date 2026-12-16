"""
CyberPing - state checker.

Reads what Windows is ACTUALLY set to right now and compares it against the
stock Windows defaults. It changes nothing. Run it after RESTORE EVERYTHING
to prove the machine is back to normal, instead of taking the app's word.

One thing worth being clear about: RESTORE puts back whatever was there
before CyberPing ran. This checker compares against stock Windows instead.
So if something was already non-default before you ever opened CyberPing -
another booster, a driver, a setting you changed yourself - it shows up here
as CHECK even though CyberPing restored correctly. The report says which
value it found, so you can tell the difference.

    python check_state.py
"""

import json
import os
import subprocess
import sys

try:
    import winreg
except ImportError:
    winreg = None

CREATE_NO_WINDOW = 0x08000000
ABSENT = "__absent__"

HKLM = "HKLM"
HKCU = "HKCU"

results = []        # (status, area, text)
OK = "OK"
CHECK = "CHECK"
INFO = "INFO"


def add(status, area, text):
    results.append((status, area, text))


def run(cmd, timeout=25):
    try:
        proc = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                              timeout=timeout, creationflags=CREATE_NO_WINDOW)
        return proc.returncode == 0, (proc.stdout or "") + (proc.stderr or "")
    except Exception as exc:
        return False, str(exc)


def ps(script, timeout=60):
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", script],
            capture_output=True, text=True, timeout=timeout,
            creationflags=CREATE_NO_WINDOW)
        return proc.returncode == 0, (proc.stdout or "").strip()
    except Exception as exc:
        return False, str(exc)


def read_value(root_name, path, name):
    """Return the value, or ABSENT if the value does not exist."""
    root = winreg.HKEY_LOCAL_MACHINE if root_name == HKLM else winreg.HKEY_CURRENT_USER
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, name)
            return value
    except (FileNotFoundError, OSError):
        return ABSENT


def show(value):
    return "not set" if value is ABSENT or value == ABSENT else repr(value)


def check_value(area, label, root, path, name, defaults):
    """defaults: list of acceptable stock values (ABSENT means 'not set')."""
    value = read_value(root, path, name)
    normalised = value
    if isinstance(value, int):
        normalised = int(value)
    if isinstance(value, str) and value != ABSENT:
        normalised = value.strip()

    accepted = []
    for d in defaults:
        accepted.append(d.strip() if isinstance(d, str) and d != ABSENT else d)

    if normalised in accepted:
        add(OK, area, f"{label}: {show(value)}")
    else:
        expect = " or ".join("not set" if d == ABSENT else repr(d) for d in defaults)
        add(CHECK, area, f"{label}: {show(value)}   (Windows default: {expect})")


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------

TCPIP_IFACES = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"
MM_PROFILE = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"
MM_GAMES = MM_PROFILE + r"\Tasks\Games"


def check_nagle():
    area = "Nagle"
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
        add(CHECK, area, "could not read the network interface list")
        return

    leftovers = 0
    for guid in guids:
        path = f"{TCPIP_IFACES}\\{guid}"
        for name in ("TcpAckFrequency", "TCPNoDelay"):
            if read_value(HKLM, path, name) is not ABSENT:
                leftovers += 1
                add(CHECK, area, f"{name} still set on interface {guid[:8]}...  "
                                 f"(Windows default: not set)")
    if not leftovers:
        add(OK, area, f"no Nagle values left on any of the {len(guids)} interfaces")


def check_registry():
    check_value("Scheduler", "NetworkThrottlingIndex", HKLM, MM_PROFILE,
                "NetworkThrottlingIndex", [10, ABSENT])
    check_value("Scheduler", "SystemResponsiveness", HKLM, MM_PROFILE,
                "SystemResponsiveness", [20, ABSENT])
    check_value("Scheduler", "Games / Priority", HKLM, MM_GAMES,
                "Priority", [2, ABSENT])
    check_value("Scheduler", "Games / Scheduling Category", HKLM, MM_GAMES,
                "Scheduling Category", ["Medium", ABSENT])
    check_value("Scheduler", "Games / SFIO Priority", HKLM, MM_GAMES,
                "SFIO Priority", ["Normal", ABSENT])
    check_value("Scheduler", "Games / GPU Priority", HKLM, MM_GAMES,
                "GPU Priority", [8, ABSENT])

    check_value("Game DVR", "GameDVR_Enabled", HKCU,
                r"System\GameConfigStore", "GameDVR_Enabled", [1, ABSENT])

    check_value("Telemetry", "DiagTrack start type", HKLM,
                r"SYSTEM\CurrentControlSet\Services\DiagTrack", "Start",
                [2, 3])
    check_value("Telemetry", "dmwappushservice start type", HKLM,
                r"SYSTEM\CurrentControlSet\Services\dmwappushservice", "Start",
                [2, 3])
    check_value("Telemetry", "AllowTelemetry policy", HKLM,
                r"SOFTWARE\Policies\Microsoft\Windows\DataCollection",
                "AllowTelemetry", [ABSENT])

    check_value("SysMain", "SysMain start type", HKLM,
                r"SYSTEM\CurrentControlSet\Services\SysMain", "Start", [2, 3])

    check_value("Background apps", "GlobalUserDisabled", HKCU,
                r"Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications",
                "GlobalUserDisabled", [0, ABSENT])

    check_value("CPU throttling", "PowerThrottlingOff", HKLM,
                r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
                "PowerThrottlingOff", [0, ABSENT])

    check_value("Mouse", "MouseSpeed (acceleration)", HKCU,
                r"Control Panel\Mouse", "MouseSpeed", ["1"])
    check_value("Mouse", "MouseThreshold1", HKCU,
                r"Control Panel\Mouse", "MouseThreshold1", ["6"])
    check_value("Mouse", "MouseThreshold2", HKCU,
                r"Control Panel\Mouse", "MouseThreshold2", ["10"])

    check_value("Keyboard", "KeyboardDelay", HKCU,
                r"Control Panel\Keyboard", "KeyboardDelay", ["1"])
    check_value("Keyboard", "KeyboardSpeed", HKCU,
                r"Control Panel\Keyboard", "KeyboardSpeed", ["31"])
    check_value("Keyboard", "Filter Keys flags", HKCU,
                r"Control Panel\Accessibility\Keyboard Response", "Flags",
                ["126", ABSENT])

    check_value("Appearance", "MenuShowDelay", HKCU,
                r"Control Panel\Desktop", "MenuShowDelay", ["400"])
    check_value("Appearance", "VisualFXSetting", HKCU,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
                "VisualFXSetting", [0, ABSENT])

    for name in ("SoftLandingEnabled", "SubscribedContent-338389Enabled",
                 "SystemPaneSuggestionsEnabled"):
        check_value("Tips", name, HKCU,
                    r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
                    name, [1, ABSENT])

    check_value("Delivery Optimization", "DODownloadMode policy", HKLM,
                r"SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization",
                "DODownloadMode", [ABSENT])

    # Reported, not judged: Windows itself turns this on by default on some
    # machines and off on others, so a value of 2 is not proof of a leftover.
    value = read_value(HKLM, r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
                       "HwSchMode")
    add(INFO, "GPU scheduling",
        f"HwSchMode: {show(value)}   (2 = on, 1 = off; Windows sets this "
        f"itself on supported hardware)")


def check_firewall():
    area = "Firewall"
    ok, out = ps("$r = Get-NetFirewallRule -Group 'OW Server Picker' "
                 "-ErrorAction SilentlyContinue; "
                 "if ($r) { @($r).Count } else { 0 }")
    if not ok:
        add(CHECK, area, "could not read the firewall rules (run as administrator)")
        return
    try:
        count = int(out.splitlines()[-1].strip())
    except (ValueError, IndexError):
        count = 0
    if count:
        add(CHECK, area, f"{count} blocking rule(s) from the old server picker "
                         f"are STILL there - press RESTORE EVERYTHING")
    else:
        add(OK, area, "no blocking rules left from the old server picker")

    ok, out = ps("(Get-NetFirewallRule -Direction Outbound -Action Block "
                 "-Enabled True -ErrorAction SilentlyContinue | "
                 "Where-Object { $_.DisplayName -match 'Overwatch|Blizzard|OW ' }"
                 ").DisplayName -join '; '")
    if ok and out.strip():
        add(CHECK, area, f"other game-related block rules found: {out.strip()[:200]}")
    else:
        add(OK, area, "no other Overwatch/Blizzard block rules found")


def check_tcp():
    area = "TCP stack"
    ok, out = ps("$s = Get-NetTCPSetting -SettingName Internet; "
                 "'{0}|{1}|{2}|{3}' -f $s.CongestionProvider, $s.EcnCapability, "
                 "$s.Timestamps, $s.NonSackRttResiliency")
    if ok and "|" in out:
        cp, ecn, ts, rtt = (out.splitlines()[-1].split("|") + ["", "", "", ""])[:4]
        if cp.strip().upper() == "CTCP":
            add(CHECK, area, f"CongestionProvider: {cp.strip()}   "
                             f"(Windows default: CUBIC)")
        else:
            add(OK, area, f"CongestionProvider: {cp.strip()}")
        add(INFO, area, f"ECN: {ecn.strip()}   Timestamps: {ts.strip()}   "
                        f"RTT resiliency: {rtt.strip()}")
    else:
        add(CHECK, area, "could not read the TCP settings (run as administrator)")

    ok, out = ps("(Get-NetOffloadGlobalSetting).ReceiveSideScaling")
    if ok and out:
        add(INFO, area, f"Receive Side Scaling: {out.splitlines()[-1].strip()}")


def check_dns_mtu_nic():
    ok, out = ps("(Get-NetAdapter -Physical | Where-Object Status -eq 'Up')"
                 ".Name -join '|'")
    adapters = [a.strip() for a in out.split("|") if a.strip()] if ok else []
    if not adapters:
        add(CHECK, "Adapter", "no active network adapter found")
        return

    for name in adapters:
        ok, out = ps(f"$d = Get-DnsClientServerAddress -InterfaceAlias '{name}' "
                     f"-AddressFamily IPv4; $i = Get-NetIPInterface "
                     f"-InterfaceAlias '{name}' -AddressFamily IPv4; "
                     f"'{{0}}|{{1}}' -f ($d.ServerAddresses -join ','), $i.Dhcp")
        if ok and "|" in out:
            servers, dhcp = (out.splitlines()[-1].split("|") + ["", ""])[:2]
            if dhcp.strip().lower().startswith("enabled"):
                add(OK, "DNS", f"{name}: automatic (from the router) - "
                               f"{servers.strip() or 'none'}")
            else:
                add(CHECK, "DNS", f"{name}: fixed DNS {servers.strip()}   "
                                  f"(Windows default: automatic)")

        ok, out = ps(f"(Get-NetIPInterface -InterfaceAlias '{name}' "
                     f"-AddressFamily IPv4).NlMtu")
        if ok and out:
            try:
                mtu = int(out.splitlines()[-1].strip())
                if mtu == 1500:
                    add(OK, "MTU", f"{name}: 1500")
                else:
                    add(CHECK, "MTU", f"{name}: {mtu}   (Windows default: 1500)")
            except ValueError:
                pass

        for prop, default in (("Interrupt Moderation", "Enabled"),
                              ("Flow Control", None),
                              ("Energy-Efficient Ethernet", "Enabled")):
            ok, out = ps(f"(Get-NetAdapterAdvancedProperty -Name '{name}' "
                         f"-DisplayName '{prop}' -ErrorAction SilentlyContinue)"
                         f".DisplayValue")
            value = out.splitlines()[-1].strip() if ok and out.strip() else ""
            if not value:
                continue
            if value.lower() == "disabled" and default:
                add(CHECK, "Adapter",
                    f"{name} / {prop}: {value}   (Windows default: {default})")
            else:
                add(INFO, "Adapter", f"{name} / {prop}: {value}")

        ok, out = ps(f"(Get-NetAdapterPowerManagement -Name '{name}' "
                     f"-ErrorAction SilentlyContinue).AllowComputerToTurnOffDevice")
        value = out.splitlines()[-1].strip() if ok and out.strip() else ""
        if value:
            if value.lower() == "disabled":
                add(CHECK, "Adapter", f"{name} / power saving: Disabled   "
                                      f"(Windows default: Enabled)")
            else:
                add(OK, "Adapter", f"{name} / power saving: {value}")


def check_power_and_services():
    ok, out = ps("(Get-CimInstance -Namespace root\\cimv2\\power "
                 "-ClassName Win32_PowerPlan -Filter \"IsActive = true\").ElementName")
    plan = out.splitlines()[-1].strip() if ok and out.strip() else ""
    if plan:
        # Stock Windows runs Balanced. Anything else - High Performance,
        # Ultimate Performance, or a plan some other tool created - is not
        # the default, whatever it is called.
        stock = ("balanced", "متوازن", "équilibré", "ausgeglichen")
        if any(word in plan.lower() for word in stock):
            add(OK, "Power plan", plan)
        else:
            add(CHECK, "Power plan", f"{plan}   (Windows default: Balanced)")
    else:
        add(INFO, "Power plan", "could not read the active power plan")

    for svc in ("DiagTrack", "SysMain"):
        ok, out = ps(f"$s = Get-Service -Name {svc} -ErrorAction SilentlyContinue; "
                     f"if ($s) {{ '{{0}}|{{1}}' -f $s.Status, $s.StartType }} "
                     f"else {{ 'missing|missing' }}")
        if ok and "|" in out:
            status, start = (out.splitlines()[-1].split("|") + ["", ""])[:2]
            if start.strip().lower() == "disabled":
                add(CHECK, "Services", f"{svc}: {status.strip()} / {start.strip()} "
                                       f"  (still disabled)")
            else:
                add(OK, "Services", f"{svc}: {status.strip()} / {start.strip()}")


def check_backup_file():
    path = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                        "CyberPing", "backup.json")
    if not os.path.exists(path):
        add(OK, "CyberPing", "no backup file - the app has nothing applied")
        return
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        count = len(data.get("registry", {})) + len(data.get("nic", {}))
        add(CHECK, "CyberPing",
            f"backup file still exists with {count} saved value(s) - that means "
            f"CyberPing still thinks changes are applied. Press RESTORE "
            f"EVERYTHING.")
    except Exception:
        add(CHECK, "CyberPing", "a backup file exists but could not be read")


# --------------------------------------------------------------------------

def main():
    if winreg is None:
        print("This checker only runs on Windows.")
        return 1

    print()
    print("  CyberPing - checking what Windows is actually set to right now")
    print("  Nothing is changed by this. Reading...")
    print()

    for fn in (check_backup_file, check_nagle, check_registry, check_firewall,
               check_tcp, check_dns_mtu_nic, check_power_and_services):
        try:
            fn()
        except Exception as exc:
            add(CHECK, "Checker", f"{fn.__name__} failed: {exc}")

    width = 72
    last_area = None
    lines = []
    for status, area, text in results:
        if area != last_area:
            lines.append("")
            lines.append(f"  {area.upper()}")
            last_area = area
        tag = {"OK": "[ ok    ]", "CHECK": "[ CHECK ]", "INFO": "[ info  ]"}[status]
        lines.append(f"  {tag} {text}")

    changed = [r for r in results if r[0] == CHECK]
    lines.append("")
    lines.append("  " + "-" * width)
    if changed:
        lines.append(f"  {len(changed)} item(s) are NOT at the Windows default.")
        lines.append("  Each one is marked CHECK above with the default next to it.")
        lines.append("  If CyberPing set them, press RESTORE EVERYTHING and run")
        lines.append("  this again. If they were already like that before you ever")
        lines.append("  used CyberPing, that is your own older setting, not a leftover.")
    else:
        lines.append("  Everything checked matches stock Windows. Nothing left behind.")
    lines.append("  " + "-" * width)
    lines.append("")
    lines.append("  Note: GPU scheduling and CPU power throttling are only read by")
    lines.append("  Windows at startup, so restart the PC before trusting those two.")
    lines.append("")

    report = "\n".join(lines)
    print(report)

    try:
        out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "state_report.txt")
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(report)
        print(f"  Saved to: {out_path}")
        print()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
