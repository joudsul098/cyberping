<div align="center">

# CyberPing

**Removes the delay your own PC adds before anything reaches the internet**

Every setting explained · Every change reversible · English and Arabic

[![Download CyberPing.exe](https://img.shields.io/badge/Download-CyberPing.exe-2ea44f?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/joudsul098/cyberping/releases/latest/download/CyberPing.exe)

Windows 10 / 11 · 31 MB · no installer

<sub>تحميل البرنامج · ويندوز ١٠ و١١ · بدون تنصيب</sub>

<img src="docs/screenshot-network.png" width="820" alt="CyberPing">

</div>

---

## English

A Windows tool that fixes the system and network settings which add latency
while gaming. It does not route your traffic through anybody's servers — it
removes the waiting Windows and your network card add before a packet leaves
the machine.

- Reads your hardware and selects what suits it
- Marks settings that do not suit your machine, and leaves them off
- Saves the old value before changing anything; one button puts it back
- Nothing runs in the background — close it and the settings remain

### Download

[Download `CyberPing.exe`](https://github.com/joudsul098/cyberping/releases/latest/download/CyberPing.exe) and run it. No installer.
Windows shows a SmartScreen warning because the file is unsigned: **More info →
Run anyway**. It needs administrator rights to change system settings.

### Settings

22 settings across two pages. Under each one, three lines say **fine** or **do
not use** for a weak PC, a strong PC and a laptop. Three are decided by the
hardware itself:

| Setting | Enabled only when |
|---|---|
| Disable SysMain | SSD and more than 8 GB of memory |
| Hardware GPU scheduling | Graphics card from 2019 or newer |
| Disable interrupt moderation | Strong processor, not a laptop |

Seven carry a **do not use** warning, based on problems users have reported:
keys sticking in games from the keyboard setting, GPU scheduling stutter on
8 GB cards, audio crackling after lifting the network throttling limit.

<img src="docs/screenshot-system.png" width="820" alt="System page">

### Undo

**Restore Windows defaults** undoes every change from the saved values, then
returns anything still non-default to stock Windows — so leftovers from other
tuning tools go too. Values live in `%LOCALAPPDATA%\CyberPing\backup.json`.

If you changed a setting yourself afterwards, the restore leaves it alone: the
backup stores the value the app wrote next to the old one, and checks the
current value is still its own before touching it.

`check_state.py` reports the current state against stock defaults.
`reset_to_windows.py` returns everything to stock.

### What it does not do

No rerouting, no RAM cleaning, no blocking or filtering, no firewall rules.
Windows Update, antivirus, Search and System Restore are untouched. Nothing
anti-cheat related — VBS, Memory Integrity and kernel protections are not
touched.

### Build

```
pip install -r requirements.txt
python main.py          # run
python build_share.py   # build CyberPing.exe
```

Windows, Python 3.10+. MIT licensed.

---

## العربية

<div dir="rtl">

أداة لويندوز تضبط إعدادات النظام والشبكة اللي تضيف تأخير وقت اللعب. ما تمرّر
اتصالك عبر أي سيرفر — تشيل الانتظار اللي يضيفه ويندوز وكرت الشبكة قبل ما تطلع
الحزمة من الجهاز.

- يقرأ مواصفات جهازك ويحدد المناسب
- يحذّر من الإعدادات اللي ما تناسب جهازك وما يفعّلها
- يحفظ القيمة القديمة قبل أي تغيير، وزر واحد يرجّع كل شي
- ما يشتغل بالخلفية — سكّره والإعدادات تبقى

### التحميل

[حمّل `CyberPing.exe`](https://github.com/joudsul098/cyberping/releases/latest/download/CyberPing.exe) وشغّله. ما يحتاج تنصيب.
ويندوز يعرض تحذير SmartScreen لأن الملف غير موقّع. اضغط More info ثم Run anyway.
ويطلب صلاحيات المدير لأنه يغيّر إعدادات النظام.

### الإعدادات

٢٢ إعداد في صفحتين. تحت كل واحد ثلاثة أسطر تقول **مناسب** أو **لا تشغله** —
للجهاز الضعيف والقوي واللابتوب. وثلاثة يقررها العتاد:

| الإعداد | يتفعّل فقط إذا |
|---|---|
| تعطيل SysMain | القرص SSD والذاكرة أكثر من ٨ جيجا |
| جدولة الرسوم بالعتاد | كرت شاشة من ٢٠١٩ أو أحدث |
| تعطيل تجميع المقاطعات | معالج قوي وجهاز مو لابتوب |

سبعة عليها تحذير **«لا تشغله»**، بناءً على مشاكل أبلغ عنها مستخدمون: أزرار
تعلق داخل الألعاب من إعداد لوحة المفاتيح، وتقطيع جدولة الرسوم على الكروت ٨
جيجا، وفرقعة صوت بعد رفع حد تقييد الشبكة.

### الاستعادة

زر **«استعادة إعدادات ويندوز»** يلغي كل تغيير من القيم المحفوظة، وبعدها يرجّع
أي إعداد لسا مو افتراضي لقيمة ويندوز الأصلية — فحتى بقايا أدوات ثانية تنشال.
القيم في `%LOCALAPPDATA%\CyberPing\backup.json`.

وأي إعداد يغيّره المستخدم بنفسه بعدها، الاستعادة تتركه: النسخة الاحتياطية تحفظ القيمة
اللي كتبها البرنامج مع القديمة، وتتأكد إن الحالية لسا هي قيمته قبل ما تلمسها.

`check_state.py` يقارن الحالة الحالية بالافتراضية، و`reset_to_windows.py`
يرجّع كل شي لحالة ويندوز الأصلية.

### وش ما يسويه

ما يغيّر مسار اتصالك، ما ينظّف الرام، ما يحظر ولا يفلتر أي سيرفر، وما ينشئ
قواعد جدار حماية. تحديثات ويندوز والحماية والبحث واستعادة النظام ما تنلمس.
وما يلمس أي شي يخص برامج مكافحة الغش.

### البناء

```
pip install -r requirements.txt
python main.py          # تشغيل
python build_share.py   # بناء CyberPing.exe
```

ويندوز، بايثون ٣.١٠ أو أحدث. رخصة MIT.

</div>
