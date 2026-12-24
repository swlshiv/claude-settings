#!/usr/bin/env python3
"""Source and workbook checks for Excel repos. Reads files only: no Excel, no Office, standard library.

Run:  python3 excel_checks.py [--root DIR] [--checks id,id]
Scans *.bas *.cls *.frm (macro source) and *.xlsx *.xlsm (workbooks) under root, skipping .git and Excel's
`~$` lock files. One line per hit: `path:line: <check-id>: detail` for source, and
`path: <check-id>: sheet | object | detail` for a workbook. The last line is
`EXCEL CHECKS VERDICT PASS|FAIL|UNKNOWN: ...`.
Exit: 0 = PASS (a WARN prints and is counted, and does not fail), 1 = FAIL (at least one ERROR hit),
      2 = UNKNOWN (a file or folder that cannot be read, a workbook that is not a package, or a crash). A FAIL outranks an
      UNKNOWN, and an UNKNOWN is never a PASS. No Excel file at all is a PASS that says "nothing to check".

Checks (each hit is an ERROR unless the a11y list below says WARN):
  ascii-source        a byte above 127 in macro source, comments included, a UTF-8 byte order mark too. The editor
                      reads imported source in the ANSI code page, so UTF-8 text turns to junk. One hit per line.
  option-explicit     no `Option Explicit` code line before the first declaration or procedure. A form or class
                      header block and `Attribute` lines come before it.
  reserved-names      a VBA reserved word as a declared name: a Sub, Function or Property name; a parameter; a
                      Dim, Const, Static, ReDim or module-level Public/Private/Global/Friend name; a For or For
                      Each variable. Case-blind. A parameter named `Tab` hung Excel.
  glyphs              Wingdings, Webdings, Symbol or Marlett: a string that starts with the font name (Symbol only
                      in a statement that sets a font name: it names Font, has `Name:=`, or assigns a `.Name`
                      member, because "Symbol" is also an ordinary word), a
                      ChrW(n) literal in the private-use area 0xE000-0xF8FF (where Wingdings maps), or such a
                      font name in a workbook's xl/styles.xml. Only marks that both Calibri and Segoe UI have.
  sumproduct-iferror  an IFERROR( call anywhere inside a SUMPRODUCT( call, which returns 0 silently. Read from
                      workbook formulas and from the string literals of one VBA statement (joined; a formula built
                      across statements is not read).
  a11y-alt-text, a11y-table-header, a11y-red-only-negative             ERROR
  a11y-table-structure, a11y-sheet-name, a11y-hyperlink-text, a11y-contrast   WARN
                      Microsoft's accessibility checker rules that fit a workbook, read from its XML. The
                      checker itself has no COM entry that returns its result.
                      alt-text: a chart, picture, group or shape with no `descr` (and no text of its own), or a
                      `descr` that is a file name. table-header: an Excel Table with its header row off.
                      red-only-negative: a number format that shows a negative in [Red] with no minus sign and
                      no parenthesis. table-structure: a merged cell inside an Excel Table. sheet-name: a default
                      name ("Sheet1"), a blank name, or a sheet with no content. hyperlink-text: link text that
                      is empty or is the address. contrast: a font and fill pair under 4.5:1 (3:1 for large text),
                      read from each named cell style and each cell format a cell with a value uses.

A workbook that holds xl/vbaProject.bin prints a note line `path: note: vbaProject.bin not read; ...`. A note is
counted in the verdict line and does not fail the run.

NAMED LIMITS (a clean verdict does not cover them):
  macros: the compiled project inside an .xlsm (xl/vbaProject.bin) is not scanned; only exported .bas, .cls and
    .frm text is. Keep the macro text in git, as the kit's ruling says, and the source checks read it.
  glyphs: whether a ChrW code outside 0xE000-0xF8FF exists in both Calibri and Segoe UI; a ChrW argument that is
    not one literal number; a font named in a chart, a drawing or rich text.
  reserved-names: names inside Type and Enum blocks, Event names, and `[bracketed]` names. `Name` is deliberately
    not in RESERVED: `Property Get Name` is legal and common in a class.
  sumproduct-iferror: formulas outside a cell's <f> (defined names, conditional formats, validation); in VBA,
    only the string literals of one statement are joined, with no variables between them, so a formula built
    across statements is not read, and a prose string that holds both words can read as a hit.
  a11y: conditional-format colours, a cell block that is not an Excel Table, form-control and ActiveX alt text,
    the IRM-protected package (it exits 2), text colour inside a chart or shape, reading order. Colours use the
    WCAG relative-luminance ratio; a gradient or pattern fill reads as white; a [ColorN] negative is not read as
    red; a `_-` skip-width minus counts as a shown minus. INFO notes (hidden, decorative, merges outside a Table)
    are not printed.
"""
import argparse
import colorsys
import collections
import functools
import io
import os
import posixpath
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

NS_M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
REL_SHEET_KINDS = ("worksheet", "chartsheet", "dialogsheet", "macrosheet")

SOURCE_EXT = (".bas", ".cls", ".frm")
BOOK_EXT = (".xlsx", ".xlsm")

