"""
System Boost - Windows optimizations that cannot break a feature you use.

Selection rule for this list: an item is only here if turning it on cannot
cost you something you might actually need. Anything that disables Search
indexing, Windows Update, Defender, printing, the clipboard, Cortana or
System Restore is deliberately NOT here - those are the ones that look
impressive in a booster's list and then cost you a working feature.

Every item is reversible through the same backup file as tweaks.py.
"""

import i18n
import tweaks
from tweaks import (
    NO, OK, WARN,
    _delete_value, _load_backup, _read_dword, _read_sz, _save_backup,
    _write_dword, _write_sz, run,
)

try:
    import winreg
except ImportError:
    winreg = None


HIGH_PERF_GUID = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
# Ultimate Performance ships with Windows but is hidden until it is copied
# into the list of plans. Copying it is harmless and RESTORE switches the
# original plan back regardless.
ULTIMATE_TEMPLATE = "e9a42b02-d5df-448d-aa00-03f14749eb61"


def _name(item):
    """The item's name in whichever language the app is showing."""
    return i18n.pick(item.get("name", ""))


def _remember_power_plan(backup):
    if "powerplan" in backup["other"]:
        return
    ok, out = run("powercfg /getactivescheme")
    guid = ""
    for token in out.replace(":", " ").split():
        if token.count("-") == 4 and len(token) == 36:
            guid = token
            break
    backup["other"]["powerplan"] = guid


def _activate_ultimate():
    """Make the hidden Ultimate Performance plan available, then switch to it.

    Returns the GUID that is now active, or "" if Windows refused - which it
    does on some laptops, where the plan is deliberately not offered.
    """
    run(f"powercfg -duplicatescheme {ULTIMATE_TEMPLATE}")
    ok, out = run("powercfg /list")
    guid = ""
    for line in out.splitlines():
        if "ultimate" in line.lower():
            for token in line.replace(":", " ").split():
                if token.count("-") == 4 and len(token) == 36:
                    guid = token
                    break
        if guid:
            break
    if not guid:
        guid = ULTIMATE_TEMPLATE
    ok, _ = run(f"powercfg /setactive {guid}")
    return guid if ok else ""

# Services an item disables. Setting Start=4 stops them at next boot; we also
# stop them now so the item takes effect immediately. RESTORE puts the Start
# value back (registry backup) and starts them again in the same session.
SERVICES = {
    "telemetry": ["DiagTrack", "dmwappushservice"],
    "sysmain": ["SysMain"],
}

# The only two items that genuinely cannot take effect until a reboot:
# both are read by the graphics/power stack during kernel init.
NEEDS_REBOOT = {"hags", "powerthrottle"}


def _hklm():
    return winreg.HKEY_LOCAL_MACHINE


def _hkcu():
    return winreg.HKEY_CURRENT_USER


