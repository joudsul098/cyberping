"""
Network-adapter level tuning, MTU discovery and DNS benchmarking.

These sit a layer below the TCP/registry tweaks in tweaks.py: they change
how the network card itself behaves. On a wired setup this is usually where
the last few milliseconds of avoidable delay are hiding.

Everything here records its previous value in the shared backup file.
"""

import subprocess
import time

import i18n
from tweaks import (
    NO, OK, WARN,
    _load_backup, _save_backup, active_adapters, ps, run,
)

CREATE_NO_WINDOW = 0x08000000


def _ps(script, timeout=60):
    return ps(script, timeout=timeout)


def _name(item):
    """The item's name in whichever language the app is showing."""
    return i18n.pick(item.get("name", ""))


# --------------------------------------------------------------------------
# adapter properties
# --------------------------------------------------------------------------
# Vendor wording differs, so each item lists every spelling we know and
# applies whichever one the card actually exposes.

ITEMS = [
    {
        "id": "interruptmod",
        "name": {"en": "Disable interrupt moderation",
                 "ar": "تعطيل تجميع المقاطعات"},
        "why": {
            "en": "The network card collects several packets and notifies "
                  "the processor once, to save its time. That collecting is "
                  "pure delay. Disabled, each packet is passed up the moment "
                  "it arrives.",
            "ar": 'كرت الشبكة يجمّع كم حزمة وبعدين يبلّغ المعالج مرة وحدة عشان يوفّر عليه. هذا التجميع تأخير بدون أي فايدة. لما يتعطل، كل حزمة تمر أول ما توصل.'},
        "fit": {"weak": NO, "strong": OK, "laptop": NO},
        "note": {
            "en": 'Uses extra processor time. Measurements suggest a medium setting is sometimes better than off; remove it if the processor spikes or the connection stutters while downloading.',
            "ar": 'يستهلك جزء زيادة من المعالج. القياسات تقول إن الوضع المتوسط أحياناً أفضل من الإطفاء الكامل، فلو صار تقطيع أو ارتفاع في المعالج وقت التحميل شيله.'},
        "props": ["Interrupt Moderation", "Interrupt Moderation Rate"],
        "value": "Disabled",
    },
    {
        "id": "eee",
        "name": {"en": "Disable Energy Efficient Ethernet",
                 "ar": "تعطيل توفير الطاقة في منفذ الشبكة"},
        "why": {
            "en": "The cable link is allowed to enter a low-power state "
                  "between bursts. Leaving that state costs milliseconds, "
                  "and game traffic is bursty by nature.",
            "ar": 'وصلة الكيبل تدخل وضع توفير طاقة بين فترات الإرسال. الرجوع منه ياخذ أجزاء من الثانية، وبيانات الألعاب متقطعة بطبيعتها فتستدعيه كثير.'},
        "fit": {"weak": OK, "strong": OK, "laptop": OK},
        "note": {
            "en": "No downside. Affects a network cable only, not Wi-Fi, and draws a little more power on a laptop.",
            "ar": 'ما فيه ضرر. يخص كيبل الشبكة فقط ومو الواي فاي، ويستهلك طاقة أكثر بشوي على اللابتوب.'},
        "props": ["Energy-Efficient Ethernet", "Energy Efficient Ethernet",
                  "EEE", "Green Ethernet", "Advanced EEE", "Gigabit Lite"],
        "value": "Disabled",
    },
    {
        "id": "flowcontrol",
        "name": {"en": "Disable flow control",
                 "ar": "تعطيل التحكّم بالتدفّق"},
        "why": {
            "en": "A congested link may tell the PC to pause sending. That "
                  "pause covers the game's traffic too, not only the "
                  "transfer that caused the congestion.",
            "ar": 'الطرف المزدحم يقدر يطلب إيقاف الإرسال لحظة. هذا الإيقاف يشمل بيانات اللعبة بعد، مو بس التحميل اللي سبب الزحمة.'},
        "fit": {"weak": OK, "strong": OK, "laptop": OK},
        "note": {"en": "Safe on a home connection.",
                 "ar": 'آمن على الاتصالات المنزلية.'},
        "props": ["Flow Control"],
        "value": "Disabled",
    },
]

