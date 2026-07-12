# -*- coding: utf-8 -*-
# Verbosity Plus: VoiceOver-like verbosity settings for web browsing in NVDA.
#
# Architecture (based on NVDA 2026.1 source):
# 1) Patch textInfos.TextInfo.getControlFieldSpeech (the method actually
#    invoked by getTextInfoSpeech), restricted to VirtualBufferTextInfo,
#    i.e. web pages only; Word documents and the like are never touched.
# 2) Register a handler on the official filter_speechSequence extension
#    point, through which every speech sequence passes before reaching the
#    synthesizer - including say-all, which bypasses any patching of
#    getTextInfoSpeech because it keeps a direct reference to it from NVDA
#    startup.

import wx

import addonHandler
import api
import config
import controlTypes
import globalPluginHandler
from gui import guiHelper
from gui.settingsDialogs import NVDASettingsDialog, SettingsPanel
from logHandler import log
from scriptHandler import script
from speech.extensions import filter_speechSequence
import textInfos
import ui
import virtualBuffers

from . import core

try:
    addonHandler.initTranslation()
except Exception:
    def _(text):
        return text

CONF_SECTION = "verbosityPlus"

_STYLE_SPEC = "integer(default=0, min=0, max=3)"
config.conf.spec[CONF_SECTION] = {
    "contentFirst": "boolean(default=True)",
    "sayClickable": "boolean(default=True)",
    "sayHeadingLevel": "boolean(default=True)",
    "style_link": _STYLE_SPEC,
    "style_heading": _STYLE_SPEC,
    "style_landmark": _STYLE_SPEC,
    "style_list": _STYLE_SPEC,
    "style_table": _STYLE_SPEC,
    "style_quote": _STYLE_SPEC,
    "style_graphic": _STYLE_SPEC,
    "style_formField": _STYLE_SPEC,
}

#: Announcement style names as shown in the UI and spoken messages.
STYLE_LABELS = (
    # Translators: An element announcement style.
    _("Speak"),
    # Translators: An element announcement style.
    _("Speak with altered pitch"),
    # Translators: An element announcement style.
    _("Short tone"),
    # Translators: An element announcement style.
    _("No announcement"),
)

#: Element type labels for the settings panel.
ELEMENT_LABELS = (
    # Translators: Label of an element style chooser in the settings panel.
    ("link", _("Links:")),
    # Translators: Label of an element style chooser in the settings panel.
    ("heading", _("Headings:")),
    # Translators: Label of an element style chooser in the settings panel.
    ("landmark", _("Landmarks and regions:")),
    # Translators: Label of an element style chooser in the settings panel.
    ("list", _("Lists and list items:")),
    # Translators: Label of an element style chooser in the settings panel.
    ("table", _("Tables:")),
    # Translators: Label of an element style chooser in the settings panel.
    ("quote", _("Block quotes:")),
    # Translators: Label of an element style chooser in the settings panel.
    ("graphic", _("Graphics:")),
    # Translators: Label of an element style chooser in the settings panel.
    ("formField", _("Form fields (buttons, edit fields...):")),
)


def _conf():
    return config.conf[CONF_SECTION]


_origGetControlFieldSpeech = None


def _patchedGetControlFieldSpeech(
    self,
    attrs,
    ancestorAttrs,
    fieldType,
    formatConfig=None,
    extraDetail=False,
    reason=None,
):
    orig = _origGetControlFieldSpeech
    # Web pages only (browsers and browser-based apps); Word, Excel and
    # other documents fall through to the original untouched.
    if not isinstance(self, virtualBuffers.VirtualBufferTextInfo):
        return orig(self, attrs, ancestorAttrs, fieldType, formatConfig, extraDetail, reason)
    conf = _conf()
    try:
        fAttrs = core.filterAttrs(attrs, conf)
    except Exception:
        log.error("verbosityPlus: filterAttrs failed", exc_info=True)
        fAttrs = attrs
    seq = orig(self, fAttrs, ancestorAttrs, fieldType, formatConfig, extraDetail, reason)
    try:
        return core.transform(seq, fAttrs, fieldType, conf)
    except Exception:
        log.error("verbosityPlus: transform failed", exc_info=True)
        return seq


def _focusInVirtualBuffer():
    try:
        focus = api.getFocusObject()
        return isinstance(focus.treeInterceptor, virtualBuffers.VirtualBuffer)
    except Exception:
        return False


def _speechFilter(value):
    """Applied to every utterance before the synthesizer (say-all included)."""
    try:
        conf = _conf()
        clickableText = None
        if _focusInVirtualBuffer():
            clickableText = controlTypes.State.CLICKABLE.displayString
        return core.reorder(
            value,
            clickableText=clickableText,
            sayClickable=conf["sayClickable"],
            contentFirst=conf["contentFirst"],
        )
    except Exception:
        log.error("verbosityPlus: speech filter failed", exc_info=True)
        try:
            return core.stripMarkers(value)
        except Exception:
            return value