# Microsoft's reserved identifiers for VBA (MS-VBAL 3.3.5.2: statement, marker and operator keywords, reserved
# names, special forms, literals, implementation and future reservations), the intrinsic type names, and Tab.
# `Name` is left out on purpose: `Property Get Name` is legal and common in a class, so it would cry wolf.
RESERVED = frozenset("""
    abs addressof and any array as attribute boolean byref byte byval call case cbool cbyte ccur cdate cdbl cdecl
    cdec cint circle clng clnglng clngptr close const csng cstr currency cvar cverr date debug decimal declare
    defbool defbyte defcur defdate defdbl defdec defint deflng deflnglng deflngptr defobj defsng defstr defvar dim
    do double doevents each else elseif empty end endif enum eqv erase event exit false fix for friend function
    get global gosub goto if imp implements in input inputb int integer is lbound len lenb let like lineinput lock
    long longlong longptr loop lset me mod new next not nothing null object on open option optional or paramarray
    preserve print private pset public put raiseevent redim rem resume return rset scale seek select set sgn shared
    single spc static stop string sub tab then to true type typeof ubound unlock until variant vb_base vb_control
    vb_creatable vb_customizable vb_description vb_exposed vb_ext_key vb_globalnamespace vb_helpid vb_invoke_func
    vb_invoke_property vb_invoke_propertyput vb_invoke_propertyputref vb_memberflags vb_name vb_predeclaredid
    vb_procdata vb_templatederived vb_usermemid vb_vardescription vb_varhelpid vb_varmemberflags
    vb_varprocdata vb_varusermemid wend while with withevents write xor
""".split())

GLYPH_FONTS = ("wingdings", "webdings", "symbol", "marlett")
PUA_LOW, PUA_HIGH = 0xE000, 0xF8FF

SOURCE_CHECK_IDS = ("ascii-source", "option-explicit", "reserved-names", "glyphs", "sumproduct-iferror")
A11Y_SEVERITY = {
    "a11y-alt-text": "ERROR", "a11y-table-header": "ERROR", "a11y-red-only-negative": "ERROR",
    "a11y-table-structure": "WARN", "a11y-sheet-name": "WARN", "a11y-hyperlink-text": "WARN",
    "a11y-contrast": "WARN",
}
WORKBOOK_ONLY_IDS = tuple(A11Y_SEVERITY)
ALL_CHECK_IDS = SOURCE_CHECK_IDS + WORKBOOK_ONLY_IDS
BOOK_CHECK_IDS = ("glyphs", "sumproduct-iferror") + WORKBOOK_ONLY_IDS


def q(ns, tag):
    return "{%s}%s" % (ns, tag)


def local(tag):
    return tag.rsplit("}", 1)[-1]


# ---------- VBA source: one tokenizer for every source check ----------
BOM = b"\xef\xbb\xbf"
NUMBER = re.compile(r"&[Hh][0-9A-Fa-f]+[&%^]?|&[Oo][0-7]+[&%^]?|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?[&%!#@^]?")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
BRACKETED = re.compile(r"\[[^\]\n]*\]")
LINE_TAIL = re.compile(r"[ \t]*\n")


def _lines_of(data):
    """The lines of a source file as the checks number them: CRLF, CR and LF each end one line."""
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n").split(b"\n")


def _skip_header(lines):
    """Index of the first line after a form or class header (VERSION line, Begin..End blocks, Attribute lines).

    The header holds property text such as `Caption = "..."` that is data, not code.
    """
    depth = 0
    for i, raw in enumerate(lines):
        low = raw.strip().lower()
        if depth == 0 and (not low or low.startswith(b"version ") or low.startswith(b"'")):
            continue
        if low == b"begin" or low.startswith(b"begin "):
            depth += 1
        elif depth > 0:
            if low == b"end":
                depth -= 1
        else:
            return i
    return len(lines)


def _tokenize(text, first_line):
    """Statements of VBA text, each a list of (kind, value, line).

    kind is id, str (value is decoded: `""` is `"`), num or op. A statement ends at a newline or a `:` that is
    not part of `:=`. A comment (`'` or a statement-leading Rem) and a `_` line continuation are read the way
    the VBE reads them, so a quote inside a string or comment never opens a string or comment.
    """
    stmts, cur = [], []
    i, n, line = 0, len(text), first_line

    def flush():
        if cur:
            stmts.append(list(cur))
            del cur[:]

    while i < n:
        ch = text[i]
        if ch == "\n":
            flush()
            line += 1
            i += 1
        elif ch in " \t\f\v":
            i += 1
        elif ch == "'":
            i = text.find("\n", i)
            i = n if i < 0 else i
        elif ch == '"':
            buf, j = [], i + 1
            while j < n and text[j] != "\n":
                if text[j] == '"':
                    if text[j + 1:j + 2] == '"':
                        buf.append('"')
                        j += 2
                        continue
                    break
                buf.append(text[j])
                j += 1
            cur.append(("str", "".join(buf), line))
            i = j + 1 if j < n and text[j] == '"' else j
        elif ch == ":":
            if text[i + 1:i + 2] == "=":
                cur.append(("op", ":=", line))
                i += 2
            else:
                flush()
                i += 1
        else:
            m = BRACKETED.match(text, i) if ch == "[" else None
            if m:
                cur.append(("id", m.group(0), line))
                i = m.end()
                continue
            m = IDENT.match(text, i)
            if m:
                word = m.group(0)
                tail = LINE_TAIL.match(text, m.end())
                if word == "_" and tail:
                    line += 1
                    i = tail.end()
                    continue
                if word.lower() == "rem" and not cur:
                    i = text.find("\n", i)
                    i = n if i < 0 else i
                    continue
                cur.append(("id", word, line))
                i = m.end()
                continue
            prev_operand = bool(cur) and (cur[-1][0] in ("id", "num", "str") or _is_op(cur[-1], ")"))
            m = NUMBER.match(text, i)
            if m and not (text[i] == "&" and prev_operand):
                cur.append(("num", m.group(0), line))
                i = m.end()
                continue
            cur.append(("op", ch, line))
            i += 1
    flush()
    return stmts