# Each item: list of (root, path, name, kind, new_value); kind "dword" or "sz".
# fit: weak PC / strong PC / laptop -> ok | warn | no, with a one-line note.
ITEMS = [
    {
        "id": "gamedvr",
        "name": {
            "en": 'Disable Game DVR background recording',
            "ar": 'تعطيل تسجيل Game DVR في الخلفية'},
        "why": {
            "en": 'Xbox Game Bar records the last minutes of play in the background continuously, even when no clip is ever saved. Disabling it is usually the largest free gain.',
            "ar": 'Xbox Game Bar يسجّل آخر دقائق اللعب في الخلفية طول الوقت، حتى لو ما انحفظ أي مقطع. تعطيله من أكبر المكاسب المجانية.'},
        "fit": {"weak": OK, "strong": OK, "laptop": OK},
        "note": {
            "en": 'NVIDIA recording keeps working; only the Xbox feature is switched off.',
            "ar": 'تسجيل NVIDIA يضل شغال، اللي ينطفي هو Xbox بس.'},
        # Only the user-level toggle. The machine-wide AllowGameDVR policy and
        # GameDVR_FSEBehaviorMode used to be set here too - both reach the same
        # capture plumbing NVIDIA ShadowPlay relies on and broke recording, so
        # they are deliberately not set.
        "keys": [
            ("HKCU", r"System\GameConfigStore", "GameDVR_Enabled", "dword", 0),
        ],
    },
    {
        "id": "telemetry",
        "name": {
            "en": 'Disable usage data collection',
            "ar": 'تعطيل جمع بيانات الاستخدام'},
        "why": {
            "en": 'Windows gathers information about how the machine is used and sends it to Microsoft continuously. Disabling it frees processor time and upload capacity.',
            "ar": 'ويندوز يجمع بيانات عن استخدام الجهاز ويرسلها لمايكروسوفت باستمرار. تعطيله يوفّر جزء من المعالج ومن سرعة الرفع.'},
        "fit": {"weak": OK, "strong": OK, "laptop": OK},
        "note": {
            "en": 'May stop Xbox and Game Pass achievement notifications. Leave it off on a work machine managed by an IT department.',
            "ar": 'ممكن توقف إشعارات إنجازات Xbox و Game Pass. ويُترك مطفي على أجهزة العمل اللي تديرها جهة تقنية.'},
        "keys": [
            ("HKLM", r"SYSTEM\CurrentControlSet\Services\DiagTrack", "Start", "dword", 4),
            ("HKLM", r"SYSTEM\CurrentControlSet\Services\dmwappushservice", "Start", "dword", 4),
            ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\DataCollection", "AllowTelemetry", "dword", 0),
        ],
    },
    {
        "id": "bgapps",
        "name": {
            "en": 'Stop background apps',
            "ar": 'إيقاف تطبيقات الخلفية'},
        "why": {
            "en": 'Store apps keep checking for updates and notifications during play. This stops the checking only; the apps still open normally.',
            "ar": 'تطبيقات المتجر تضل تفحص التحديثات والإشعارات أثناء اللعب. هذا يوقف الفحص بس، والتطبيقات تفتح عادي.'},
        "fit": {"weak": OK, "strong": OK, "laptop": OK},
        "note": {
            "en": 'Also saves laptop battery.',
            "ar": 'يوفّر بطارية اللابتوب بعد.'},
        "keys": [
            ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications",
             "GlobalUserDisabled", "dword", 1),
        ],
    },
    {
        "id": "visualfx",
        "name": {
            "en": 'Reduce interface animations',
            "ar": 'تقليل تأثيرات الواجهة'},
        "why": {
            "en": 'Removes the fade and slide effects of menus and windows, so moving between the game and the desktop feels immediate.',
            "ar": 'يشيل تأثيرات الظهور والاختفاء للقوائم والنوافذ، فالتنقل بين اللعبة وسطح المكتب يصير فوري.'},
        "fit": {"weak": OK, "strong": OK, "laptop": OK},
        "note": {
            "en": 'Appearance only; nothing stops working.',
            "ar": 'تغيير شكلي بس، ما يتعطل شي.'},
        "keys": [
            ("HKCU", r"Control Panel\Desktop", "MenuShowDelay", "sz", "0"),
            ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
             "VisualFXSetting", "dword", 3),
        ],
    },
    {
        "id": "mouseaccel",
        "name": {
            "en": 'Disable pointer acceleration',
            "ar": 'تعطيل تسارع المؤشر'},
        "why": {
            "en": 'Windows moves the pointer further as the hand moves faster, so the same movement does not reach the same place twice. Disabled, aim repeats exactly.',
            "ar": 'ويندوز يزيد مسافة المؤشر كل ما زادت سرعة حركة اليد، فنفس الحركة ما توصل لنفس المكان مرتين. تعطيله يخلي التصويب ثابت.'},
        "fit": {"weak": OK, "strong": OK, "laptop": OK},
        "note": {
            "en": 'No downside. On a laptop touchpad the pointer just becomes slower to cross the screen.',
            "ar": 'ما فيه أي ضرر. على لوحة لمس اللابتوب بس يصير المؤشر أبطأ وهو يقطع الشاشة.'},
        "keys": [
            ("HKCU", r"Control Panel\Mouse", "MouseSpeed", "sz", "0"),
            ("HKCU", r"Control Panel\Mouse", "MouseThreshold1", "sz", "0"),
            ("HKCU", r"Control Panel\Mouse", "MouseThreshold2", "sz", "0"),
        ],
    },
    {
        "id": "keyboard",
        "name": {
            "en": 'Speed up keyboard response',
            "ar": 'تسريع استجابة لوحة المفاتيح'},
        "why": {
            "en": 'Shortens the delay before a held key repeats and raises the repeat rate, and switches off Filter Keys, which can ignore fast presses.',
            "ar": 'يقصّر وقت بدء تكرار الزر المضغوط ويزيد سرعة التكرار، ويطفي خاصية Filter Keys اللي ممكن تتجاهل الضغطات السريعة.'},
        "fit": {"weak": NO, "strong": NO, "laptop": NO},
        "note": {
            "en": 'Keys sticking as if held down inside games have been traced to this setting. Remove it first if typing or play feels stuck or slow. Leave it off too if anyone relies on Filter Keys.',
            "ar": 'فيه حالات موثقة لأزرار تعلق كأنها مضغوطة داخل الألعاب بسبب هذا الإعداد. لو صار تعليق أو بطء في الكتابة أو باللعب، شيله أول شي. ويُترك مطفي كمان إذا كان أحد يعتمد على Filter Keys.'},
        "keys": [
            ("HKCU", r"Control Panel\Keyboard", "KeyboardDelay", "sz", "0"),
            ("HKCU", r"Control Panel\Keyboard", "KeyboardSpeed", "sz", "31"),
            ("HKCU", r"Control Panel\Accessibility\Keyboard Response", "Flags", "sz", "122"),
        ],
    },
    {
        "id": "tips",
        "name": {
            "en": 'Turn off tips and suggestions',
            "ar": 'إيقاف التلميحات والاقتراحات'},
        "why": {
            "en": 'Windows fetches tips, suggestions and app adverts in the background. Turning them off prevents pop-ups and downloads during play.',
            "ar": 'ويندوز يجيب تلميحات واقتراحات وإعلانات تطبيقات في الخلفية. إيقافها يمنع الإشعارات والتحميل أثناء اللعب.'},
        "fit": {"weak": OK, "strong": OK, "laptop": OK},
        "note": {
            "en": 'Safe on any machine.',
            "ar": 'آمن على كل الأجهزة.'},
        "keys": [
            ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
             "SoftLandingEnabled", "dword", 0),
            ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
             "SubscribedContent-338389Enabled", "dword", 0),
            ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
             "SystemPaneSuggestionsEnabled", "dword", 0),
        ],
    },
    {
        "id": "sysmain",
        "name": {
            "en": 'Disable the SysMain service',
            "ar": 'تعطيل خدمة SysMain'},
        "why": {
            "en": 'The service predicts which programs will be opened and loads them into memory in advance. It was designed for mechanical hard drives; on an SSD it mainly causes sudden spikes.',
            "ar": 'الخدمة تتوقع البرامج اللي بتنفتح وتحمّلها مقدماً في الذاكرة. مصممة للأقراص الصلبة القديمة، ومع SSD تسبب ارتفاعات مفاجئة في الاستخدام.'},
        "fit": {"weak": NO, "strong": OK, "laptop": OK},
        "note": {
            "en": 'Leave enabled on a mechanical hard drive or with 8 GB of memory or less.',
            "ar": 'يُترك مفعّل إذا كان النظام على قرص صلب قديم أو الذاكرة 8 جيجا أو أقل.'},
        "keys": [
            ("HKLM", r"SYSTEM\CurrentControlSet\Services\SysMain", "Start", "dword", 4),
        ],
    },
    {
        "id": "hags",
        "name": {
            "en": 'Enable hardware-accelerated GPU scheduling',
            "ar": 'تفعيل جدولة الرسوم بالعتاد'},
        "why": {
            "en": 'Moves the organising of graphics work from the processor to the graphics card itself, shortening the path each frame travels.',
            "ar": 'ينقل تنظيم مهام الرسومات من المعالج لكرت الشاشة نفسه، فيقصر الطريق اللي يمشيه كل إطار.'},
        "fit": {"weak": NO, "strong": OK, "laptop": OK},
        "note": {
            "en": 'Needs a 2019 card or newer. Stutter has been reported on cards with 8 GB of VRAM or less and in VR; remove it if frames get choppy after the restart.',
            "ar": 'يحتاج كرت من 2019 أو أحدث. فيه بلاغات بتقطيع على الكروت اللي ذاكرتها 8 جيجا أو أقل وفي نظارات VR، فلو حسيت بتقطيع بعد إعادة التشغيل شيله.'},
        "keys": [
            ("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
             "HwSchMode", "dword", 2),
        ],
    },
    {
        "id": "powerthrottle",
        "name": {
            "en": 'Disable CPU power throttling',
            "ar": 'تعطيل خفض أداء المعالج'},
        "why": {
            "en": 'Windows slows down programs it judges unimportant, and it sometimes misjudges games and launchers, which appears as a sudden drop.',
            "ar": 'ويندوز يبطّئ البرامج اللي يشوفها غير مهمة، وأحياناً يغلط في الألعاب والمشغّلات، فيظهر انخفاض مفاجئ.'},
        "fit": {"weak": OK, "strong": OK, "laptop": NO},
        "note": {
            "en": 'Noticeably shortens laptop battery life. Use while plugged in.',
            "ar": 'يقصّر عمر بطارية اللابتوب بوضوح. يُفعّل والجهاز على الشاحن.'},
        "keys": [
            ("HKLM", r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
             "PowerThrottlingOff", "dword", 1),
        ],
    },
    {
        "id": "powerplan",
        "name": {
            "en": 'High performance power plan',
            "ar": 'خطة الطاقة عالية الأداء'},
        "why": {
            "en": 'Between frames the processor drops to a low clock to save power and then needs time to rise again. This plan keeps it ready.',
            "ar": 'المعالج ينزل تردده بين الإطارات عشان يوفّر طاقة وبعدين يحتاج وقت يرجع. هذي الخطة تخليه جاهز.'},
        "fit": {"weak": OK, "strong": OK, "laptop": NO},
        "note": {
            "en": 'Drains a laptop battery quickly and runs warm.',
            "ar": 'يستهلك بطارية اللابتوب بسرعة ويرفع حرارته.'},
        "keys": [],
        "special": "powerplan",
    },
    {
        "id": "ultimate",
        "name": {
            "en": 'Ultimate performance power plan',
            "ar": 'خطة الطاقة القصوى'},
        "why": {
            "en": 'A plan hidden inside Windows that removes a few more of these pauses. Selecting it makes the high performance plan above redundant.',
            "ar": 'خطة مخفية في ويندوز تشيل توقفات إضافية. لما تنختار، خطة الأداء العالي اللي فوق تنتجاهل.'},
        "fit": {"weak": OK, "strong": OK, "laptop": NO},
        "note": {
            "en": 'Desktop machines only.',
            "ar": 'للأجهزة المكتبية فقط.'},
        "keys": [],
        "special": "ultimate",
        "default_off": True,     # an opt-in extra, never ticked for you
    },
]