def _applyPatches():
    global _origGetControlFieldSpeech
    if _origGetControlFieldSpeech is not None:
        return
    _origGetControlFieldSpeech = textInfos.TextInfo.getControlFieldSpeech
    textInfos.TextInfo.getControlFieldSpeech = _patchedGetControlFieldSpeech
    filter_speechSequence.register(_speechFilter)


def _removePatches():
    global _origGetControlFieldSpeech
    if _origGetControlFieldSpeech is None:
        return
    try:
        filter_speechSequence.unregister(_speechFilter)
    except Exception:
        pass
    # Only restore if the patch is still ours (be kind to other add-ons).
    if textInfos.TextInfo.getControlFieldSpeech is _patchedGetControlFieldSpeech:
        textInfos.TextInfo.getControlFieldSpeech = _origGetControlFieldSpeech
    _origGetControlFieldSpeech = None


class VerbosityPlusPanel(SettingsPanel):
    # Translators: Title of the add-on's category in NVDA settings.
    title = _("Verbosity Plus")

    def makeSettings(self, settingsSizer):
        helper = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)
        conf = _conf()
        note = wx.StaticText(
            self,
            # Translators: Note shown at the top of the settings panel.
            label=_("These settings apply to web browsing only; Word documents and the like are unaffected."),
        )
        helper.addItem(note)
        self.contentFirstCheck = helper.addItem(
            wx.CheckBox(
                self,
                # Translators: Label of a checkbox in the settings panel.
                label=_("Speak content first, then element type (like VoiceOver)"),
            )
        )
        self.contentFirstCheck.SetValue(conf["contentFirst"])
        self.clickableCheck = helper.addItem(
            # Translators: Label of a checkbox in the settings panel.
            wx.CheckBox(self, label=_('Announce "clickable"'))
        )
        self.clickableCheck.SetValue(conf["sayClickable"])
        self.headingLevelCheck = helper.addItem(
            # Translators: Label of a checkbox in the settings panel.
            wx.CheckBox(self, label=_("Speak heading level number"))
        )
        self.headingLevelCheck.SetValue(conf["sayHeadingLevel"])
        self.styleChoices = {}
        for key, label in ELEMENT_LABELS:
            choice = helper.addLabeledControl(label, wx.Choice, choices=list(STYLE_LABELS))
            choice.SetSelection(conf["style_" + key])
            self.styleChoices[key] = choice

    def onSave(self):
        conf = _conf()
        conf["contentFirst"] = self.contentFirstCheck.IsChecked()
        conf["sayClickable"] = self.clickableCheck.IsChecked()
        conf["sayHeadingLevel"] = self.headingLevelCheck.IsChecked()
        for key, choice in self.styleChoices.items():
            conf["style_" + key] = choice.GetSelection()


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    # Translators: Name of the add-on's category in the input gestures dialog.
    scriptCategory = _("Verbosity Plus")

    def __init__(self):
        super(GlobalPlugin, self).__init__()
        _applyPatches()
        NVDASettingsDialog.categoryClasses.append(VerbosityPlusPanel)

    def terminate(self):
        _removePatches()
        try:
            NVDASettingsDialog.categoryClasses.remove(VerbosityPlusPanel)
        except ValueError:
            pass
        super(GlobalPlugin, self).terminate()

    @script(
        # Translators: Description of a command in the input gestures dialog.
        description=_("Toggle between default speech order and content-first"),
        gesture="kb:NVDA+alt+v",
    )
    def script_toggleContentFirst(self, gesture):
        newVal = not _conf()["contentFirst"]
        _conf()["contentFirst"] = newVal
        ui.message(
            # Translators: Announced when switching speech order modes.
            _("Content first") if newVal else _("Default order")
        )

    @script(
        # Translators: Description of a command in the input gestures dialog.
        description=_('Toggle the "clickable" announcement'),
        gesture="kb:NVDA+alt+c",
    )
    def script_toggleClickable(self, gesture):
        newVal = not _conf()["sayClickable"]
        _conf()["sayClickable"] = newVal
        ui.message(
            # Translators: Announced when toggling the clickable announcement.
            _("Clickable announcement on") if newVal else _("Clickable announcement off")
        )

    @script(
        # Translators: Description of a command in the input gestures dialog.
        description=_("Toggle speaking of heading level number"),
        gesture="kb:NVDA+alt+h",
    )
    def script_toggleHeadingLevel(self, gesture):
        newVal = not _conf()["sayHeadingLevel"]
        _conf()["sayHeadingLevel"] = newVal
        ui.message(
            # Translators: Announced when toggling heading level numbers.
            _("Heading level on") if newVal else _("Heading level off")
        )

    @script(
        # Translators: Description of a command in the input gestures dialog.
        description=_("Cycle landmark announcement styles (speak, altered pitch, tone, none)"),
        gesture="kb:NVDA+alt+m",
    )
    def script_cycleLandmarkStyle(self, gesture):
        newVal = (_conf()["style_landmark"] + 1) % len(STYLE_LABELS)
        _conf()["style_landmark"] = newVal
        # Translators: Announced when cycling landmark styles; {style} is the new style name.
        ui.message(_("Landmarks: {style}").format(style=STYLE_LABELS[newVal]))