@functools.lru_cache(maxsize=4)
def statements(data):
    """The code statements of a source file (bytes), after its form or class header."""
    if data.startswith(BOM):
        data = data[len(BOM):]
    lines = _lines_of(data)
    start = _skip_header(lines)
    text = b"\n".join(lines[start:]).decode("latin-1")
    return _tokenize(text, start + 1)


def _word(tok):
    return tok[1].lower() if tok[0] == "id" else ""


def _is_op(tok, text):
    return tok[0] == "op" and tok[1] == text


def num_value(text):
    """The integer a VBA number token holds, or None for a float or anything unreadable."""
    t = text.rstrip("&%!#@^")
    try:
        if t[:2].lower() == "&h":
            return int(t[2:], 16)
        if t[:2].lower() == "&o":
            return int(t[2:], 8)
        return int(t)
    except ValueError:
        return None


# ---------- source checks: each takes the file's bytes and returns [(line_no, detail)] ----------
def check_ascii_source(data):
    hits = []
    for i, raw in enumerate(_lines_of(data), 1):
        bad = [(k, b) for k, b in enumerate(raw) if b > 127]
        if not bad:
            continue
        if i == 1 and raw.startswith(BOM):
            hits.append((i, "UTF-8 byte order mark; save the file as ANSI, plain ASCII"))
        else:
            col, byte = bad[0]
            hits.append((i, "non-ASCII byte 0x%02X at column %d; macro source holds ASCII, glyphs come from ChrW" % (byte, col + 1)))
    return hits


def check_option_explicit(data):
    first_code = None
    for st in statements(data):
        head = _word(st[0]) or st[0][1]
        if head in ("attribute", "#"):
            continue
        if head == "option":
            if len(st) > 1 and _word(st[1]) == "explicit":
                if first_code is None:
                    return []
                return [(st[0][2], "Option Explicit comes after the code at line %d; it must come first" % first_code)]
            continue
        if first_code is None:
            first_code = st[0][2]
    return [(None, "no Option Explicit before the first declaration or procedure")]


def _split_top(toks):
    """Split tokens at the commas that sit outside every parenthesis."""
    segs, seg, depth = [], [], 0
    for tok in toks:
        if _is_op(tok, "("):
            depth += 1
        elif _is_op(tok, ")"):
            depth -= 1
        if depth == 0 and _is_op(tok, ","):
            segs.append(seg)
            seg = []
        else:
            seg.append(tok)
    segs.append(seg)
    return segs


def _proc_params(st, j):
    """Parameter name tokens of the (...) list after index j in a Sub, Function or Property statement."""
    k = j
    while k < len(st) and not _is_op(st[k], "("):
        k += 1
    inner, depth = [], 0
    for tok in st[k:]:
        if _is_op(tok, "("):
            depth += 1
            if depth == 1:
                continue
        elif _is_op(tok, ")"):
            depth -= 1
            if depth == 0:
                break
        inner.append(tok)
    names = []
    for seg in _split_top(inner):
        rest = [t for t in seg if _word(t) not in ("optional", "byval", "byref", "paramarray")]
        if rest and rest[0][0] == "id":
            names.append((rest[0], "parameter"))
    return names


def _var_names(st, start, what):
    """Names in a declarator list (`a As Long, b(1 To 3), c = 1`) that starts at index start."""
    names = []
    for seg in _split_top(st[start:]):
        rest = [t for t in seg if _word(t) not in ("withevents", "preserve")]
        if rest and rest[0][0] == "id":
            names.append((rest[0], what))
    return names


def declared_names(st):
    """[(token, role)] for each name that one statement declares."""
    n = len(st)

    def w(k):
        return _word(st[k]) if k < n else ""

    i, scoped = 0, False
    while w(i) in ("public", "private", "friend", "global"):
        i += 1
        scoped = True
    if w(i) == "static" and w(i + 1) in ("sub", "function", "property"):
        i += 1
    if w(i) == "declare":
        i += 1
        while w(i) == "ptrsafe":
            i += 1
    word = w(i)
    if word in ("sub", "function"):
        names = [(st[i + 1], word)] if i + 1 < n and st[i + 1][0] == "id" else []
        return names + _proc_params(st, i + 2)
    if word == "property":
        names = [(st[i + 2], "property")] if i + 2 < n and st[i + 2][0] == "id" else []
        return names + _proc_params(st, i + 3)
    if word in ("dim", "const", "static", "redim"):
        return _var_names(st, i + 1, word)
    if word == "for":
        j = i + 2 if w(i + 1) == "each" else i + 1
        if j < n and st[j][0] == "id" and not (j + 1 < n and st[j + 1][1] in (".", "(")):
            return [(st[j], "For Each variable" if w(i + 1) == "each" else "For variable")]
        return []
    if scoped and word not in ("type", "enum", "event", "implements"):
        return _var_names(st, i, "variable")
    return []


def check_reserved_names(data):
    hits = []
    for st in statements(data):
        for tok, role in declared_names(st):
            if tok[1].lower() in RESERVED:
                hits.append((tok[2], '"%s" is a VBA reserved word, used as a %s name' % (tok[1], role)))
    return hits


def glyph_family(name):
    """The glyph font a name is, or starts as a word with, or None."""
    low = name.strip().lower()
    return next((f for f in GLYPH_FONTS if low.startswith(f) and not low[len(f):len(f) + 1].isalpha()), None)


def is_glyph_font(name):
    return glyph_family(name) is not None


def sets_font_name(st):
    """True when a statement sets a font name: it names Font, has `Name:=`, or assigns to a `.Name` member."""
    words = [_word(t) for t in st]
    if "font" in words:
        return True
    eq = next((k for k, t in enumerate(st) if _is_op(t, "=")), len(st))
    for k, t in enumerate(st):
        if words[k] == "name" and ((k + 1 < len(st) and _is_op(st[k + 1], ":=")) or (k > 0 and _is_op(st[k - 1], ".") and k < eq)):
            return True
    return False