POWER_ITEM = {
    "id": "nicpower",
    "name": {"en": "Stop Windows powering down the network card",
             "ar": "منع إطفاء بطاقة الشبكة لتوفير الطاقة"},
    "why": {
        "en": "Windows may switch the card off to save power, and it can do "
              "so mid-session. The connection freezes for a moment when the "
              "card comes back.",
        "ar": 'ويندوز مسموح له يطفي الكرت عشان يوفّر طاقة، وممكن يصير هذا أثناء اللعب. الاتصال يعلّق لحظة لما يرجع يشتغل.'},
    "fit": {"weak": OK, "strong": OK, "laptop": OK},
    "note": {"en": "No downside beyond slightly more battery use on a laptop.",
             "ar": 'ما فيه ضرر، بس استهلاك بطارية بسيط زيادة على اللابتوب.'},
}

DELIVERY_ITEM = {
    "id": "deliveryopt",
    "name": {"en": "Disable Windows Update peer uploading",
             "ar": "تعطيل رفع تحديثات ويندوز للأجهزة الأخرى"},
    "why": {
        "en": "Windows uploads update files to other machines over the "
              "internet in the background, competing with the game for the "
              "same connection.",
        "ar": 'ويندوز يرفع ملفات التحديثات لأجهزة ثانية على الإنترنت في الخلفية، وهذا يزاحم بيانات اللعبة على نفس الاتصال.'},
    "fit": {"weak": OK, "strong": OK, "laptop": OK},
    "note": {"en": "Windows Update itself keeps working.",
             "ar": 'تحديثات ويندوز نفسها تشتغل عادي.'},
}

ALL_ITEMS = ITEMS + [POWER_ITEM, DELIVERY_ITEM]


def apply_items(selected, log=print):
    backup = _load_backup() or {}
    backup.setdefault("nic", {})
    backup.setdefault("registry", {})

    adapters = active_adapters()
    if not adapters:
        log("  No active adapter found.")
        return 0

    done = 0

    for item in ITEMS:
        if item["id"] not in selected:
            continue
        applied_this = False
        for adapter in adapters:
            for prop in item["props"]:
                ok, out = _ps(
                    f"(Get-NetAdapterAdvancedProperty -Name '{adapter}' "
                    f"-DisplayName '{prop}' -ErrorAction SilentlyContinue)"
                    f".DisplayValue")
                current = out.strip()
                if not ok or not current:
                    continue            # card does not expose this property
                key = f"{adapter}|{prop}"
                backup["nic"].setdefault(key, current)
                set_ok, _ = _ps(
                    f"Set-NetAdapterAdvancedProperty -Name '{adapter}' "
                    f"-DisplayName '{prop}' -DisplayValue '{item['value']}' "
                    f"-NoRestart -ErrorAction Stop")
                if set_ok:
                    log(f"  {prop} -> {item['value']}  ({adapter})")
                    applied_this = True
        if applied_this:
            done += 1
        else:
            log(f"  {_name(item)}: this card does not have that setting")

    if POWER_ITEM["id"] in selected:
        for adapter in adapters:
            ok, out = _ps(
                f"(Get-NetAdapterPowerManagement -Name '{adapter}' "
                f"-ErrorAction SilentlyContinue).AllowComputerToTurnOffDevice")
            current = out.strip()
            if current:
                backup["nic"].setdefault(f"{adapter}|__power", current)
            _ps(f"Set-NetAdapterPowerManagement -Name '{adapter}' "
                f"-AllowComputerToTurnOffDevice Disabled -ErrorAction SilentlyContinue")
        log(f"  {_name(POWER_ITEM)}")
        done += 1

    if DELIVERY_ITEM["id"] in selected:
        path = r"SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization"
        from tweaks import _read_dword, _write_dword
        try:
            import winreg
            root = winreg.HKEY_LOCAL_MACHINE
            key = f"HKLM|{path}|DODownloadMode"
            if key not in backup["registry"]:
                backup["registry"][key] = _read_dword(root, path, "DODownloadMode")
            _write_dword(root, path, "DODownloadMode", 0)
            log(f"  {_name(DELIVERY_ITEM)}")
            done += 1
        except Exception as exc:
            log(f"  Delivery Optimization: {exc}")

    _save_backup(backup)
    return done


