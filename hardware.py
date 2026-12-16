"""
Read what this PC actually is, and decide what suits it.

Three of the settings are only a good idea on some hardware:

  * SysMain genuinely helps a PC that boots from a hard drive, or one with
    little memory. Switching it off there makes things worse, not better.
  * Hardware GPU scheduling needs a reasonably modern graphics card. On an
    older one Windows ignores it, and on a few it causes stutter.
  * Turning off interrupt moderation trades processor time for less delay,
    which is a bad trade on a weak processor or on battery.

Rather than ask the user to judge that, this module looks it up: processor,
memory, graphics card, laptop or desktop, and whether the system drive is an
SSD. Everything is wrapped so that a machine which refuses to answer simply
falls back to safe assumptions instead of failing.
"""

import re
import subprocess

CREATE_NO_WINDOW = 0x08000000

_cache = None

# Graphics cards from roughly 2019 on. Matched loosely: the point is only to
# tell "modern enough for GPU scheduling" from "older than that".
# Separate question from "modern": is there a real graphics card at all?
# Integrated graphics can be new enough for GPU scheduling and still be a
# weak machine, so the two must not be judged by the same test.
_DISCRETE_GPU = re.compile(
    r"(rtx\s*\d{3,4})"
    r"|(gtx\s*\d{3,4})"
    r"|(radeon\s*rx)"
    r"|(\brx\s*\d{3,4})"
    r"|(arc\s*a\d{3})"
    r"|(quadro)|(\btitan\b)",
    re.IGNORECASE)

_MODERN_GPU = re.compile(
    r"(rtx\s*[2-9]\d{3})"                 # RTX 2000 and up
    r"|(gtx\s*16\d{2})"                   # GTX 1650/1660
    r"|(gtx\s*10\d{2})"                   # GTX 1000 series
    r"|(rx\s*[5-9]\d{3})"                 # RX 5000 and up
    r"|(radeon\s*(vii|rx\s*6|rx\s*7))"
    r"|(arc\s*a\d{3})"                    # Intel Arc
    r"|(iris\s*xe)",
    re.IGNORECASE)


def _ps(script, timeout=25):
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", script],
            capture_output=True, text=True, timeout=timeout,
            creationflags=CREATE_NO_WINDOW)
        return (proc.stdout or "").strip() if proc.returncode == 0 else ""
    except Exception:
        return ""


def _first_line(text):
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return ""


def detect(force=False):
    """Return what this PC is. Safe to call from a background thread."""
    global _cache
    if _cache is not None and not force:
        return _cache

    info = {
        "cpu": "",
        "cores": 0,
        "ram_gb": 0,
        "gpu": "",
        "gpu_modern": True,      # assume yes; only proven otherwise downgrades
        "gpu_discrete": True,    # same: assume yes until a name says otherwise
        "laptop": False,
        "ssd": True,             # assume yes; an HDD is the exception now
        "tier": "strong",
        "ok": False,             # did anything actually answer?
    }

    cpu = _first_line(_ps("(Get-CimInstance Win32_Processor).Name"))
    if cpu:
        info["cpu"] = re.sub(r"\s+", " ", cpu).replace("(R)", "").replace(
            "(TM)", "").replace("CPU ", "").strip()
        info["ok"] = True

    cores = _first_line(_ps("(Get-CimInstance Win32_Processor)"
                            ".NumberOfLogicalProcessors"))
    try:
        info["cores"] = int(cores)
    except ValueError:
        pass

    ram = _first_line(_ps("[math]::Round((Get-CimInstance "
                          "Win32_ComputerSystem).TotalPhysicalMemory/1GB)"))
    try:
        info["ram_gb"] = int(float(ram))
    except ValueError:
        pass

    gpu = _ps("(Get-CimInstance Win32_VideoController | Where-Object "
              "{ $_.AdapterRAM -ne $null -or $_.Name }).Name -join '|'")
    names = [g.strip() for g in gpu.split("|") if g.strip()]
    # A laptop lists the built-in graphics too; the discrete card is the one
    # that decides, so prefer a name that looks like one.
    best = ""
    for name in names:
        if _MODERN_GPU.search(name):
            best = name
            break
    info["gpu"] = re.sub(r"\s+", " ", best or (names[0] if names else ""))
    if info["gpu"]:
        info["gpu_modern"] = bool(_MODERN_GPU.search(info["gpu"]))
        info["gpu_discrete"] = bool(_DISCRETE_GPU.search(info["gpu"]))
        info["ok"] = True

    # Laptop: a battery is the reliable sign; chassis type is the backup.
    battery = _first_line(_ps("@(Get-CimInstance Win32_Battery).Count"))
    if battery.isdigit() and int(battery) > 0:
        info["laptop"] = True
    else:
        chassis = _ps("(Get-CimInstance Win32_SystemEnclosure).ChassisTypes "
                      "-join ','")
        laptop_codes = {"8", "9", "10", "11", "12", "14", "18", "21", "30",
                        "31", "32"}
        if any(code.strip() in laptop_codes for code in chassis.split(",")):
            info["laptop"] = True

    media = _ps("(Get-PhysicalDisk | Where-Object DeviceId -eq "
                "(Get-Partition -DriveLetter $env:SystemDrive[0] | "
                "Get-Disk).Number).MediaType")
    media = _first_line(media).lower()
    if media:
        info["ssd"] = "hdd" not in media        # SSD, NVMe or Unspecified
    else:
        # Older Windows has no MediaType; fall back to the rotation rate.
        spin = _first_line(_ps("(Get-PhysicalDisk).SpindleSpeed -join ','"))
        if spin and spin.split(",")[0].strip() not in ("0", ""):
            info["ssd"] = False

    info["tier"] = _tier(info)
    _cache = info
    return info