ROOTS = {"HKLM": _hklm, "HKCU": _hkcu}


def apply_items(selected, log=print):
    """Apply the selected boost items, backing up every value first."""
    if winreg is None:
        log("This tool only runs on Windows.")
        return 0

    backup = _load_backup() or {}
    backup.setdefault("registry", {})
    backup.setdefault("other", {})

    applied = 0

    for item in ITEMS:
        if item["id"] not in selected:
            continue

        if item.get("special") == "ultimate":
            _remember_power_plan(backup)
            if _activate_ultimate():
                log(f"  {_name(item)}")
                applied += 1
            else:
                log(f"  {_name(item)}: Windows does not offer this plan here")
            continue

        if item.get("special") == "powerplan":
            if "ultimate" in selected:
                continue            # the maximum plan above wins
            _remember_power_plan(backup)
            ok, _ = run(f"powercfg /setactive {HIGH_PERF_GUID}")
            log(f"  {_name(item)}" + ("" if ok else "  (plan not available)"))
            applied += 1
            continue

        wrote, failed = 0, []
        for root_name, path, name, kind, value in item["keys"]:
            root = ROOTS[root_name]()
            current = (_read_dword(root, path, name) if kind == "dword"
                       else _read_sz(root, path, name))
            tweaks.record(backup, root_name, path, name, current, value)
            if kind == "dword":
                _write_dword(root, path, name, value)
            else:
                _write_sz(root, path, name, value)
            # Read it back: a write can be refused by policy or by another
            # tool holding the key, and a silent failure is worse than none.
            check = (_read_dword(root, path, name) if kind == "dword"
                     else _read_sz(root, path, name))
            if check is not None and str(check) == str(value):
                wrote += 1
            else:
                failed.append(name)

        if failed and not wrote:
            log(f"  {_name(item)}: could not be applied ({', '.join(failed)})")
            continue
        if failed:
            log(f"  {_name(item)}  (partly: {', '.join(failed)} did not take)")
        else:
            log(f"  {_name(item)}")
        applied += 1

    _save_backup(backup)

    # --- make everything that can be live, live right now -----------------
    for item_id, services in SERVICES.items():
        if item_id not in selected:
            continue
        for svc in services:
            ok, _ = run(f"sc stop {svc}")
            log(f"  stopped {svc} now" if ok else f"  {svc} was already stopped")

    if "mouseaccel" in selected or "keyboard" in selected:
        tweaks.apply_input_settings_live(log=log)

    pending = sorted(NEEDS_REBOOT & set(selected))
    if pending:
        names = {i["id"]: _name(i) for i in ITEMS}
        log("  Active now, except these which Windows only reads at startup:")
        for item_id in pending:
            log(f"    - {names[item_id]}")
    return applied


def restore_services(log=print) -> int:
    """Start the services again after their Start value has been restored.

    Without this the services stay stopped until the next reboot, so a
    'restored' PC would still be missing them for the rest of the session.
    The start type is read from the registry rather than parsed out of
    `sc qc`, whose wording is translated on non-English Windows.
    """
    if winreg is None:
        return 0
    started = 0
    for services in SERVICES.values():
        for svc in services:
            path = rf"SYSTEM\CurrentControlSet\Services\{svc}"
            start = _read_dword(winreg.HKEY_LOCAL_MACHINE, path, "Start")
            if start is None or start == 4:
                continue            # Windows is set not to run it anyway
            if run(f"sc start {svc}")[0]:
                started += 1
    if started:
        log(f"  {started} service(s) started again.")
    return started
