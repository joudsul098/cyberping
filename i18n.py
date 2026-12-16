"""
Arabic / English text for the whole app.

Arabic in tkinter
-----------------
Windows joins Arabic letters and orders a line right-to-left correctly on its
own. Two things it does not get right:

  * a full stop at the very end of a line lands on the wrong side, because a
    full stop has no direction of its own and nothing follows it to settle
    the question;
  * a paragraph that Tk wraps itself comes out with its words shuffled
    between the lines, because Tk breaks the text without knowing which way
    it reads.

So the wrapping is done here, line by line, and a trailing full stop or comma
is dropped rather than left to land in the wrong place. Tk's own wrapping is
switched off for those labels. No extra library and no invisible control
characters are involved - both were tried and both caused their own marks to
show up on screen.
"""

import textwrap

_LANG = "ar"
_TRAILING = ".،,"


def shaping_active():
    """True when this module lays the text out and Tk should not wrap."""
    return _LANG == "ar"


def set_lang(code):
    global _LANG
    _LANG = "ar" if str(code).lower().startswith("ar") else "en"


def lang():
    return _LANG


def is_arabic():
    return _LANG == "ar"


def _line(text):
    return text.rstrip().rstrip(_TRAILING).rstrip()


def _prepare(text, width=None):
    if _LANG != "ar":
        return text
    out = []
    for paragraph in text.split("\n"):
        if not paragraph.strip():
            out.append("")
            continue
        if width:
            lines = textwrap.wrap(paragraph, width=width,
                                  break_long_words=False) or [paragraph]
        else:
            lines = [paragraph]
        out.extend(_line(line) for line in lines)
    return "\n".join(out)


def pick(value, width=None):
    """Take a {'en': ..., 'ar': ...} pair (or a plain string) and return the
    text for the current language, ready to put in a widget."""
    if isinstance(value, dict):
        text = value.get(_LANG) or value.get("en") or ""
    else:
        text = str(value)
    return _prepare(text, width)


def t(key, width=None, **kw):
    raw = STRINGS.get(key, {"en": key, "ar": key})
    text = (raw.get(_LANG) or raw.get("en") or "") if isinstance(raw, dict) else str(raw)
    if kw:
        text = text.format(**kw)
    return _prepare(text, width)


