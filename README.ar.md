<div dir="rtl">

<h1 align="center">BackOS</h1>

<p align="center"><b>لوحة مفاتيح واحدة وفأرة واحدة لجهاز Mac وجهاز Windows.</b><br>انتقل بين الشاشات بسلاسة، وبدّل بين الجهازين بـ Alt-Tab، وانقل الملفات، وشارك الحافظة. مجاني ومفتوح المصدر.</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="أحدث إصدار"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="الرخصة: GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="المنصات: macOS وWindows">
</p>

<p align="center">تفرّع مجتمعي من <a href="https://github.com/kalkman-code/beamer">Beamer</a> للمطوّر Toby George Read Kalkman (<a href="https://kalkmancode.co.uk">Kalkman Code</a>)، بُني على عمله وأُعيد إلى المجتمع برخصة GPL-3.0.<br>BackOS © 2026 GoblinPaul. أُبقيت إشعارات حقوق النشر الخاصة بالمشروع الأصلي.</p>

[English](README.md) · [Português](README.pt-BR.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Русский](README.ru.md) · [हिन्दी](README.hi.md) · **العربية** · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="BackOS على Windows: صفحة Overview مع جهاز Mac متصل على يمين الكمبيوتر">
  </picture>
</p>

## كيف يعمل

ضع جهاز Mac والكمبيوتر جنبًا إلى جنب. حرّك الفأرة خارج حافة إحدى الشاشتين فيظهر المؤشر على الجهاز الآخر.
تتبع لوحة المفاتيح المؤشر، ويعمل النسخ واللصق بين الجهازين.

## ابدأ في 3 خطوات

1. **نزّل** BackOS لكل جهاز من [صفحة الإصدارات](https://github.com/Goblinpaul/BackOS/releases/latest) (التفاصيل أدناه).
2. **افتحه على الجهازين.** يجب أن يكونا على الشبكة المحلية نفسها.
3. **اقرنهما.** على الكمبيوتر، انقر **Pair Nearby…** (أو **Enter Code…**) وأكّد الرمز الظاهر على الشاشتين. انتهى الأمر: حرّك الفأرة إلى الجهاز الآخر.

## ما يضيفه BackOS إلى Beamer

- **Alt-Tab بين الأجهزة:** اضغط Alt+Tab على الكمبيوتر لاختيار نافذة من جهاز Mac، مع صور مصغّرة اختيارية.
- **الملفات:** انسخ في مستكشف الملفات، وانقل إلى الجهاز الآخر، والصق في Finder (والعكس)، مع عرض التقدم وإمكانية الإلغاء.
- **سجل الحافظة** على الجانبين؛ ما يُنسخ من مديري كلمات المرور يوسَم بأنه حساس ولا يُخزَّن أبدًا.
- **التقاط الشاشة مع التعليق التوضيحي** وأداة انتقاء لون تنسخ القيمة السداسية عشرية.
- **إعادة اتصال أذكى:** مراقب يعثر على الجهاز الآخر مجددًا بعد تغيّر عنوان IP الخاص به.
- **واجهة بالإنجليزية والبرتغالية (البرازيل) ولغات Beamer الأخرى**، تُختار حسب لغة النظام.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="Alt-Tab بين الأجهزة: نوافذ الكمبيوتر وجهاز Mac في شبكة واحدة، وتحتها اللقطات الأخيرة">
  </picture>
  <br><sub>يعرض Alt+Tab نوافذ الجهازين في شبكة واحدة، إضافةً إلى لقطات الشاشة الأخيرة.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="إعدادات Appearance وLanguage: سمة فاتحة أو داكنة أو سمة النظام، ولغة التطبيق">
  </picture>
  <br><sub>سمة فاتحة أو داكنة تتبع Windows، واللغة التي تختارها، وتُطبَّق دون إعادة تشغيل.</sub>
</p>

## تنزيل BackOS

احصل على أحدث إصدار من [صفحة الإصدارات](https://github.com/Goblinpaul/BackOS/releases/latest).

| المنصة | الملف | ملاحظات |
|---|---|---|
| Windows 10 و11 | `BackOS-Setup.exe` | غير موقَّع برمجيًا: يعرض SmartScreen تحذيرًا. اختر **More info → Run anyway**. |
| macOS 13 أو أحدث | `BackOS.dmg` | غير موثَّق (notarised): في المرة الأولى انقر بزر الفأرة الأيمن على التطبيق واختر **Open**. ثم امنح أذونات Accessibility وInput Monitoring وScreen Recording عند طلبها. |

ثبّت BackOS على الجهازين، وافتحه على كليهما، ثم اقرنهما بالرمز الظاهر على الشاشة.
يجب أن يكون الجهازان على الشبكة المحلية نفسها. يستخدم BackOS المنافذ نفسها التي يستخدمها Beamer (TCP 24820 و
UDP 24821)، لذا أغلق Beamer قبل تشغيل BackOS.

## مفتوح المصدر

BackOS هو مساهمتنا التي نردّها إلى المجتمع. يقوم على Beamer، وكل ما أضفناه
منشور برخصة GPL-3.0 نفسها: حر للاستخدام والدراسة والتعديل والمشاركة. لا حساب، ولا
اشتراك، ولا تتبع: الطلب الوحيد إلى الإنترنت هو فحص يومي اختياري للتحديثات على
GitHub. نرحّب ببلاغات الأخطاء والأفكار وطلبات الدمج (pull requests)، بالإنجليزية أو البرتغالية.

---

التوثيق الكامل متوفر بالإنجليزية: راجع [README.md](README.md).

</div>