def _chrw_literal(st, k):
    """(code, text) of the one number in `ChrW(n)` / `ChrW$(-n)` whose name token is st[k], else None."""
    j = k + 1
    if j < len(st) and _is_op(st[j], "$"):
        j += 1
    if j >= len(st) or not _is_op(st[j], "("):
        return None
    arg = st[j + 1:]
    sign = 1
    if arg and _is_op(arg[0], "-"):
        sign, arg = -1, arg[1:]
    if len(arg) < 2 or arg[0][0] != "num" or not _is_op(arg[1], ")"):
        return None
    value = num_value(arg[0][1])
    if value is None:
        return None
    value *= sign
    if -32768 <= value < 0:  # ChrW reads a negative Integer as the same 16 bits
        value += 65536
    return value, ("-" if sign < 0 else "") + arg[0][1]


def check_glyphs_source(data):
    hits = []
    for st in statements(data):
        for k, tok in enumerate(st):
            family = glyph_family(tok[1]) if tok[0] == "str" else None
            # "Symbol" is also an ordinary word, so it is a glyph font only where the statement sets a font name
            if family and (family != "symbol" or sets_font_name(st)):
                hits.append((tok[2], 'glyph font "%s"; use only marks that Calibri and Segoe UI both have' % tok[1]))
            elif _word(tok) == "chrw":
                lit = _chrw_literal(st, k)
                if lit and PUA_LOW <= lit[0] <= PUA_HIGH:
                    hits.append((tok[2], "ChrW(%s) is in the private-use area (0x%04X), where Wingdings maps"
                                 % (lit[1], lit[0])))
    return hits


def check_sumproduct_iferror_source(data):
    hits = []
    for st in statements(data):
        lits = [t for t in st if t[0] == "str"]
        if not lits:
            continue
        joined, spans = "", []
        for t in lits:
            spans.append((len(joined), t[2]))
            joined += t[1]
        pos = iferror_in_sumproduct(joined)
        if pos is not None:
            line = [ln for start, ln in spans if start <= pos][-1]
            hits.append((line, "IFERROR inside SUMPRODUCT returns 0 silently: %s" % _snippet(joined)))
    return hits


# ---------- formula scanner ----------
FUNC_CALL = re.compile(r"((?:_xl[a-z]*\.)?[A-Za-z_][A-Za-z0-9_.]*)\s*\(")


def iferror_in_sumproduct(formula):
    """Offset of the first IFERROR( call that sits inside a SUMPRODUCT( call, or None.

    Strings ("..." with "" escapes), quoted sheet names ('...') and bracketed table references are skipped, so
    parentheses and function names inside them count for nothing.
    """
    stack = []  # one entry per open paren: True when that paren opens a SUMPRODUCT call
    i, n = 0, len(formula)
    while i < n:
        ch = formula[i]
        if ch in "\"'":
            i += 1
            while i < n:
                if formula[i] == ch:
                    if formula[i + 1:i + 2] == ch:
                        i += 2
                        continue
                    break
                i += 1
            i += 1
        elif ch == "[":
            depth = 0
            while i < n:
                if formula[i] == "[":
                    depth += 1
                elif formula[i] == "]":
                    depth -= 1
                    if depth == 0:
                        break
                i += 1
            i += 1
        elif ch == "(":
            stack.append(False)
            i += 1
        elif ch == ")":
            if stack:
                stack.pop()
            i += 1
        else:
            at_word_start = (ch.isalpha() or ch == "_") and (i == 0 or not (formula[i - 1].isalnum() or formula[i - 1] in "_."))
            m = FUNC_CALL.match(formula, i) if at_word_start else None
            if m:
                name = m.group(1).lower().rsplit(".", 1)[-1]
                if name == "iferror" and any(stack):
                    return i
                stack.append(name == "sumproduct")
                i = m.end()
            else:
                i += 1
    return None


def _snippet(text, limit=80):  # time-pinned-ok: only cuts the printed excerpt, no verdict reads it
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 3] + "..."


SOURCE_CHECKS = {
    "ascii-source": check_ascii_source,
    "option-explicit": check_option_explicit,
    "reserved-names": check_reserved_names,
    "glyphs": check_glyphs_source,
    "sumproduct-iferror": check_sumproduct_iferror_source,
}


# ---------- colours (accessibility) ----------
# Excel's default indexed palette (ECMA-376 18.8.27). 64 is the system foreground, 65 the system background.
INDEXED = (
    "000000 FFFFFF FF0000 00FF00 0000FF FFFF00 FF00FF 00FFFF "
    "000000 FFFFFF FF0000 00FF00 0000FF FFFF00 FF00FF 00FFFF "
    "800000 008000 000080 808000 800080 008080 C0C0C0 808080 "
    "9999FF 993366 FFFFCC CCFFFF 660066 FF8080 0066CC CCCCFF "
    "000080 FF00FF FFFF00 00FFFF 800080 800000 008080 0000FF "
    "00CCFF CCFFFF CCFFCC FFFF99 99CCFF FF99CC CC99FF FFCC99 "
    "3366FF 33CCCC 99CC00 FFCC00 FF9900 FF6600 666699 969696 "
    "003366 339966 003300 333300 993300 993366 333399 333333"
).split()
DEFAULT_SHEET = re.compile(r"^(sheet|chart|dialog|macro)\s*\d+$", re.I)
FILE_NAME_ALT = re.compile(r"\.(png|jpe?g|gif|bmp|tiff?|svg|emf|wmf|xlsx?m?|docx?|pptx?|pdf|csv)\s*$", re.I)
URL_LIKE = re.compile(r"^\s*(https?://|ftp://|mailto:|www\.|file:|\\\\)", re.I)