STRINGS = {
    "nav_network":   {"en": "Network",  "ar": "الشبكة"},
    "nav_system":    {"en": "System",   "ar": "النظام"},

    "persist":       {
        "en": "Settings stay after the app is closed. Nothing runs in the "
              "background.",
        "ar": "الإعدادات تبقى بعد إغلاق البرنامج، وما فيه شي يشتغل في الخلفية"},

    "device_label":  {"en": "Machine", "ar": "الجهاز"},
    "desktop":       {"en": "PC", "ar": "بي سي"},
    "laptop":        {"en": "Laptop",  "ar": "لابتوب"},

    "state_none":    {"en": "No changes applied", "ar": "لا توجد تغييرات"},
    "state_active":  {"en": "Applied", "ar": "مطبَّق"},

    "btn_boost":     {"en": "APPLY", "ar": "تطبيق"},
    "btn_reapply":   {"en": "APPLY AGAIN", "ar": "إعادة التطبيق"},
    "btn_restore":   {"en": "Restore Windows defaults",
                      "ar": "استعادة إعدادات ويندوز"},
    "btn_recommended": {"en": "Suited to this machine",
                        "ar": "المناسب لهذا الجهاز"},
    "btn_all":       {"en": "Select all", "ar": "تحديد الكل"},
    "btn_none":      {"en": "Clear", "ar": "إلغاء التحديد"},
    "working":       {"en": "APPLYING", "ar": "جارٍ التطبيق"},
    "restoring":     {"en": "RESTORING", "ar": "جارٍ الاستعادة"},

    "selected":      {"en": "{n} selected", "ar": "{n} إعداد محدد"},

    "admin_yes":     {"en": "Administrator", "ar": "صلاحيات مدير"},
    "admin_no":      {"en": "No administrator rights",
                      "ar": "بدون صلاحيات المدير"},
    "reversible":    {"en": "Every change can be undone",
                      "ar": "كل التغييرات ترجع"},

    "fit_weak":      {"en": "Weak PC", "ar": "بي سي ضعيف"},
    "fit_strong":    {"en": "Strong PC", "ar": "بي سي قوي"},
    "fit_laptop":    {"en": "Laptop", "ar": "لابتوب"},
    "fit_ok":        {"en": "fine", "ar": "مناسب"},
    "fit_warn":      {"en": "careful", "ar": "بحذر"},
    "fit_no":        {"en": "do not use", "ar": "لا تشغله"},

    "sec_windows":   {"en": "Windows", "ar": "إعدادات ويندوز"},
    "sec_nic":       {"en": "Network card", "ar": "بطاقة الشبكة"},
    "sec_perf":      {"en": "Performance", "ar": "الأداء"},
    "sec_input":     {"en": "Mouse and keyboard", "ar": "الماوس والكيبورد"},
    "sec_look":      {"en": "Interface and notifications",
                      "ar": "الواجهة والإشعارات"},

    "hw_checking":   {"en": "Reading the hardware...",
                      "ar": "جاري قراءة مواصفات الجهاز"},
    "hw_prefix":     {"en": "", "ar": ""},

    "update_ready":  {"en": "Version {v} is available",
                      "ar": "صدرت نسخة جديدة {v}"},
    "update_get":    {"en": "Download", "ar": "تحميل"},
    "update_later":  {"en": "Later", "ar": "لاحقاً"},

    "restore_title": {"en": "Restore Windows defaults?",
                      "ar": "استعادة إعدادات ويندوز؟"},
    "restore_body":  {
        "en": "Every change this app made is undone, then any setting a "
              "gaming tool commonly alters is returned to the value Windows "
              "ships with.\n\n"
              "Pointer acceleration comes back on, because that is the "
              "Windows default. It can be switched off again from the "
              "System page.\n\n"
              "Restart the machine afterwards.",
        "ar": "يلغي كل تغيير سواه البرنامج، وبعدها يرجّع الإعدادات اللي "
              "تغيّرها برامج التحسين عادة لقيم ويندوز الأصلية\n\n"
              "تسارع المؤشر بيرجع يشتغل لأنه الوضع الأصلي في ويندوز، ويمكن "
              "إطفاؤه مرة ثانية من صفحة النظام\n\n"
              "لازم إعادة تشغيل الجهاز بعد ما يخلص"},
    "restore_ok":    {"en": "Restore", "ar": "استعادة"},
    "restore_cancel": {"en": "Cancel", "ar": "إلغاء"},

    "log_no_admin":  {
        "en": "Changing settings needs administrator rights; the app asks "
              "when APPLY is pressed.",
        "ar": "تغيير الإعدادات يحتاج صلاحيات مدير، والبرنامج يطلبها عند الضغط "
              "على تطبيق"},
    "log_nothing":   {"en": "Nothing is selected.", "ar": "ما فيه إعداد محدد"},
    "log_applying":  {"en": "Applying...", "ar": "جارٍ التطبيق"},
    "log_done":      {"en": "Done: {done} of {total} applied.",
                      "ar": "اكتمل: {done} من {total}"},
    "log_partial":   {
        "en": "Anything missing is listed above; usually the machine does "
              "not have that setting.",
        "ar": "اللي ما انطبق مذكور فوق، وغالباً الجهاز ما يدعمه"},
    "log_reboot":    {
        "en": "Restart the machine when convenient so the last settings "
              "take effect.",
        "ar": "يفضّل إعادة تشغيل الجهاز بعدين عشان تشتغل آخر الإعدادات"},
    "log_applied_now": {"en": "Currently applied: {parts}.",
                        "ar": "المطبَّق حالياً: {parts}"},
    "log_undo_hint": {"en": "The restore button puts all of it back.",
                      "ar": "زر الاستعادة يرجّعها كلها"},
    "log_asking_admin": {"en": "Requesting administrator rights...",
                         "ar": "جارٍ طلب صلاحيات المدير"},
    "log_admin_refused": {
        "en": "Refused. Right-click the app and choose Run as administrator.",
        "ar": "انرفض الطلب. كليك يمين على البرنامج ثم Run as administrator"},
    "log_ticked":    {"en": "Selected what suits this machine.",
                      "ar": "تم تحديد المناسب لهذا الجهاز"},
    "log_error":     {"en": "Stopped with an error: {err}",
                      "ar": "توقّف بسبب خطأ: {err}"},
    "log_hw":        {"en": "Detected: {summary}",
                      "ar": "المواصفات: {summary}"},
    "log_hw_fail":   {"en": "Could not read the hardware.",
                      "ar": "ما قدر يقرأ مواصفات الجهاز"},
    "log_shortcut":  {"en": "Shortcut added to the Desktop and Start menu.",
                      "ar": "أُضيف اختصار إلى سطح المكتب وقائمة ابدأ"},

    "part_registry": {"en": "{n} Windows setting(s)", "ar": "{n} إعداد ويندوز"},
    "part_nic":      {"en": "{n} network card setting(s)",
                      "ar": "{n} إعداد لبطاقة الشبكة"},
    "part_power":    {"en": "power plan", "ar": "خطة الطاقة"},
}