def restore_items(log=print) -> int:
    backup = _load_backup()
    entries = backup.get("nic", {})
    if not entries:
        return 0
    for key, original in entries.items():
        adapter, prop = key.split("|", 1)
        if prop == "__power":
            _ps(f"Set-NetAdapterPowerManagement -Name '{adapter}' "
                f"-AllowComputerToTurnOffDevice {original} "
                f"-ErrorAction SilentlyContinue")
        else:
            _ps(f"Set-NetAdapterAdvancedProperty -Name '{adapter}' "
                f"-DisplayName '{prop}' -DisplayValue '{original}' -NoRestart "
                f"-ErrorAction SilentlyContinue")
    log(f"  {len(entries)} adapter setting(s) restored.")
    return len(entries)


# --------------------------------------------------------------------------
# MTU discovery
# --------------------------------------------------------------------------

def _ping_fits(host, payload):
    """True if a don't-fragment packet of this payload size gets through.

    Uses the exit code rather than parsing output, so it works on any
    Windows display language.
    """
    try:
        proc = subprocess.run(
            ["ping", "-n", "1", "-f", "-l", str(payload), "-w", "1500", host],
            capture_output=True, text=True, timeout=8,
            creationflags=CREATE_NO_WINDOW)
        return proc.returncode == 0
    except Exception:
        return False


def find_mtu(host="1.1.1.1", log=print):
    """Binary-search the largest unfragmented payload, return the MTU."""
    log("  Looking for the largest packet that fits...")
    low, high = 1200, 1472          # 1472 payload + 28 header = 1500
    if not _ping_fits(host, low):
        log("  The probe is being filtered - MTU cannot be measured here.")
        return None
    if _ping_fits(host, high):
        log("  MTU is 1500 - already the best it can be.")
        return 1500

    while low < high - 1:
        mid = (low + high) // 2
        if _ping_fits(host, mid):
            low = mid
        else:
            high = mid
        time.sleep(0.05)

    mtu = low + 28
    log(f"  Largest packet that fits: {low} bytes  ->  MTU {mtu}")
    return mtu


def current_mtus():
    ok, out = run("netsh interface ipv4 show subinterfaces")
    found = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[0].isdigit():
            found[" ".join(parts[4:])] = int(parts[0])
    return found


def set_mtu(mtu, log=print):
    backup = _load_backup() or {}
    backup.setdefault("other", {})
    before = current_mtus()
    if "mtu" not in backup["other"]:
        backup["other"]["mtu"] = before

    adapters = active_adapters()
    for adapter in adapters:
        run(f'netsh interface ipv4 set subinterface "{adapter}" '
            f'mtu={mtu} store=persistent')
    _save_backup(backup)
    log(f"  MTU set to {mtu} on: {', '.join(adapters)}")


def restore_mtu(log=print) -> bool:
    saved = _load_backup().get("other", {}).get("mtu")
    if not saved:
        return False
    for name, mtu in saved.items():
        run(f'netsh interface ipv4 set subinterface "{name}" '
            f'mtu={mtu} store=persistent')
    log("  MTU restored.")
    return True


# --------------------------------------------------------------------------
# DNS benchmark
# --------------------------------------------------------------------------

RESOLVERS = {
    "Cloudflare (1.1.1.1)": "1.1.1.1",
    "Google (8.8.8.8)": "8.8.8.8",
    "Quad9 (9.9.9.9)": "9.9.9.9",
}


def benchmark_dns(log=print):
    """Time a real uncached lookup against each resolver."""
    import socket
    import struct
    import random

    results = []
    for label, server in RESOLVERS.items():
        timings = []
        for _ in range(4):
            # random subdomain so nothing is served from cache
            name = f"test{random.randint(100000, 999999)}.example.com"
            query = struct.pack("!HHHHHH", random.randint(0, 65535),
                                0x0100, 1, 0, 0, 0)
            for part in name.split("."):
                query += bytes([len(part)]) + part.encode()
            query += b"\x00" + struct.pack("!HH", 1, 1)

            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(2)
            start = time.perf_counter()
            try:
                sock.sendto(query, (server, 53))
                sock.recvfrom(512)
                timings.append((time.perf_counter() - start) * 1000)
            except OSError:
                pass
            finally:
                sock.close()

        if timings:
            avg = round(sum(timings) / len(timings), 1)
            results.append((label, avg))
            log(f"  {label:<22} {avg} ms")
        else:
            log(f"  {label:<22} no reply")

    if results:
        results.sort(key=lambda r: r[1])
        log(f"  Fastest: {results[0][0]}")
    return results