def _hex_to_rgb(h):
    h = h[-6:]
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def apply_tint(rgb, tint):
    """Excel's tint on an RGB triple: lightness moves toward white (tint > 0) or black (tint < 0)."""
    if not tint:
        return rgb
    h, lum, s = colorsys.rgb_to_hls(*(c / 255.0 for c in rgb))
    lum = lum * (1 + tint) if tint < 0 else lum * (1 - tint) + tint
    return tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, max(0.0, min(1.0, lum)), s))


def luminance(rgb):
    def ch(c):
        c /= 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def hexstr(rgb):
    return "#%02x%02x%02x" % rgb


# ---------- package reading ----------
def rels_of(z, part):
    """The relationships of a part: {rId: (type suffix, resolved target part, mode)}."""
    d, base = posixpath.split(part)
    path = posixpath.join(d, "_rels", base + ".rels")
    out = {}
    if path not in z.namelist():
        return out
    for r in ET.fromstring(z.read(path)):
        target = r.get("Target", "")
        if r.get("TargetMode") != "External":
            target = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(d, target))
        out[r.get("Id")] = (r.get("Type", "").rsplit("/", 1)[-1], target, r.get("TargetMode"))
    return out


def load_theme(z):
    """The 12 theme colours in the order a `theme="n"` index reads them."""
    names = [n for n in z.namelist() if n.startswith("xl/theme/") and n.endswith(".xml")]
    if not names:
        return None
    scheme = None
    for el in ET.fromstring(z.read(sorted(names)[0])).iter():
        if local(el.tag) == "clrScheme":
            scheme = el
            break
    if scheme is None:
        return None
    by = {}
    for c in scheme:
        inner = c[0] if len(c) else None
        if inner is None:
            continue
        by[local(c.tag)] = inner.get("val") if local(inner.tag) == "srgbClr" else inner.get("lastClr")
    order = ["lt1", "dk1", "lt2", "dk2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"]
    try:
        return [_hex_to_rgb(by[k]) for k in order]
    except (KeyError, TypeError):
        return None


class Styles:
    def __init__(self, z):
        self.theme = load_theme(z)
        root = ET.fromstring(z.read("xl/styles.xml"))
        self.palette = [_hex_to_rgb(h) for h in INDEXED]
        colors = root.find(q(NS_M, "colors"))
        if colors is not None:
            ic = colors.find(q(NS_M, "indexedColors"))
            if ic is not None:
                self.palette = [_hex_to_rgb(c.get("rgb")) for c in ic]
        self.numfmt = {int(n.get("numFmtId")): n.get("formatCode", "")
                       for n in root.iter(q(NS_M, "numFmt"))}
        self.fonts = [self._font(f) for f in self._kids(root, "fonts")]
        self.fills = [self._fill(f) for f in self._kids(root, "fills")]
        self.xfs = [self._xf(x) for x in self._kids(root, "cellXfs")]
        self.style_xfs = [self._xf(x) for x in self._kids(root, "cellStyleXfs")]
        self.named = [(c.get("name", ""), int(c.get("xfId", "0"))) for c in self._kids(root, "cellStyles")]

    @staticmethod
    def _kids(root, name):
        el = root.find(q(NS_M, name))
        return list(el) if el is not None else []

    def _font(self, f):
        sz, bold, color = 11.0, False, None
        for ch in f:
            t = local(ch.tag)
            if t == "sz":
                sz = float(ch.get("val", "11"))
            elif t == "b":
                bold = ch.get("val", "1") not in ("0", "false")
            elif t == "color":
                color = dict(ch.attrib)
        return {"sz": sz, "bold": bold, "color": color}

    def _fill(self, f):
        pf = f.find(q(NS_M, "patternFill"))
        if pf is None or pf.get("patternType") != "solid":
            return None
        fg = pf.find(q(NS_M, "fgColor"))
        return dict(fg.attrib) if fg is not None else None

    @staticmethod
    def _xf(x):
        return {"font": int(x.get("fontId", "0")), "fill": int(x.get("fillId", "0")),
                "numfmt": int(x.get("numFmtId", "0"))}

    def rgb(self, spec, default):
        """A colour element's attributes to an RGB triple. `default` stands for none, auto, or unreadable."""
        if not spec or spec.get("auto") in ("1", "true"):
            return default
        tint = float(spec.get("tint", "0") or 0)
        try:
            if "rgb" in spec:
                return apply_tint(_hex_to_rgb(spec["rgb"]), tint)
            if "theme" in spec and self.theme:
                return apply_tint(self.theme[int(spec["theme"])], tint)
            if "indexed" in spec:
                i = int(spec["indexed"])
                if i == 64:
                    return (0, 0, 0)
                if i == 65:
                    return (255, 255, 255)
                return apply_tint(self.palette[i], tint)
        except (ValueError, IndexError):
            pass
        return default

    def pair(self, xf):
        """(font RGB, fill RGB, size, bold) of one cell format. No fill reads as white, no font colour as black."""
        font = self.fonts[xf["font"]] if xf["font"] < len(self.fonts) else {"sz": 11.0, "bold": False, "color": None}
        fill = self.fills[xf["fill"]] if xf["fill"] < len(self.fills) else None
        return (self.rgb(font["color"], (0, 0, 0)), self.rgb(fill, (255, 255, 255)), font["sz"], font["bold"])


def check_pair(font, fill, sz, bold):
    """None if the pair is readable, else (ratio, needed)."""
    needed = 3.0 if (sz >= 18 or (sz >= 14 and bold)) else 4.5
    ratio = contrast_ratio(font, fill)
    return None if ratio >= needed else (ratio, needed)


