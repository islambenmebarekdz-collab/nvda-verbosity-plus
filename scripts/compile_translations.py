# -*- coding: utf-8 -*-
"""Compile all locale/*/LC_MESSAGES/nvda.po files into nvda.mo.

A minimal .po parser + .mo writer, so no external gettext tools are needed.
Supports plain msgid/msgstr entries with multi-line strings and the
escapes \\n, \\t, \\" and \\\\ (no plural forms, no contexts).

Usage: python scripts/compile_translations.py
"""

import glob
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_UNESCAPE = {
    "\\n": "\n",
    "\\t": "\t",
    '\\"': '"',
    "\\\\": "\\",
}


def _unescape(text):
    return re.sub(
        r"\\[nt\"\\]",
        lambda m: _UNESCAPE[m.group(0)],
        text,
    )


def _extract(token):
    """Extracts the content of one quoted .po string, then unescapes it.

    The closing quote must be removed before unescaping, otherwise a
    trailing escaped quote (\\") loses its backslash and corrupts the text.
    """
    token = token.strip()
    if len(token) >= 2 and token.startswith('"') and token.endswith('"'):
        token = token[1:-1]
    return _unescape(token)


def parsePo(path):
    """Returns a dict of msgid -> msgstr (including the '' header entry)."""
    catalog = {}
    msgid = None
    msgstr = None
    current = None  # "id" or "str"

    def flush():
        if msgid is not None and msgstr is not None and msgstr != "":
            catalog[msgid] = msgstr
        elif msgid == "" and msgstr:
            catalog[msgid] = msgstr

    with open(path, "r", encoding="utf-8") as f:
        for rawLine in f:
            line = rawLine.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("msgid "):
                flush()
                msgid = _extract(line[6:])
                msgstr = None
                current = "id"
            elif line.startswith("msgstr "):
                msgstr = _extract(line[7:])
                current = "str"
            elif line.startswith('"'):
                chunk = _extract(line)
                if current == "id":
                    msgid += chunk
                elif current == "str":
                    msgstr += chunk
    flush()
    return catalog


def writeMo(catalog, path):
    """Writes a GNU gettext .mo file (little endian, no hash table)."""
    entries = sorted(catalog.items(), key=lambda kv: kv[0].encode("utf-8"))
    ids = b""
    strs = b""
    offsets = []
    for msgid, msgstr in entries:
        idBytes = msgid.encode("utf-8")
        strBytes = msgstr.encode("utf-8")
        offsets.append((len(ids), len(idBytes), len(strs), len(strBytes)))
        ids += idBytes + b"\x00"
        strs += strBytes + b"\x00"
    n = len(entries)
    keyStart = 7 * 4 + 16 * n
    valueStart = keyStart + len(ids)
    kOffsets = []
    vOffsets = []
    for idOff, idLen, strOff, strLen in offsets:
        kOffsets += [idLen, keyStart + idOff]
        vOffsets += [strLen, valueStart + strOff]
    output = struct.pack("<7I", 0x950412DE, 0, n, 7 * 4, 7 * 4 + 8 * n, 0, 0)
    output += struct.pack("<%dI" % (2 * n), *kOffsets)
    output += struct.pack("<%dI" % (2 * n), *vOffsets)
    output += ids + strs
    with open(path, "wb") as f:
        f.write(output)


def main():
    poFiles = glob.glob(os.path.join(ROOT, "addon", "locale", "*", "LC_MESSAGES", "nvda.po"))
    if not poFiles:
        print("No .po files found.")
        return 1
    for poPath in poFiles:
        catalog = parsePo(poPath)
        moPath = os.path.splitext(poPath)[0] + ".mo"
        writeMo(catalog, moPath)
        lang = poPath.split(os.sep)[-3]
        print("Compiled %s: %d messages -> %s" % (lang, len(catalog) - (1 if "" in catalog else 0), moPath))
    return 0


if __name__ == "__main__":
    sys.exit(main())
