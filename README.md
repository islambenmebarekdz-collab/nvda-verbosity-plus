# Verbosity Plus — الإسهاب المتقدم

An NVDA add-on providing VoiceOver-like verbosity settings for web browsing: speak content first before the element type, with a per-element announcement style. The interface follows NVDA's language (Arabic and English included).

إضافة لقارئ الشاشة NVDA تقدم إعدادات إسهاب لتصفح الويب شبيهة بإعدادات الإسهاب في VoiceOver: نطق المحتوى أولاً قبل نوع العنصر، مع نمط إعلان خاص لكل نوع. تتبع الواجهة لغة NVDA (العربية والإنجليزية متوفرتان).

## Features / الميزات

- **Content first:** speak the element's text, then its type (link, heading level 1, clickable, landmarks...). Works in say-all, arrow navigation, and quick navigation, including compound roles (a link inside a heading).
  **المحتوى أولاً:** نطق نص العنصر ثم نوعه. يعمل في القراءة المستمرة والتنقل بالأسهم والتنقل السريع، ومع الأنواع المركبة (رابط داخل عنوان).
- **Per-element announcement style** for links, headings, landmarks/regions, lists, tables, block quotes, graphics, and form fields: *speak*, *speak with altered pitch*, *short tone*, or *nothing*.
  **نمط إعلان لكل نوع عنصر:** نطق / نطق بطبقة صوت مغايرة / صوت قصير مميز / بدون إعلان.
- **Clickable** announcement toggle (covers the raw string NVDA injects directly).
  **قابل للنقر:** تشغيل/إيقاف نهائي.
- **Heading level number** toggle. **رقم مستوى العنوان:** نطق أو إخفاء.
- Applies to web pages only; **Word documents and the like are unaffected**.
  تنطبق على صفحات الويب فقط؛ **مستندات Word وأشباهها لا تتأثر**.

## Usage / الاستخدام

- Settings: NVDA+control+g → "Verbosity Plus". الإعدادات: NVDA+control+g ← «الإسهاب المتقدم».
- NVDA+alt+v: speech order · ترتيب النطق
- NVDA+alt+c: clickable · قابل للنقر
- NVDA+alt+h: heading level number · رقم مستوى العنوان
- NVDA+alt+m: landmark style · نمط المعالم

Requires NVDA 2024.1 or later. يتطلب NVDA 2024.1 فأحدث.

## Architecture / المعمارية

Based on the NVDA 2026.1.1 source (reference copies fetched from the `release-2026.1.1` GitHub tag):

1. `textInfos.TextInfo.getControlFieldSpeech` is patched — the method actually invoked by `getTextInfoSpeech` — restricted to `isinstance(self, virtualBuffers.VirtualBufferTextInfo)`, i.e. web pages only; Word is excluded by design.
2. A handler is registered on the official `speech.extensions.filter_speechSequence` extension point, through which **every** utterance passes before the synthesizer — including say-all, which keeps a direct reference to `getTextInfoSpeech` from NVDA startup and therefore bypasses any patching of it. Deferred announcements (`DeferredAnnouncement`, a `SpeechCommand` subclass) are expanded there at the end of their utterance segment (bounded by `EndUtteranceCommand`), and the raw "clickable" string that `getTextInfoSpeech` injects directly is handled there too.
3. `core.py` is pure, NVDA-free logic covered by 21 unit tests with mocks; `__init__.py` is the NVDA glue layer.

## Localization / الترجمة

Base strings are English; Arabic lives in `addon/locale/ar` (gettext + a localized `manifest.ini`). NVDA picks the language automatically from its interface language, which follows Windows by default. To add a language, copy `addon/locale/ar/LC_MESSAGES/nvda.po`, translate it, then run:

```powershell
python scripts/compile_translations.py
```

## Building / البناء

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

This compiles translations and produces `verbosityPlus-2.0.0.nvda-addon`.

## License / الترخيص

GNU General Public License v2.0 — see [LICENSE](LICENSE).