def red_only_negative(code):
    """True when the negative section of a number format shows red and shows no minus sign and no parenthesis.

    A section has two readings: `ctl`, the code outside quotes and escapes (where [Red] is a colour), and `shown`,
    every character that reaches the cell, quoted text and escaped literals included, but not a [..] bracket.
    """
    parts, ctl, shown = [], "", ""
    quote = esc = bracket = False
    for ch in code:
        if esc:
            shown += ch  # a backslash makes the next character a literal: `\(` shows a parenthesis
            esc = False
        elif quote:
            if ch == '"':
                quote = False
            else:
                shown += ch  # quoted text is shown as written
        elif ch == "\\":
            esc = True
        elif ch == '"':
            quote = True
        elif ch == ";":
            parts.append((ctl, shown))
            ctl, shown, bracket = "", "", False
        else:
            ctl += ch
            if ch == "[":
                bracket = True
            elif ch == "]":
                bracket = False
            elif not bracket:
                shown += ch
    parts.append((ctl, shown))
    if len(parts) < 2:
        return False
    ctl, shown = parts[1]
    return bool(re.search(r"\[red\]", ctl, re.I)) and "-" not in shown and "(" not in shown


# ---------- cell references ----------
def col_num(letters):
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n


def parse_ref(ref):
    m = re.match(r"^\$?([A-Za-z]{1,3})\$?(\d+)(?::\$?([A-Za-z]{1,3})\$?(\d+))?$", ref or "")
    if not m:
        return None
    c1, r1 = col_num(m.group(1)), int(m.group(2))
    c2, r2 = (col_num(m.group(3)), int(m.group(4))) if m.group(3) else (c1, r1)
    return (min(c1, c2), min(r1, r2), max(c1, c2), max(r1, r2))


