# -*- coding: utf-8 -*-
# المنطق الأساسي لإضافة "الإسهاب المتقدم" — منفصل عن طبقة NVDA
# ليكون قابلاً للاختبار الآلي خارج NVDA.

import controlTypes
from speech.commands import (
    BeepCommand,
    EndUtteranceCommand,
    PitchCommand,
    SpeechCommand,
)

# أنماط الإعلان عن كل نوع عنصر (تحاكي خيارات إسهاب VoiceOver:
# Speak / Change pitch / Play tone / Do nothing)
STYLE_SPEAK = 0
STYLE_PITCH = 1
STYLE_BEEP = 2
STYLE_OFF = 3

#: مقدار رفع طبقة الصوت في نمط STYLE_PITCH
PITCH_OFFSET = 30


class DeferredAnnouncement(SpeechCommand):
    """أمر نطق صالح يحمل إعلان نوعِ عنصرٍ أُجِّل ليُنطق بعد محتوى الجملة.

    كونه SpeechCommand يجعله عنصراً مقبولاً في تسلسلات NVDA
    (يمر من logBadSequenceTypes دون تحذير)، ويُستبدل في المرشح النهائي
    filter_speechSequence قبل وصوله للمُركِّب الصوتي.
    """

    __slots__ = ("sequence",)

    def __init__(self, sequence):
        self.sequence = list(sequence)

    def __repr__(self):
        return "DeferredAnnouncement(%r)" % (self.sequence,)


def _roles(*names):
    return {
        getattr(controlTypes.Role, name)
        for name in names
        if hasattr(controlTypes.Role, name)
    }


#: أنواع العناصر القابلة للتخصيص وأدوارها في NVDA
ELEMENT_ROLES = {
    "link": _roles("LINK"),
    "heading": _roles(
        "HEADING", "HEADING1", "HEADING2", "HEADING3", "HEADING4", "HEADING5", "HEADING6",
    ),
    "landmark": _roles("LANDMARK", "REGION"),
    "list": _roles("LIST", "LISTITEM"),
    "table": _roles("TABLE"),
    "quote": _roles("BLOCKQUOTE"),
    "graphic": _roles("GRAPHIC", "FIGURE"),
    "formField": _roles(
        "EDITABLETEXT", "BUTTON", "CHECKBOX", "RADIOBUTTON", "COMBOBOX",
        "LISTBOX", "TOGGLEBUTTON", "SLIDER", "SPINBUTTON",
    ),
}

ELEMENT_KEYS = tuple(ELEMENT_ROLES)

_ROLE_TO_KEY = {role: key for key, roles in ELEMENT_ROLES.items() for role in roles}

_HEADING_ROLES = ELEMENT_ROLES["heading"]

#: تردد الصوت القصير المميز لكل نوع (نمط STYLE_BEEP)
BEEP_HZ = {
    "link": 850,
    "heading": 1100,
    "landmark": 660,
    "list": 550,
    "table": 480,
    "quote": 600,
    "graphic": 750,
    "formField": 920,
}
BEEP_LENGTH_MS = 35


def elementKey(role):
    """يعيد مفتاح نوع العنصر لدور ما، أو None إن لم يكن قابلاً للتخصيص."""
    return _ROLE_TO_KEY.get(role)


def filterAttrs(attrs, conf):
    """يرشّح خصائص حقل تحكم وفق الإعدادات قبل توليد نطقه.

    يزيل حالة "قابل للنقر" أو رقم مستوى العنوان عند تعطيلهما.
    يعيد الخصائص نفسها إن لم يلزم تعديل، أو نسخة تحافظ على صنفها.
    """
    states = attrs.get("states")
    removeClickable = (
        not conf["sayClickable"] and states and controlTypes.State.CLICKABLE in states
    )
    removeLevel = (
        not conf["sayHeadingLevel"]
        and attrs.get("role") in _HEADING_ROLES
        and attrs.get("level")
    )
    if not (removeClickable or removeLevel):
        return attrs
    # نسخ يحافظ على صنف ControlField لأن NVDA يستدعي دواله لاحقاً
    newAttrs = attrs.__class__(attrs)
    if removeClickable:
        newAttrs["states"] = {s for s in states if s != controlTypes.State.CLICKABLE}
    if removeLevel:
        newAttrs.pop("level", None)
    return newAttrs


def transform(seq, attrs, fieldType, conf):
    """يطبق نمط الإعلان و"المحتوى أولاً" على تسلسل إعلانٍ أنتجه NVDA.

    seq: التسلسل الأصلي من getControlFieldSpeech.
    يعيد التسلسل الجديد (قد يكون فارغاً، أو صوتاً، أو ملفوفاً للتأجيل).
    """
    if not seq:
        return seq
    isStart = isinstance(fieldType, str) and fieldType.startswith("start_")
    key = elementKey(attrs.get("role"))
    style = conf["style_" + key] if key else STYLE_SPEAK
    if style == STYLE_OFF:
        return []
    if style == STYLE_BEEP:
        hz = BEEP_HZ.get(key, 700)
        if isStart:
            return [BeepCommand(hz, BEEP_LENGTH_MS)]
        # صوت أخفض وأقصر عند الخروج من العنصر
        return [BeepCommand(hz * 3 // 4, BEEP_LENGTH_MS - 10)]
    out = list(seq)
    if style == STYLE_PITCH:
        out = [PitchCommand(offset=PITCH_OFFSET)] + out + [PitchCommand()]
    if conf["contentFirst"] and isStart:
        # يؤجَّل إعلان الدخول ليُنطق بعد محتوى الجملة (مثل VoiceOver)
        return [DeferredAnnouncement(out)]
    return out


def _flush(pending, result):
    for seq in pending:
        result.extend(
            item for item in seq if not isinstance(item, DeferredAnnouncement)
        )
    del pending[:]


def reorder(sequence, clickableText=None, sayClickable=True, contentFirst=False):
    """المرحلة النهائية قبل المُركِّب الصوتي (تعمل عبر filter_speechSequence).

    - يفكّ عناصر DeferredAnnouncement وينطق محتواها في نهاية جملتها
      (حدود الجمل هي أوامر EndUtteranceCommand).
    - يعالج نص "قابل للنقر" الخام الذي يضيفه getTextInfoSpeech مباشرةً
      متجاوزاً getControlFieldSpeech: حذفاً أو تأجيلاً وفق الإعدادات.
    """
    result = []
    pending = []
    for item in sequence:
        if isinstance(item, DeferredAnnouncement):
            pending.append(item.sequence)
        elif clickableText is not None and isinstance(item, str) and item == clickableText:
            if not sayClickable:
                continue
            if contentFirst:
                pending.append([item])
            else:
                result.append(item)
        elif isinstance(item, EndUtteranceCommand):
            _flush(pending, result)
            result.append(item)
        else:
            result.append(item)
    _flush(pending, result)
    return result


def stripMarkers(sequence):
    """إزالة آمنة لأي علامات تأجيل متبقية (شبكة أمان عند الأخطاء)."""
    return [item for item in sequence if not isinstance(item, DeferredAnnouncement)]