def _tier(info):
    """weak or strong - a rough call, used only to pick safe defaults."""
    score = 0
    if info["cores"] >= 12:
        score += 2
    elif info["cores"] >= 8:
        score += 1
    elif info["cores"] and info["cores"] <= 4:
        score -= 1

    if info["ram_gb"] >= 16:
        score += 1
    elif info["ram_gb"] and info["ram_gb"] <= 8:
        score -= 1

    # A real graphics card counts for strength; integrated graphics counts
    # against it, however new it is.
    if info.get("gpu_discrete"):
        score += 1 if info["gpu_modern"] else 0
    else:
        score -= 1

    if not info["ssd"]:
        score -= 1

    return "weak" if score <= 0 else "strong"


# --------------------------------------------------------------------------
# which settings suit this machine
# --------------------------------------------------------------------------
# Only the items whose answer depends on the hardware are listed. Everything
# not named here falls back to the item's own weak/strong/laptop labels.

HARDWARE_RULES = {
    # Switching SysMain off hurts a hard drive or a low-memory PC.
    "sysmain": lambda hw: hw["ssd"] and hw["ram_gb"] > 8,
    # GPU scheduling needs a card that supports it.
    "hags": lambda hw: hw["gpu_modern"],
    # Costs processor time: a bad trade on a weak CPU or on battery.
    "interruptmod": lambda hw: hw["tier"] == "strong" and not hw["laptop"],
}


def suits(item_id, hw):
    """True / False if the hardware decides this one, otherwise None."""
    rule = HARDWARE_RULES.get(item_id)
    if rule is None or not hw.get("ok"):
        return None
    try:
        return bool(rule(hw))
    except Exception:
        return None


def summary(hw, arabic=False):
    """One line describing the PC, for the top of the window."""
    if not hw.get("ok"):
        return ""
    def short(name):
        """Drop the marketing words; the model number is what identifies it."""
        for word in ("NVIDIA ", "GeForce ", "Intel ", "Core ", "AMD ",
                     "(R)", "(TM)", " Graphics"):
            name = name.replace(word, "")
        return name.strip()

    bits = []
    if hw["cpu"]:
        bits.append(short(hw["cpu"]))
    if hw["gpu"]:
        bits.append(short(hw["gpu"]))
    if hw["ram_gb"]:
        bits.append(f"{hw['ram_gb']} GB")
    bits.append("SSD" if hw["ssd"] else "HDD")
    if arabic:
        bits.append("لابتوب" if hw["laptop"] else "بي سي")
    else:
        bits.append("Laptop" if hw["laptop"] else "PC")
    return "  ·  ".join(bits)