def overlaps(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


# ---------- workbook checks: each takes the open package and returns [(check_id, sheet, object, detail)] ----------
def sheet_list(z):
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = rels_of(z, "xl/workbook.xml")
    out = []
    sheets = wb.find(q(NS_M, "sheets"))
    for s in (list(sheets) if sheets is not None else []):
        rel = rels.get(s.get(q(NS_R, "id")))
        if rel and rel[0] in REL_SHEET_KINDS:
            out.append({"name": s.get("name", ""), "part": rel[1], "kind": rel[0]})
    return out


def object_alt_findings(z, sheet, drawing_part, add):
    """Alt text on every object of one drawing part, the children of a group included."""
    root = ET.fromstring(z.read(drawing_part))

    def walk(el):
        for ch in el:
            t = local(ch.tag)
            if t == "AlternateContent":
                choice = next((c for c in ch if local(c.tag) == "Choice"), None)
                walk([choice] if choice is not None else [c for c in ch if local(c.tag) == "Fallback"])
            elif t in ("sp", "pic", "graphicFrame", "grpSp"):
                judge(ch, t)
                if t == "grpSp":
                    walk(ch)  # each child of a group is judged on its own
            else:
                walk(ch)

    def judge(el, t):
        nv = next((c for c in el if local(c.tag).startswith("nv")), None)
        c = next((x for x in nv if local(x.tag) == "cNvPr"), None) if nv is not None else None
        if c is None:
            return
        name, descr = c.get("name", "?"), (c.get("descr") or "").strip()
        if t == "graphicFrame":
            uri = next((g.get("uri", "") for g in el.iter() if local(g.tag) == "graphicData"), "")
            kind = "chart" if uri.endswith("/chart") else "object"
        else:
            kind = {"sp": "shape", "pic": "picture", "grpSp": "group"}[t]
        if t == "sp" and any((x.text or "").strip() for x in el.iter(q(NS_A, "t"))):
            return  # a shape that carries its own text reads as text
        if any(local(e.tag) == "decorative" and e.get("val") in ("1", "true") for e in c.iter()):
            return
        if c.get("hidden") in ("1", "true"):
            return
        if not descr:
            add("a11y-alt-text", sheet, "%s '%s'" % (kind, name), "no alt text")
        elif FILE_NAME_ALT.search(descr):
            add("a11y-alt-text", sheet, "%s '%s'" % (kind, name), "alt text is a file name: %s" % descr)

    walk(root)


def scan_sheet(z, part):
    """One pass over a worksheet. Returns used cell formats, merges, hyperlinks and a content flag."""
    used = {}      # xf index -> [count, first ref]
    merges, links = [], []
    content = False
    for _ev, el in ET.iterparse(z.open(part), events=("end",)):
        t = local(el.tag)
        if t == "c":
            if any(local(ch.tag) in ("v", "is", "f") for ch in el):
                content = True
                e = used.setdefault(int(el.get("s", "0")), [0, el.get("r")])
                e[0] += 1
            el.clear()
        elif t == "mergeCell":
            merges.append(el.get("ref"))
        elif t == "hyperlink":
            links.append(dict(el.attrib))
    return used, merges, links, content


def cell_texts(z, part, refs, shared):
    """Text of the named cells, for a hyperlink that has no display text."""
    want, out = set(refs), {}
    for _ev, el in ET.iterparse(z.open(part), events=("end",)):
        if local(el.tag) == "c" and el.get("r") in want:
            v = el.find(q(NS_M, "v"))
            txt = ""
            if el.get("t") == "s" and v is not None and v.text and shared is not None:
                txt = shared[int(v.text)]
            elif el.get("t") == "inlineStr":
                txt = "".join(x.text or "" for x in el.iter(q(NS_M, "t")))
            elif v is not None:
                txt = v.text or ""
            out[el.get("r")] = txt
            el.clear()
    return out


def load_shared(z):
    if "xl/sharedStrings.xml" not in z.namelist():
        return None
    out = []
    for _ev, el in ET.iterparse(z.open("xl/sharedStrings.xml"), events=("end",)):
        if local(el.tag) == "si":
            out.append("".join(x.text or "" for x in el.iter(q(NS_M, "t"))))
            el.clear()
    return out


def check_accessibility(z, sheets):
    """Every accessibility finding of a workbook as (check id, sheet, object, detail)."""
    found = []

    def add(check_id, sheet, obj, detail):
        found.append((check_id, sheet, obj, detail))

    names = set(z.namelist())
    styles = Styles(z)

    for name, xfid in styles.named:
        if xfid >= len(styles.style_xfs):
            continue
        pair = styles.pair(styles.style_xfs[xfid])
        bad = check_pair(*pair)
        if bad:
            add("a11y-contrast", "(styles)", "style '%s'" % name,
                "%s on %s = %.2f:1, needs %.1f" % (hexstr(pair[0]), hexstr(pair[1]), bad[0], bad[1]))

    tables_by_part = collections.defaultdict(list)
    for part in names:
        if re.match(r"^xl/worksheets/_rels/.+\.rels$", part):
            sp = "xl/worksheets/" + posixpath.basename(part)[:-5]
            for _rid, (typ, target, _mode) in rels_of(z, sp).items():
                if typ == "table" and target in names:
                    tables_by_part[sp].append(target)

    shared = None
    red_cache = {}
    for sh in sheets:
        name, part = sh["name"], sh["part"]
        if not name.strip():
            add("a11y-sheet-name", "(blank name)", part, "sheet tab name is blank")
        elif DEFAULT_SHEET.match(name.strip()):
            add("a11y-sheet-name", name, "tab", "default sheet name")
        rels = rels_of(z, part)
        has_drawing = False
        for _rid, (typ, target, _mode) in rels.items():
            if typ == "drawing" and target in names:
                has_drawing = True
                object_alt_findings(z, name, target, add)
        if sh["kind"] != "worksheet":
            continue
        used, merges, links, content = scan_sheet(z, part)
        if not content and not has_drawing:
            add("a11y-sheet-name", name, "tab", "blank sheet, no cell value and no object")

        for xf_i, (count, first) in sorted(used.items()):
            if xf_i >= len(styles.xfs):
                continue
            xf = styles.xfs[xf_i]
            where = "%s%s" % (first, " (+%d cells)" % (count - 1) if count > 1 else "")
            pair = styles.pair(xf)
            bad = check_pair(*pair)
            if bad:
                add("a11y-contrast", name, where,
                    "%s on %s = %.2f:1, needs %.1f" % (hexstr(pair[0]), hexstr(pair[1]), bad[0], bad[1]))
            code = styles.numfmt.get(xf["numfmt"])
            if code is not None:
                if code not in red_cache:
                    red_cache[code] = red_only_negative(code)
                if red_cache[code]:
                    add("a11y-red-only-negative", name, where, "number format shows a negative in red only: %s" % code)

        table_refs = []
        for tpart in tables_by_part.get(part, []):
            t = ET.fromstring(z.read(tpart))
            tname = t.get("displayName") or t.get("name") or tpart
            if t.get("headerRowCount") == "0":
                add("a11y-table-header", name, "table '%s'" % tname, "header row is off")
            r = parse_ref(t.get("ref"))
            if r:
                table_refs.append((tname, r))
        for m in merges:
            mr = parse_ref(m)
            hit = next((tn for tn, tr in table_refs if mr and overlaps(mr, tr)), None)
            if hit:
                add("a11y-table-structure", name, "merged %s" % m, "merged cell inside table '%s'" % hit)

        if links:
            if shared is None:
                shared = load_shared(z) or []
            need = [h.get("ref") for h in links if not (h.get("display") or "").strip()]
            texts = cell_texts(z, part, need, shared) if need else {}
            for h in links:
                ref = h.get("ref")
                text = (h.get("display") or "").strip() or texts.get(ref, "").strip()
                target = h.get("location") or ""
                rel = rels.get(h.get(q(NS_R, "id")))
                if rel and rel[2] == "External":
                    target = rel[1]
                if not text:
                    add("a11y-hyperlink-text", name, ref, "hyperlink has no text")
                elif URL_LIKE.match(text) or (target and text == target):
                    add("a11y-hyperlink-text", name, ref, "hyperlink text is the address: %s" % text)
    return found


def check_glyphs_book(z, _sheets):
    root = ET.fromstring(z.read("xl/styles.xml"))
    found = []
    for k, font in enumerate(root.iter(q(NS_M, "font"))):
        for ch in font:
            if local(ch.tag) == "name" and is_glyph_font(ch.get("val", "")):
                found.append(("glyphs", "(styles)", "font #%d" % k,
                              'glyph font "%s"; use only marks that Calibri and Segoe UI both have' % ch.get("val")))
    return found


def check_sumproduct_book(z, sheets):
    found = []
    for sh in sheets:
        if sh["kind"] != "worksheet":
            continue
        for _ev, el in ET.iterparse(z.open(sh["part"]), events=("end",)):
            if local(el.tag) == "c":
                for f in el:
                    if local(f.tag) == "f" and f.text and iferror_in_sumproduct(f.text) is not None:
                        found.append(("sumproduct-iferror", sh["name"], el.get("r", "?"),
                                      "IFERROR inside SUMPRODUCT returns 0 silently: %s" % _snippet(f.text)))
                el.clear()
    return found


def check_workbook(data, selected):
    """(hits, notes) of the selected checks on one workbook's bytes: hits are [(check id, sheet, object, detail)].

    A note is a limit of this run, not a finding: an embedded macro project is not read.
    Raises on a file that is not a readable workbook package, so the caller reports UNKNOWN.
    """
    z = zipfile.ZipFile(io.BytesIO(data))
    if "xl/workbook.xml" not in set(z.namelist()):
        raise zipfile.BadZipFile("no xl/workbook.xml: not a workbook package")
    sheets = sheet_list(z)
    found, notes = [], []
    if "xl/vbaProject.bin" in set(z.namelist()):
        notes.append("vbaProject.bin not read; embedded compiled macros are not scanned, only exported .bas/.cls/.frm text")
    if "glyphs" in selected:
        found += check_glyphs_book(z, sheets)
    if "sumproduct-iferror" in selected:
        found += check_sumproduct_book(z, sheets)
    if any(c in selected for c in WORKBOOK_ONLY_IDS):
        found += [f for f in check_accessibility(z, sheets) if f[0] in selected]
    return found, notes


# ---------- the run ----------
def find_files(root):
    """(source files, workbooks, errors) under root: sorted relative paths with `/`, skipping .git and `~$` lock files.

    errors holds each OSError for a folder that could not be listed, whose files were never seen.
    """
    source, books, unlisted = [], [], []
    for dirpath, dirnames, filenames in os.walk(root, onerror=unlisted.append):
        dirnames[:] = sorted(d for d in dirnames if d != ".git")
        for name in sorted(filenames):
            if name.startswith("~$"):
                continue
            ext = os.path.splitext(name)[1].lower()
            rel = os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/")
            if ext in SOURCE_EXT:
                source.append(rel)
            elif ext in BOOK_EXT:
                books.append(rel)
    return source, books, unlisted


def _plural(n, word):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def _clean(text):
    return str(text).replace("|", "/").replace("\n", " ")


def run(root, selected, out):
    """Run the selected checks under root, print the hit lines and the verdict line, return the exit code."""
    if not os.path.isdir(root):
        print("EXCEL CHECKS VERDICT UNKNOWN: root is not a folder: %s" % root, file=out)
        return 2
    source_ids = [c for c in SOURCE_CHECK_IDS if c in selected]
    book_ids = [c for c in BOOK_CHECK_IDS if c in selected]
    source, books, unlisted = find_files(root)
    source = source if source_ids else []
    books = books if book_ids else []
    errors = warnings = notes = 0
    unknown = [(exc.filename or root, "folder not listed: %s" % exc.strerror) for exc in unlisted]
    for rel in source:
        try:
            with open(os.path.join(root, rel), "rb") as fh:
                data = fh.read()
            for check_id in source_ids:
                for line, detail in SOURCE_CHECKS[check_id](data):
                    where = rel if line is None else "%s:%d" % (rel, line)
                    print("%s: %s: %s" % (where, check_id, detail), file=out)
                    errors += 1
        except Exception as exc:  # a file that did not run must read as UNKNOWN, never as clear
            unknown.append((rel, "%s: %s" % (type(exc).__name__, exc)))
    for rel in books:
        try:
            with open(os.path.join(root, rel), "rb") as fh:
                data = fh.read()
            found, book_notes = check_workbook(data, book_ids)
            for note in book_notes:
                print("%s: note: %s" % (rel, note), file=out)
                notes += 1
            for check_id, sheet, obj, detail in found:
                warn = A11Y_SEVERITY.get(check_id) == "WARN"
                print("%s: %s: %s | %s | %s%s" % (rel, check_id, _clean(sheet), _clean(obj),
                                                  "warning: " if warn else "", _clean(detail)), file=out)
                if warn:
                    warnings += 1
                else:
                    errors += 1
        except Exception as exc:
            unknown.append((rel, "%s: %s" % (type(exc).__name__, exc)))
    for rel, why in unknown:
        print("UNKNOWN %s: could not read: %s" % (rel, why), file=out)
    checked = "%s checked" % _plural(len(source) + len(books), "file")
    counts = "%s, %s, %s" % (_plural(errors, "error"), _plural(warnings, "warning"), _plural(notes, "note"))
    if errors:
        print("EXCEL CHECKS VERDICT FAIL: %s, %s" % (counts, checked), file=out)
        return 1
    if unknown:
        print("EXCEL CHECKS VERDICT UNKNOWN: %s unreadable, %s, %s" % (len(unknown), counts, checked), file=out)
        return 2
    if not source and not books:
        print("EXCEL CHECKS VERDICT PASS: nothing to check, no matching Excel file under %s" % root, file=out)
        return 0
    print("EXCEL CHECKS VERDICT PASS: %s, %s" % (counts, checked), file=out)
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--checks", default="all", help="comma list of check ids, or all")
    try:
        args = parser.parse_args(argv[1:])
        wanted = [c.strip() for c in args.checks.split(",") if c.strip()]
        selected = ALL_CHECK_IDS if not wanted or wanted == ["all"] else tuple(wanted)
        unknown_ids = [c for c in selected if c not in ALL_CHECK_IDS]
        if unknown_ids:
            print("EXCEL CHECKS VERDICT UNKNOWN: no such check: %s (known: %s)"
                  % (", ".join(unknown_ids), ", ".join(ALL_CHECK_IDS)))
            return 2
        return run(args.root, selected, sys.stdout)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    except Exception as exc:  # a crash is UNKNOWN: a check that did not run must not read as clear or as FAIL
        print("EXCEL CHECKS VERDICT UNKNOWN: %s: %s" % (type(exc).__name__, exc))
        return 2


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams(errors="backslashreplace")  # a path with a non-console character must not stop a print
    sys.exit(main(sys.argv))
