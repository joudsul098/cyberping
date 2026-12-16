<div align="center">

# CyberPing

**يزيل التأخير اللي يضيفه جهازك قبل ما توصل البيانات للإنترنت**

**Removes the delay your own PC adds before anything reaches the internet**

كل إعداد مشروح · كل تغيير يرجع بزر واحد · عربي وإنجليزي

Every setting explained · Every change reversible · Arabic and English

**[العربية](#العربية)** · **[English](#english)**

<img src="docs/screenshot-network.png" width="840" alt="CyberPing">

</div>

---

## العربية

### وش هو

أداة لويندوز تضبط إعدادات النظام والشبكة اللي تضيف تأخير وقت اللعب.

مو «مسرّع إنترنت»، وما يمرّر اتصالك عبر سيرفرات. اللي يسويه إنه يشيل
الانتظار اللي يضيفه ويندوز وكرت الشبكة قبل ما تطلع الحزمة من الجهاز.

وش يميزه:

- **كل إعداد مشروح بلغة بسيطة** — وش يسوي وليش يفيد
- **يقرأ مواصفات جهازك** ويحدد المناسب تلقائياً
- **يحذّر بوضوح** من الإعدادات اللي ما تناسب جهازك، وما يفعّلها
- **يحفظ القيمة القديمة قبل أي تغيير**، وزر واحد يرجّع كل شي
- **ما يشتغل في الخلفية** — سكّره بعد التطبيق والإعدادات تبقى

### التحميل

نزّل `CyberPing.exe` من [صفحة الإصدارات](../../releases) وشغّله. ما يحتاج
تنصيب ولا بايثون.

أول تشغيل يعرض ويندوز تحذير **SmartScreen** لأن الملف مو موقّع بشهادة
مدفوعة: اضغط **More info** ثم **Run anyway**. ويطلب صلاحيات المدير لأنه
يغيّر إعدادات في النظام.

### كيف يشتغل

يقرأ المعالج وكرت الشاشة والذاكرة ونوع القرص، ويعرف إذا الجهاز لابتوب أو
مكتبي. وتحت كل إعداد ثلاثة أسطر تقول **مناسب** أو **لا تشغله**، لكل من
الجهاز الضعيف والقوي واللابتوب.

وثلاثة إعدادات يقررها العتاد مباشرة:

| الإعداد | يتفعّل فقط إذا |
|---|---|
| تعطيل SysMain | القرص SSD والذاكرة أكثر من 8 جيجا |
| جدولة الرسوم بالعتاد | كرت شاشة من 2019 أو أحدث |
| تعطيل تجميع المقاطعات | معالج قوي وجهاز مو لابتوب |

### الإعدادات

**الشبكة:** تعطيل خوارزمية Nagle · رفع حد تقييد الشبكة · تقليل حجز المعالج
لمهام الخلفية · رفع أولوية الألعاب · ضبط بروتوكول TCP · تعطيل تجميع
المقاطعات · تعطيل توفير الطاقة في منفذ الشبكة · تعطيل التحكم بالتدفق · منع
إطفاء كرت الشبكة · إيقاف رفع التحديثات للأجهزة الثانية

**النظام:** تعطيل تسجيل Game DVR · تعطيل جمع بيانات الاستخدام · إيقاف
تطبيقات الخلفية · تقليل تأثيرات الواجهة · تعطيل تسارع المؤشر · تسريع لوحة
المفاتيح · إيقاف التلميحات · تعطيل SysMain · جدولة الرسوم بالعتاد · تعطيل
خفض أداء المعالج · خطة الأداء العالي · خطة الأداء القصوى

سبعة منها عليها تحذير **«لا تشغله»** على نوع جهاز أو أكثر، بناءً على مشاكل
أبلغ عنها مستخدمون فعلاً: أزرار تعلق داخل الألعاب بسبب إعداد لوحة المفاتيح،
وتقطيع جدولة الرسوم على الكروت اللي ذاكرتها 8 جيجا أو أقل، وفرقعة صوت بعد
رفع حد تقييد الشبكة.

### الاستعادة

زر **«استعادة إعدادات ويندوز»** يشتغل على مرحلتين: يلغي كل تغيير سواه
البرنامج من القيم المحفوظة، وبعدها يرجّع أي إعداد لسا مو افتراضي لقيمة
ويندوز الأصلية — فحتى بقايا أدوات تحسين ثانية تنشال.

ويشمل كرت الشبكة وحجم الحزمة وDNS والريجستري والماوس والكيبورد والخدمات
وخطة الطاقة وTCP. القيم تنحفظ في:

```
%LOCALAPPDATA%\CyberPing\backup.json
```

**إذا غيّرت إعداداً بنفسك بعد التطبيق، الاستعادة تتركه كما هو.** البرنامج
يحفظ القيمة اللي كتبها مع القيمة القديمة، وقبل الإرجاع يتأكد إن القيمة
الحالية لسا هي اللي كتبها — عشان ما يلغي تعديلاً سويته أنت.

وفي المستودع أداتان للتحقق:

- `check_state.py` — يقرأ حالة ويندوز الحالية ويقارنها بالقيم الافتراضية
- `reset_to_windows.py` — يرجّع كل شي لحالة ويندوز الأصلية

### وش ما يسويه

- **ما يغيّر مسار اتصالك.** الأدوات اللي تسوي كذا تملك سيرفرات مستأجرة حول
  العالم. ما فيه برنامج يغيّر المسار بدونها.
- **ما ينظّف الرام.** تفريغ الذاكرة يطلّع بيانات تحتاجها اللعبة فترجع تقراها،
  والنتيجة أسوأ.
- **ما يحظر ولا يفلتر أي سيرفر**، وما ينشئ قواعد في جدار الحماية.
- **ما يعطّل** تحديثات ويندوز ولا الحماية ولا البحث ولا الطباعة ولا استعادة
  النظام.
- **ما يلمس أي شي يخص برامج مكافحة الغش** — لا VBS ولا Memory Integrity ولا
  أي حماية نواة.

### البناء من المصدر

```
pip install -r requirements.txt
python main.py
```

ولبناء ملف تنفيذي:

```
python build_share.py
```

يحتاج ويندوز وبايثون 3.10 أو أحدث. الناتج `dist\CyberPing.exe` وملف مضغوط
جاهز للمشاركة على سطح المكتب.

### الرخصة

MIT — شوف [LICENSE](LICENSE).

---

## English

### What it is

A Windows tool that fixes the system and network settings which add latency
while gaming. It is not an "internet accelerator" and it does not route your
traffic through anybody's servers. It removes the waiting that Windows and
your network card add before a packet ever leaves the machine.

What makes it different:

- **Every setting explained in plain language** — what it does and why
- **Reads your actual hardware** and selects what suits it
- **Warns clearly** about settings that do not suit your machine, and leaves
  them off
- **Saves the old value before changing anything**; one button puts it back
- **Nothing runs in the background** — close it and the settings remain

### Download

Grab `CyberPing.exe` from the [releases page](../../releases) and run it. No
installer, no Python.

On first launch Windows shows a **SmartScreen** warning because the file is
not signed with a paid certificate: click **More info**, then **Run anyway**.
It asks for administrator rights because it changes system settings.

### How it works

The app reads the processor, graphics card, memory and drive type, and
detects whether the machine is a laptop. Under every setting three lines say
**fine** or **do not use** for a weak PC, a strong PC and a laptop.

Three settings are decided by the hardware itself:

| Setting | Enabled only when |
|---|---|
| Disable SysMain | SSD and more than 8 GB of memory |
| Hardware GPU scheduling | Graphics card from 2019 or newer |
| Disable interrupt moderation | Strong processor, not a laptop |

<img src="docs/screenshot-system.png" width="840" alt="System page">

### The settings

**Network:** disable Nagle's algorithm · lift the network throttling limit ·
lower the background CPU reserve · raise the Games scheduling priority · tune
the TCP stack · disable interrupt moderation · disable Energy Efficient
Ethernet · disable flow control · stop Windows powering down the network card
· disable Windows Update peer uploading

**System:** disable Game DVR recording · disable usage data collection · stop
background apps · reduce interface animations · disable pointer acceleration ·
speed up keyboard response · turn off tips and suggestions · disable SysMain ·
hardware GPU scheduling · disable CPU power throttling · high performance
power plan · ultimate performance power plan

Seven carry a **do not use** warning on one or more machine types, based on
problems users have actually reported: keys sticking inside games from the
keyboard setting, GPU scheduling stutter on cards with 8 GB of VRAM or less,
and audio crackling after the network throttling limit is lifted.

### Undo

**Restore Windows defaults** works in two stages: it undoes every change the
app made from the saved values, then returns anything still non-default to
the value Windows ships with — so leftovers from other tuning tools go too.

That covers the network card, MTU, DNS, the registry, mouse and keyboard,
services, the power plan and the TCP stack. Values are saved in:

```
%LOCALAPPDATA%\CyberPing\backup.json
```

**If you changed a setting yourself after applying, the restore leaves it
alone.** The backup stores the value the app wrote alongside the old one, and
before restoring it checks the current value is still the one it wrote — so
your own edit is never silently undone.

Two verification tools are included:

- `check_state.py` — reads the current Windows state and compares it with the
  stock defaults
- `reset_to_windows.py` — returns everything to stock Windows

### What it does not do

- **No rerouting.** Tools that reroute own rented servers worldwide. No
  program changes your route without them.
- **No RAM cleaner.** Trimming memory evicts data the game then has to read
  back, which makes things worse.
- **No blocking or filtering** of any server, and no firewall rules.
- **Nothing disabled** that you might need: Windows Update, antivirus,
  Search, printing and System Restore are untouched.
- **Nothing anti-cheat related** — VBS, Memory Integrity and kernel
  protections are not touched.

### Build from source

```
pip install -r requirements.txt
python main.py
```

To build an executable:

```
python build_share.py
```

Requires Windows and Python 3.10 or newer. Produces `dist\CyberPing.exe` and
a shareable zip on the Desktop.

### License

MIT — see [LICENSE](LICENSE).
