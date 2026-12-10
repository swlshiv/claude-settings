"""Tests for actions/excel-checks: the six checks in excel_checks.py, run through its CLI.

Run: `python3 actions/excel-checks/test_excel_checks.py`. Standard library only; no Excel, no Office.

Each row builds its fixture in this run's folder and runs the CLI on it with one check (`--checks <id>`).
The CLI is what these tests hold: the spec fixes its hit lines, exit codes and verdict line, and names no
function, so no row calls a function by name. A red row asserts the check's hit line and the verdict. A
green row also carries a control file that is red for the same check. The control's hit proves the check
reached a file of that kind before the row asserts that its subject file has no hit. A missing module fails
each row with self.fail, so main is red by FAIL lines and never by ERROR.
"""
import contextlib
import importlib.util
import io
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import traceback
import unittest
import zipfile
from unittest import mock
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.join(HERE, "excel_checks.py")
sys.path.insert(0, os.path.join(HERE, "..", "..", "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)

RUN_FOLDER = _test_temp.run_folder()
TIMEOUT = 60  # a hang guard: one run takes well under a second
VERDICT_CODE = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}
VERDICT_RE = re.compile(r"^EXCEL CHECKS VERDICT (PASS|FAIL|UNKNOWN): ")
XML_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
NS_M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL = NS_R + "/"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
NS_XDR = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
CHART_URI = "http://schemas.openxmlformats.org/drawingml/2006/chart"


def _load_module():
    """excel_checks.py loaded by path: (module, None), or (None, why it is absent or does not load)."""
    if not os.path.isfile(MODULE):
        return None, "excel_checks.py is absent, so this row cannot run"
    spec = importlib.util.spec_from_file_location("excel_checks", MODULE)
    mod = importlib.util.module_from_spec(spec)
    dont_write = sys.dont_write_bytecode
    sys.dont_write_bytecode = True  # a __pycache__ in the checkout is a file with no row
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:  # a load error is one red row, not an import crash
        return None, "excel_checks.py does not load: %s: %s" % (type(exc).__name__, exc)
    finally:
        sys.dont_write_bytecode = dont_write
    return mod, None


MOD, MOD_ERR = _load_module()


class Run:
    """One CLI run: the exit code, the output, and the verdict on its last line (None when there is none)."""

    def __init__(self, code, text):
        self.code = code
        self.text = text
        self.lines = [ln for ln in text.splitlines() if ln.strip()]
        m = VERDICT_RE.match(self.lines[-1]) if self.lines else None
        self.verdict = m.group(1) if m else None
        self.verdict_line = self.lines[-1] if m else ""
        self.body = self.lines[:-1] if m else self.lines


def run_cli(root, checks=None):
    cmd = [sys.executable, MODULE, "--root", root]
    if checks is not None:
        cmd += ["--checks", checks]
    done = subprocess.run(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=TIMEOUT)
    return Run(done.returncode, done.stdout.decode("utf-8", "replace"))


def run_cli_listing_denied(root, denied):
    """The CLI run in this process, with one folder the OS refuses to list. A subprocess would not see the patch.
    The module runs as __main__, as the CLI does, and its exit code is the SystemExit code."""
    target = os.path.normcase(os.path.abspath(denied))
    real_scandir, real_listdir = os.scandir, os.listdir

    def denied_scandir(path="."):
        if os.path.normcase(os.path.abspath(path)) == target:
            raise PermissionError(13, "Permission denied", path)
        return real_scandir(path)

    def denied_listdir(path=None):
        where = "." if path is None else path
        if os.path.normcase(os.path.abspath(where)) == target:
            raise PermissionError(13, "Permission denied", where)
        return real_listdir(path)

    out = io.StringIO()
    old_argv = sys.argv
    sys.argv = [MODULE, "--root", root]
    code = None
    try:
        with mock.patch.object(os, "scandir", denied_scandir), mock.patch.object(os, "listdir", denied_listdir), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                runpy.run_path(MODULE, run_name="__main__")
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
            except Exception:
                traceback.print_exc(file=out)
                code = 1
    finally:
        sys.argv = old_argv
    return Run(code, out.getvalue())


HIT_RE = re.compile(r": [a-z][a-z0-9-]*: ")


def hits(run, check_id):
    """The hit lines of one check. A hit names its check as `: <id>: ` after the path."""
    needle = ": %s: " % check_id
    return [ln for ln in run.body if needle in ln]


def all_hits(run):
    return [ln for ln in run.body if HIT_RE.search(ln)]


def write_files(root, files):
    for rel, data in files.items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)


# ---------- VBA source fixtures ----------
def vba(lines):
    """A module as the VBE writes it: CRLF line ends, so a line continuation is read through the CR."""
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def mod(*body):
    """Lines of a standard module: its Attribute line, Option Explicit, then body."""
    return ['Attribute VB_Name = "Module1"', "Option Explicit", ""] + list(body)


def in_sub(*stmts):
    """Lines of a module whose one Sub holds the statements, each indented."""
    return mod("Public Sub Fill(ws As Worksheet)", *["    " + s for s in stmts], "End Sub")


def form_lines(caption="Form1", oe=True):
    """A form export: the header block, then Option Explicit, then code."""
    lines = ["VERSION 5.00", "Begin VB.Form Form1", '   Caption         =   "%s"' % caption, "End",
             'Attribute VB_Name = "Form1"', "Attribute VB_Exposed = False"]
    if oe:
        lines.append("Option Explicit")
    return lines + ["", "Private Sub Form_Load()", "End Sub"]


CLEAN_MODULE = mod("Public Sub Refresh(ByVal rowCount As Long)", "    Dim total As Long",
                   "    total = rowCount * 2 ' double it", "End Sub")
FORM_OK = form_lines()
FORM_NO_OE = form_lines(oe=False)


def hit_at(name, check_id, lines, needle):
    """Regex for one hit line: check_id on the 1-based line of `lines` that holds needle."""
    line = next((i + 1 for i, ln in enumerate(lines) if needle in ln), 0)
    return r"%s:%d: %s: " % (re.escape(name), line, re.escape(check_id))


def generic(name, check_id):
    """Regex for a hit on any line of the source file `name`."""
    return r"%s:\d+: %s: " % (re.escape(name), re.escape(check_id))


def option_hit(name):
    """Option Explicit's hit may name a line or none: a missing declaration has no line."""
    return r"%s(:\d+)?: option-explicit: " % re.escape(name)


def book_hit(name, check_id):
    """A workbook hit names no line: `path: <check-id>: sheet | object | detail`."""
    return r"%s: %s: " % (re.escape(name), re.escape(check_id))


# ---------- workbook fixtures, zipfile and XML ----------
def zip_bytes(parts):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return buf.getvalue()


def with_parts(data, extra):
    """The workbook `data` with more parts added, e.g. a macro project."""
    src = zipfile.ZipFile(io.BytesIO(data))
    parts = {name: src.read(name) for name in src.namelist()}
    parts.update(extra)
    return zip_bytes(parts)


CONTENT_TYPES = (XML_DECL + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="xml" ContentType="application/xml"/></Types>')
WORKBOOK = XML_DECL + ('<workbook xmlns="%s" xmlns:r="%s"><sheets>'
                       '<sheet name="%%s" sheetId="1" r:id="rId1"/></sheets></workbook>') % (NS_M, NS_R)


def rels_xml(entries):
    """Relationships as (id, type name, target, external). The type name is the part after the relationships URL."""
    items = []
    for rid, typ, target, external in entries:
        mode = ' TargetMode="External"' if external else ""
        items.append('<Relationship Id="%s" Type="%s%s" Target="%s"%s/>'
                     % (rid, REL, typ, escape(target, {'"': "&quot;"}), mode))
    return XML_DECL + ('<Relationships xmlns="%s">%s</Relationships>' % (PKG_REL, "".join(items)))


def xlsx_bytes(sheet_name, sheet_xml, styles, sheet_rels=(), extra=None):
    parts = {
        "[Content_Types].xml": CONTENT_TYPES,
        "_rels/.rels": rels_xml([("rId1", "officeDocument", "xl/workbook.xml", False)]),
        "xl/workbook.xml": WORKBOOK % escape(sheet_name, {'"': "&quot;"}),
        "xl/_rels/workbook.xml.rels": rels_xml([("rId1", "worksheet", "worksheets/sheet1.xml", False),
                                                ("rId2", "styles", "styles.xml", False)]),
        "xl/worksheets/sheet1.xml": sheet_xml,
        "xl/styles.xml": styles,
    }
    if sheet_rels:
        parts["xl/worksheets/_rels/sheet1.xml.rels"] = rels_xml(sheet_rels)
    parts.update(extra or {})
    return zip_bytes(parts)


def styles_xml(fonts=(("Calibri", None),), numfmts=(), xfs=((0, 0),)):
    """fonts: (name, colour as RGB hex, or None). numfmts: (id, code). xfs: (font id, number format id) per cell format; the first is the default."""
    font_xml = "".join('<font><sz val="11"/>%s<name val="%s"/></font>'
                       % ('<color rgb="%s"/>' % rgb if rgb else "", escape(name)) for name, rgb in fonts)
    nf_xml = ""
    if numfmts:
        nf_xml = '<numFmts count="%d">%s</numFmts>' % (len(numfmts), "".join(
            '<numFmt numFmtId="%d" formatCode="%s"/>' % (i, escape(code, {'"': "&quot;"})) for i, code in numfmts))
    xf_xml = "".join('<xf numFmtId="%d" fontId="%d" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/>'
                     % (nf, font) for font, nf in xfs)
    return (XML_DECL + '<styleSheet xmlns="%s">%s<fonts count="%d">%s</fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="%d">%s</cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'
            % (NS_M, nf_xml, len(fonts), font_xml, len(xfs), xf_xml))


def style_attr(s):
    return "" if s is None else ' s="%d"' % s


def text_cell(ref, text, s=None):
    return '<c r="%s"%s t="inlineStr"><is><t>%s</t></is></c>' % (ref, style_attr(s), escape(text))


def num_cell(ref, value, s=None):
    return '<c r="%s"%s><v>%s</v></c>' % (ref, style_attr(s), value)


def formula_cell(ref, formula, s=None):
    return '<c r="%s"%s><f>%s</f></c>' % (ref, style_attr(s), escape(formula))


def sheet_row(n, *cells):
    return '<row r="%d">%s</row>' % (n, "".join(cells))


def sheet_xml(rows=(), tail=""):
    return XML_DECL + ('<worksheet xmlns="%s" xmlns:r="%s"><sheetData>%s</sheetData>%s</worksheet>'
                       % (NS_M, NS_R, "".join(rows), tail))


def book(rows=(), tail="", sheet_name="Data", styles=None, sheet_rels=(), extra=None):
    return xlsx_bytes(sheet_name, sheet_xml(rows, tail), styles if styles is not None else styles_xml(),
                      sheet_rels, extra)


def formula_book(formula, sheet_name="Data"):
    return book([sheet_row(1, formula_cell("A1", formula))], sheet_name=sheet_name)


def font_book(*names):
    return book([sheet_row(1, text_cell("A1", "Notes"))], styles=styles_xml(fonts=tuple((n, None) for n in names)))


def negative_book(code):
    return book([sheet_row(1, num_cell("A1", -5, s=1))],
                styles=styles_xml(numfmts=((164, code),), xfs=((0, 0), (0, 164))))


def contrast_book(low):
    if not low:
        return book([sheet_row(1, text_cell("A1", "Notes"))])
    return book([sheet_row(1, text_cell("A1", "Notes", s=1))],
                styles=styles_xml(fonts=(("Calibri", None), ("Calibri", "FFCCCCCC")), xfs=((0, 0), (1, 0))))


def drawing_book(frame):
    rels = [("rId1", "drawing", "../drawings/drawing1.xml", False)]
    extra = {"xl/drawings/drawing1.xml": XML_DECL + ('<xdr:wsDr xmlns:xdr="%s" xmlns:a="%s">%s</xdr:wsDr>'
                                                      % (NS_XDR, NS_A, frame))}
    return book([sheet_row(1, text_cell("A1", "Sales"))], '<drawing r:id="rId1"/>', sheet_rels=rels, extra=extra)


def chart_frame(name, descr=None):
    alt = "" if descr is None else ' descr="%s"' % escape(descr, {'"': "&quot;"})
    return ('<xdr:graphicFrame><xdr:nvGraphicFramePr><xdr:cNvPr id="2" name="%s"%s/><xdr:cNvGraphicFramePr/>'
            '</xdr:nvGraphicFramePr><xdr:xfrm/><a:graphic><a:graphicData uri="%s"/></a:graphic></xdr:graphicFrame>'
            % (name, alt, CHART_URI))


def picture_frame(name, descr):
    return ('<xdr:pic><xdr:nvPicPr><xdr:cNvPr id="3" name="%s" descr="%s"/><xdr:cNvPicPr/></xdr:nvPicPr>'
            '<xdr:blipFill/><xdr:spPr/></xdr:pic>' % (name, escape(descr, {'"': "&quot;"})))


def table_book(ref, header_row_count=None, merges=()):
    attr = "" if header_row_count is None else ' headerRowCount="%d"' % header_row_count
    table = (XML_DECL + ('<table xmlns="%s" id="1" name="Sales" displayName="Sales" ref="%s"%s>'
                         '<tableColumns count="3"><tableColumn id="1" name="Region"/>'
                         '<tableColumn id="2" name="Units"/><tableColumn id="3" name="Total"/>'
                         '</tableColumns></table>' % (NS_M, ref, attr)))
    merge_xml = ""
    if merges:
        merge_xml = '<mergeCells count="%d">%s</mergeCells>' % (
            len(merges), "".join('<mergeCell ref="%s"/>' % m for m in merges))
    rows = [sheet_row(1, text_cell("A1", "Region"), text_cell("B1", "Units"), text_cell("C1", "Total")),
            sheet_row(2, text_cell("A2", "North"), num_cell("B2", 5), num_cell("C2", 7))]
    return book(rows, merge_xml + '<tableParts count="1"><tablePart r:id="rId2"/></tableParts>',
                sheet_rels=[("rId2", "table", "../tables/table1.xml", False)],
                extra={"xl/tables/table1.xml": table})


def link_book(text, target):
    cells = ([text_cell("A1", text)] if text else []) + [text_cell("B1", "Notes")]
    return book([sheet_row(1, *cells)], '<hyperlinks><hyperlink ref="A1" r:id="rId3"/></hyperlinks>',
                sheet_rels=[("rId3", "hyperlink", target, True)])


CLEAN_BOOK = book([sheet_row(1, text_cell("A1", "Region")), sheet_row(2, num_cell("A2", 5))])


# ---------- rows ----------
def red(name, files, hit, sev="ERROR"):
    """A row that must flag: one hit line of the check matches `hit`. An ERROR fails the run (exit 1, FAIL);
    a WARN prints and does not (exit 0, PASS)."""
    return {"name": name, "files": files, "hit": hit, "sev": sev}


def warn(name, files, hit):
    return red(name, files, hit, sev="WARN")


def green(name, files, ctl):
    """A row that must stay clean: no file in `files` gets a hit. `ctl` picks the control file, 'bas' or 'xlsx'."""
    return {"name": name, "files": files, "ctl": ctl}


def red_src(name, check_id, lines, needle, fname="Module1.bas", sev="ERROR"):
    return red(name, {fname: vba(lines)}, hit_at(fname, check_id, lines, needle), sev)


def green_src(name, lines, fname="Module1.bas"):
    return green(name, {fname: vba(lines)}, "bas")


ASCII_ROWS = [
    red_src("incident: a non-ASCII letter in a comment", "ascii-source",
            mod("Public Sub Main()", "    ' Caf\u00e9 total", "End Sub"), "Caf"),
    red("UTF-8 byte order mark is a hit on line 1", {"Module1.bas": b"\xef\xbb\xbf" + vba(CLEAN_MODULE)},
        r"Module1\.bas:1: ascii-source: "),
    red_src("class module with a non-ASCII letter", "ascii-source",
            ["Option Explicit", "' Caf\u00e9", "Public Sub Run()", "End Sub"], "Caf", fname="Class1.cls"),
    red_src("form caption with a non-ASCII letter", "ascii-source",
            form_lines(caption="Caf\u00e9"), "Caf", fname="Form1.frm"),
    green_src("clean module", CLEAN_MODULE),
    green("non-ASCII in a .md file is not VBA source",
          {"Notes.md": "Caf\u00e9\n".encode("utf-8"), "Module1.bas": vba(CLEAN_MODULE)}, "bas"),
]

OPTION_ROWS = [
    red("module with no Option Explicit", {"Module1.bas": vba(['Attribute VB_Name = "Module1"', "Public Sub Main()", "End Sub"])},
        option_hit("Module1.bas")),
    red("Option Explicit only in a comment", {"Module1.bas": vba(["' Option Explicit", "Public Sub Main()", "End Sub"])},
        option_hit("Module1.bas")),
    red("Option Explicit after the first Sub", {"Module1.bas": vba(["Public Sub Main()", "End Sub", "Option Explicit"])},
        option_hit("Module1.bas")),
    red("Option Explicit after a Dim", {"Module1.bas": vba(["Dim total As Long", "Option Explicit"])},
        option_hit("Module1.bas")),
    red("Option Explicit only inside a string",
        {"Module1.bas": vba(["Public Sub Main()", '    MsgBox "Option Explicit"', "End Sub"])}, option_hit("Module1.bas")),
    red("form with no Option Explicit after its header", {"Form1.frm": vba(FORM_NO_OE)}, option_hit("Form1.frm")),
    green_src("clean module", CLEAN_MODULE),
    green_src("trailing comment after Option Explicit",
              ["Option Explicit ' require declarations", "", "Public Sub Main()", "End Sub"]),
    green_src("a lone quote and a quote mark in comments",
              ["' don't", "' he said \"hi", "Option Explicit", "", "Public Sub Main()", "End Sub"]),
    green_src("form with Option Explicit after its header", FORM_OK, fname="Form1.frm"),
]

RESERVED_ROWS = [
    red_src("incident: a parameter named Tab", "reserved-names",
            mod("Public Sub Test(ByVal Tab As Long)", "End Sub"), "Sub Test"),
    red_src("a Function named Tab", "reserved-names", mod("Public Function Tab() As Long", "End Function"), "Function Tab"),
    red_src("a Property named Tab", "reserved-names", mod("Public Property Get Tab() As Long", "End Property"),
            "Property Get Tab"),
    red_src("an Optional parameter named Tab", "reserved-names", mod("Public Sub Test(Optional Tab As Long)", "End Sub"),
            "Optional Tab"),
    red_src("a ParamArray parameter named Tab", "reserved-names",
            mod("Public Sub Test(ParamArray Tab() As Variant)", "End Sub"), "ParamArray Tab"),
    red_src("a ByRef parameter named Tab", "reserved-names", mod("Public Sub Test(ByRef Tab As Long)", "End Sub"),
            "ByRef Tab"),
    red_src("Tab second in a Dim list", "reserved-names",
            mod("Public Sub Test()", "    Dim total As Long, Tab As Long", "End Sub"), "Dim total"),
    red_src("a Const named Tab", "reserved-names", mod("Public Const Tab As Long = 1"), "Const Tab"),
    red_src("a Static named Tab", "reserved-names", mod("Public Sub Test()", "    Static Tab As Long", "End Sub"),
            "Static Tab"),
    red_src("a ReDim named Tab", "reserved-names", mod("Public Sub Test()", "    ReDim Tab(1 To 5)", "End Sub"),
            "ReDim Tab"),
    red_src("a For variable named Tab", "reserved-names",
            mod("Public Sub Test()", "    For Tab = 1 To 3", "    Next Tab", "End Sub"), "For Tab"),
    red_src("a For Each variable named Tab", "reserved-names",
            mod("Public Sub Test(items As Collection)", "    For Each Tab In items", "    Next Tab", "End Sub"), "For Each Tab"),
    red_src("case-blind: dim TAB", "reserved-names", mod("Public Sub Test()", "    dim TAB as long", "End Sub"), "dim TAB"),
    red_src("a colon after a string with an apostrophe", "reserved-names",
            mod("Public Sub Test()", '    s = "a \' b": Dim Tab As Long', "End Sub"), "Dim Tab"),
    red_src("a named argument (:=) before a colon separator", "reserved-names",
            mod("Public Sub Test()", "    Foo ArgName:=1: Dim Tab As Long", "End Sub"), "Dim Tab"),
    red_src("a lone quote in a comment, then Dim Tab", "reserved-names",
            mod("Public Sub Test()", "    ' don't use it", "    Dim Tab As Long", "End Sub"), "Dim Tab"),
    red("a parameter list continued onto a line that declares Tab",
        {"Module1.bas": vba(mod("Public Sub Test(ByVal rowCount As Long, _", "    ByVal Tab As Long)", "End Sub"))},
        generic("Module1.bas", "reserved-names")),
    green_src("clean module", CLEAN_MODULE),
    green_src("Tabs and TabName are not Tab",
              mod("Public Sub Test()", "    Dim Tabs As Long", "    Dim TabName As String", "End Sub")),
    green_src("Name read as a member",
              mod("Public Sub Test()", "    Dim ws As Worksheet", "    Set ws = ActiveSheet", "    Debug.Print ws.Name", "End Sub")),
    green_src("the word in a string", mod("Public Sub Test()", '    MsgBox "Dim Tab"', "End Sub")),
    green_src("the word in a string with an apostrophe", mod("Public Sub Test()", '    MsgBox "it\'s Tab"', "End Sub")),
    green_src("the word in a comment", mod("Public Sub Test()", "    ' Tab is not used here", "End Sub")),
    green_src("a lone quote in a comment, then a Dim without Tab",
              mod("Public Sub Test()", "    ' don't use Tab as a name", "    Dim total As Long", "End Sub")),
    green_src("an apostrophe in a string, then a colon, then a Dim without Tab",
              mod("Public Sub Test()", '    s = "a \' b": Dim total As Long', "End Sub")),
    green_src("a keyword in a string on a continued statement",
              mod("Public Sub Test()", '    MsgBox "a", _', '        "Dim Tab"', "End Sub")),
]

GLYPH_SOURCE_ROWS = [
    red_src("incident: Wingdings as a font name in a string", "glyphs",
            mod("Public Sub Mark(ws As Worksheet)", '    ws.Range("A1").Font.Name = "Wingdings"', "End Sub"), "Wingdings"),
    red_src("a font name that starts with Wingdings", "glyphs",
            mod("Public Sub Mark(f As Font)", '    f.Name = "Wingdings 3"', "End Sub"), "Wingdings 3"),
    red_src("case-blind: webdings", "glyphs", mod("Public Sub Mark(f As Font)", '    f.Name = "webdings"', "End Sub"), "webdings"),
    red_src("Marlett", "glyphs", mod("Public Sub Mark(f As Font)", '    f.Name = "Marlett"', "End Sub"), "Marlett"),
    red_src("Symbol", "glyphs", mod("Public Sub Mark(f As Font)", '    f.Name = "Symbol"', "End Sub"), "Symbol"),
    red_src("ChrW with a hex code in the private-use area", "glyphs",
            mod("Public Sub Mark()", "    s = ChrW(&HF0B7)", "End Sub"), "&HF0B7"),
    red_src("ChrW at the bottom of the private-use area, 0xE000", "glyphs",
            mod("Public Sub Mark()", "    s = ChrW(&HE000)", "End Sub"), "&HE000"),
    red_src("ChrW at the top of the private-use area, 0xF8FF", "glyphs",
            mod("Public Sub Mark()", "    s = ChrW(&HF8FF)", "End Sub"), "&HF8FF"),
    red_src("ChrW with a decimal code, 61623 (0xF0B7)", "glyphs",
            mod("Public Sub Mark()", "    s = ChrW(61623)", "End Sub"), "61623"),
    red_src("a Wingdings string, then a comment", "glyphs",
            mod("Public Sub Mark(f As Font)", '    f.Name = "Wingdings" \' the bullet font', "End Sub"), "Wingdings"),
    red_src("a lone quote in a comment, then a Wingdings string", "glyphs",
            mod("Public Sub Mark(f As Font)", "    ' don't", '    f.Name = "Wingdings"', "End Sub"), "Wingdings"),
    green_src("Calibri and Segoe UI",
              mod("Public Sub Mark(f As Font)", '    f.Name = "Calibri"', '    f.Name = "Segoe UI"', "End Sub")),
    green_src("ChrW codes outside the private-use area",
              mod("Public Sub Mark()", "    s = ChrW(&HDFFF) & ChrW(&HF900) & ChrW(8226)", "End Sub")),
    green_src("a glyph font named in a comment",
              mod("Public Sub Mark()", "    ' Wingdings bullet is ChrW(&HF0B7)", "End Sub")),
    green_src("a string that contains a glyph font but does not start with it",
              mod("Public Sub Mark(f As Font)", '    f.Name = "Calibri"', '    msg = "Use Wingdings font"', "End Sub")),
    green_src("Symbol as a cell value is clean",
              mod("Public Sub Mark(ws As Worksheet)", '    ws.Range("A1").Value = "Symbol"', "End Sub")),
    green_src("Symbol at the start of a MsgBox string is clean",
              mod("Public Sub Mark()", '    MsgBox "Symbol table not loaded"', "End Sub")),
    red_src("Symbol as a Font.Name through a range", "glyphs",
            mod("Public Sub Mark(ws As Worksheet)", '    ws.Range("A1").Font.Name = "Symbol"', "End Sub"), "Font.Name"),
    red_src("Webdings as a cell value", "glyphs",
            mod("Public Sub Mark(ws As Worksheet)", '    ws.Range("A1").Value = "Webdings"', "End Sub"), "Webdings"),
    red_src("Marlett in a MsgBox string", "glyphs",
            mod("Public Sub Mark()", '    MsgBox "Marlett"', "End Sub"), "Marlett"),
    red_src("Wingdings in a MsgBox string", "glyphs",
            mod("Public Sub Mark()", '    MsgBox "Wingdings"', "End Sub"), "Wingdings"),
]

SUMPRODUCT_VBA_ROWS = [
    red_src("incident: IFERROR inside SUMPRODUCT in a formula string", "sumproduct-iferror",
            in_sub('ws.Range("A1").Formula = "=SUMPRODUCT(IFERROR(A1:A3,0))"'), "SUMPRODUCT(IFERROR"),
    red("doubled quotes read as one quote",
        {"Module1.bas": vba(in_sub('ws.Range("A1").Formula = "=SUMPRODUCT(""a"",IFERROR(A1,0))"'))},
        generic("Module1.bas", "sumproduct-iferror")),
    red("two literals joined across a continuation",
        {"Module1.bas": vba(in_sub('ws.Range("A1").Formula = "=SUMPRODUCT(IFER" & _', '    "ROR(A1:A3,0))"'))},
        generic("Module1.bas", "sumproduct-iferror")),
    red("nested parens around IFERROR inside SUMPRODUCT",
        {"Module1.bas": vba(in_sub('ws.Range("A1").Formula = "=SUMPRODUCT((A1:A3)*(IFERROR(B1:B3,0)))"'))},
        generic("Module1.bas", "sumproduct-iferror")),
    green_src("IFERROR wraps SUMPRODUCT", in_sub('ws.Range("A1").Formula = "=IFERROR(SUMPRODUCT(A1:A3),0)"')),
    green_src("two statements split by a colon", in_sub('s = "=SUMPRODUCT(": t = "IFERROR(A1,0))"')),
    green_src("the formula in a comment", in_sub("' =SUMPRODUCT(IFERROR(A1,0))")),
    green_src("IFERROR( alone in a string", in_sub('s = "IFERROR("')),
]

INCIDENT_FORMULA = "SUMPRODUCT(IFERROR(A1:A3*B1:B3,0))"

GLYPH_BOOK_ROWS = [
    red("incident: Wingdings font in styles.xml", {"Book.xlsx": font_book("Wingdings")}, book_hit("Book.xlsx", "glyphs")),
    green("Calibri and Segoe UI fonts", {"Book.xlsx": font_book("Calibri", "Segoe UI")}, "xlsx"),
]

SUMPRODUCT_BOOK_ROWS = [
    red("incident: IFERROR inside SUMPRODUCT", {"Book.xlsx": formula_book(INCIDENT_FORMULA)},
        book_hit("Book.xlsx", "sumproduct-iferror")),
    red("nested parens", {"Book.xlsx": formula_book("SUMPRODUCT((A1:A3)*(IFERROR(B1:B3/C1:C3,0)))")},
        book_hit("Book.xlsx", "sumproduct-iferror")),
    red("IFERROR inside an IF inside SUMPRODUCT",
        {"Book.xlsx": formula_book("SUMPRODUCT(IF(A1:A3>0,IFERROR(1/B1:B3,0),0))")},
        book_hit("Book.xlsx", "sumproduct-iferror")),
    red("an .xlsm workbook is scanned too", {"Book.xlsm": formula_book(INCIDENT_FORMULA)},
        book_hit("Book.xlsm", "sumproduct-iferror")),
    green("IFERROR wraps SUMPRODUCT", {"Book.xlsx": formula_book("IFERROR(SUMPRODUCT(A1:A3*B1:B3),0)")}, "xlsx"),
    green("IFERROR after the closing paren of SUMPRODUCT", {"Book.xlsx": formula_book("SUMPRODUCT(A1:A3)+IFERROR(B1,0)")},
          "xlsx"),
    green("IFERROR( inside a formula string", {"Book.xlsx": formula_book('IF(A1="IFERROR(",1,SUMPRODUCT(A1:A3))')}, "xlsx"),
    green("doubled quotes inside a formula string",
          {"Book.xlsx": formula_book('SUMPRODUCT((A1:A3="a""IFERROR(")*1)')}, "xlsx"),
]

A11Y_ROWS = {
    "a11y-alt-text": [
        red("incident: a chart with no alt text", {"Book.xlsx": drawing_book(chart_frame("Chart 1"))},
            book_hit("Book.xlsx", "a11y-alt-text")),
        red("a picture whose alt text is a file name",
            {"Book.xlsx": drawing_book(picture_frame("Picture 1", "logo.png"))}, book_hit("Book.xlsx", "a11y-alt-text")),
        green("chart with alt text", {"Book.xlsx": drawing_book(chart_frame("Chart 1", "Sales by region"))}, "xlsx"),
    ],
    "a11y-table-header": [
        red("table with its header row off", {"Book.xlsx": table_book("A1:C2", header_row_count=0)},
            book_hit("Book.xlsx", "a11y-table-header")),
        green("table with its header row on", {"Book.xlsx": table_book("A1:C2", header_row_count=1)}, "xlsx"),
    ],
    "a11y-red-only-negative": [
        red("negative shown in red with no minus sign", {"Book.xlsx": negative_book("#,##0;[Red]#,##0")},
            book_hit("Book.xlsx", "a11y-red-only-negative")),
        green("negative shown in red with a minus sign", {"Book.xlsx": negative_book("#,##0;[Red]-#,##0")}, "xlsx"),
        green("negative shown in red in parentheses", {"Book.xlsx": negative_book("#,##0;[Red](#,##0)")}, "xlsx"),
    ],
    "a11y-table-structure": [
        warn("merged cell inside a table", {"Book.xlsx": table_book("A1:C2", merges=["A1:B1"])},
             book_hit("Book.xlsx", "a11y-table-structure")),
        green("table with no merged cell", {"Book.xlsx": table_book("A1:C2")}, "xlsx"),
    ],
    "a11y-sheet-name": [
        warn("default sheet name Sheet1",
             {"Book.xlsx": book([sheet_row(1, text_cell("A1", "Notes"))], sheet_name="Sheet1")},
             book_hit("Book.xlsx", "a11y-sheet-name")),
        warn("a blank sheet with no content", {"Book.xlsx": book([], sheet_name="Data")},
             book_hit("Book.xlsx", "a11y-sheet-name")),
        green("a named sheet with content",
              {"Book.xlsx": book([sheet_row(1, text_cell("A1", "Notes"))], sheet_name="Sales")}, "xlsx"),
    ],
    "a11y-hyperlink-text": [
        warn("link text is the address", {"Book.xlsx": link_book("https://example.com/report", "https://example.com/report")},
             book_hit("Book.xlsx", "a11y-hyperlink-text")),
        warn("link with no text", {"Book.xlsx": link_book(None, "https://example.com/")},
             book_hit("Book.xlsx", "a11y-hyperlink-text")),
        green("link with its own text", {"Book.xlsx": link_book("Quarterly report", "https://example.com/report")}, "xlsx"),
    ],
    "a11y-contrast": [
        warn("grey text on white, under 4.5:1", {"Book.xlsx": contrast_book(low=True)},
             book_hit("Book.xlsx", "a11y-contrast")),
        green("black text on white", {"Book.xlsx": contrast_book(low=False)}, "xlsx"),
    ],
}

# The control file for a green row: red for its check, so the row's run must reach a file of that check.
CONTROL_BAS = {
    "ascii-source": vba(mod("Public Sub Control()", "    ' Caf\u00e9", "End Sub")),
    "option-explicit": vba(['Attribute VB_Name = "Control"', "Public Sub Control()", "End Sub"]),
    "reserved-names": vba(mod("Public Sub Control(ByVal Tab As Long)", "End Sub")),
    "glyphs": vba(mod("Public Sub Control(f As Font)", '    f.Name = "Wingdings"', "End Sub")),
    "sumproduct-iferror": vba(in_sub('s = "=SUMPRODUCT(IFERROR(A1,0))"')),
}
CONTROL_XLSX = {rule: rows[0]["files"]["Book.xlsx"] for rule, rows in A11Y_ROWS.items()}
CONTROL_XLSX["glyphs"] = GLYPH_BOOK_ROWS[0]["files"]["Book.xlsx"]
CONTROL_XLSX["sumproduct-iferror"] = SUMPRODUCT_BOOK_ROWS[0]["files"]["Book.xlsx"]


def control(check_id, kind):
    if kind == "bas":
        return "Control.bas", {"Control.bas": CONTROL_BAS[check_id]}
    return "Control.xlsx", {"Control.xlsx": CONTROL_XLSX[check_id]}


class CheckCase(unittest.TestCase):
    def need_module(self):
        if MOD_ERR is not None:
            self.fail(MOD_ERR)

    def new_root(self):
        root = tempfile.mkdtemp(dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, root, True)
        return root

    def assertHit(self, found, pattern):
        self.assertTrue(any(re.search(pattern, ln) for ln in found),
                        "no hit line matches %s; hit lines: %s" % (pattern, found))

    def check_rows(self, check_id, rows):
        for row in rows:
            with self.subTest(row=row["name"]):
                self.need_module()
                if "hit" in row:
                    self.assert_red(check_id, row)
                else:
                    self.assert_green(check_id, row)

    def assert_red(self, check_id, row):
        root = self.new_root()
        write_files(root, row["files"])
        run = run_cli(root, check_id)
        found = hits(run, check_id)
        self.assertTrue(found, "no %s hit line; output: %s" % (check_id, run.text))
        self.assertHit(found, row["hit"])
        want = "FAIL" if row["sev"] == "ERROR" else "PASS"
        self.assertEqual(run.verdict, want, "verdict for a %s row" % row["sev"])
        self.assertEqual(run.code, VERDICT_CODE[want], "exit code for a %s row" % row["sev"])

    def assert_green(self, check_id, row):
        ctl_name, ctl_files = control(check_id, row["ctl"])
        files = dict(row["files"])
        files.update(ctl_files)
        root = self.new_root()
        write_files(root, files)
        run = run_cli(root, check_id)
        found = hits(run, check_id)
        self.assertTrue(any((ctl_name + ":") in ln for ln in found),
                        "control %s was not reached by %s" % (ctl_name, check_id))
        flagged = [ln for ln in found if any((name + ":") in ln for name in row["files"])]
        self.assertEqual(flagged, [], "%s flags a clean subject file" % check_id)
        self.assertEqual(run.code, VERDICT_CODE.get(run.verdict), "exit code does not match the verdict")


class SourceChecks(CheckCase):
    def test_ascii_source(self):
        self.check_rows("ascii-source", ASCII_ROWS)

    def test_ascii_one_hit_per_line(self):
        self.need_module()
        lines = mod("' Caf\u00e9 pr\u00e9par\u00e9", "Public Sub Main()", "End Sub")
        root = self.new_root()
        write_files(root, {"Module1.bas": vba(lines)})
        run = run_cli(root, "ascii-source")
        found = hits(run, "ascii-source")
        self.assertEqual(run.verdict, "FAIL", "verdict")
        self.assertEqual(len(found), 1, "several non-ASCII bytes on one line must be one hit")
        self.assertHit(found, hit_at("Module1.bas", "ascii-source", lines, "Caf"))

    def test_ascii_full_size_module(self):
        self.need_module()
        body = ["' line %d" % i for i in range(1, 3001)]
        body[2000] = "' Caf\u00e9"
        lines = mod(*body)
        root = self.new_root()
        write_files(root, {"Module1.bas": vba(lines)})
        run = run_cli(root, "ascii-source")
        found = hits(run, "ascii-source")
        self.assertEqual(len(found), 1, "a 3000-line module with one non-ASCII line has one hit")
        self.assertHit(found, hit_at("Module1.bas", "ascii-source", lines, "Caf"))

    def test_option_explicit(self):
        self.check_rows("option-explicit", OPTION_ROWS)

    def test_reserved_names(self):
        self.check_rows("reserved-names", RESERVED_ROWS)

    def test_glyphs_in_source(self):
        self.check_rows("glyphs", GLYPH_SOURCE_ROWS)

    def test_sumproduct_iferror_in_vba(self):
        self.check_rows("sumproduct-iferror", SUMPRODUCT_VBA_ROWS)


class WorkbookChecks(CheckCase):
    def test_glyphs_in_workbook(self):
        self.check_rows("glyphs", GLYPH_BOOK_ROWS)

    def test_sumproduct_iferror_in_formulas(self):
        self.check_rows("sumproduct-iferror", SUMPRODUCT_BOOK_ROWS)

    def test_a11y_alt_text(self):
        self.check_rows("a11y-alt-text", A11Y_ROWS["a11y-alt-text"])

    def test_a11y_table_header(self):
        self.check_rows("a11y-table-header", A11Y_ROWS["a11y-table-header"])

    def test_a11y_red_only_negative(self):
        self.check_rows("a11y-red-only-negative", A11Y_ROWS["a11y-red-only-negative"])

    def test_a11y_table_structure(self):
        self.check_rows("a11y-table-structure", A11Y_ROWS["a11y-table-structure"])

    def test_a11y_sheet_name(self):
        self.check_rows("a11y-sheet-name", A11Y_ROWS["a11y-sheet-name"])

    def test_a11y_hyperlink_text(self):
        self.check_rows("a11y-hyperlink-text", A11Y_ROWS["a11y-hyperlink-text"])

    def test_a11y_contrast(self):
        self.check_rows("a11y-contrast", A11Y_ROWS["a11y-contrast"])


class CliRows(CheckCase):
    def test_clean_run_passes_every_check(self):
        self.need_module()
        root = self.new_root()
        write_files(root, {"Module1.bas": vba(CLEAN_MODULE), "Book.xlsx": CLEAN_BOOK})
        run = run_cli(root)
        self.assertEqual(run.verdict, "PASS", "verdict of a clean run")
        self.assertEqual(run.code, 0, "exit code of a clean run")
        self.assertNotIn("nothing to check", run.verdict_line, "a clean run with files must check them")
        self.assertEqual(all_hits(run), [], "a clean run has hit lines")

    def test_red_source_fails_with_a_hit_line(self):
        self.need_module()
        lines = mod("Public Sub Main()", "    ' Caf\u00e9", "End Sub")
        root = self.new_root()
        write_files(root, {"Module1.bas": vba(lines)})
        run = run_cli(root)
        self.assertEqual(run.verdict, "FAIL", "verdict of a red run")
        self.assertEqual(run.code, 1, "exit code of a red run")
        self.assertHit(all_hits(run), hit_at("Module1.bas", "ascii-source", lines, "Caf"))

    def test_unreadable_workbook_is_unknown_never_pass(self):
        cases = {
            "a file that is not a zip": b"not a workbook\n",
            "a zip with no workbook part": zip_bytes({"hello.txt": "hi"}),
        }
        for label, data in cases.items():
            with self.subTest(case=label):
                self.need_module()
                root = self.new_root()
                write_files(root, {"Module1.bas": vba(CLEAN_MODULE), "Book.xlsx": data})
                run = run_cli(root)
                self.assertEqual(run.verdict, "UNKNOWN", "verdict: an unreadable workbook is UNKNOWN")
                self.assertEqual(run.code, 2, "exit code: UNKNOWN is 2")

    def test_no_excel_files_passes_nothing_to_check(self):
        cases = {"an empty folder": {}, "a README only": {"README.md": b"notes\n"}}
        for label, files in cases.items():
            with self.subTest(case=label):
                self.need_module()
                root = self.new_root()
                write_files(root, files)
                run = run_cli(root)
                self.assertEqual(run.verdict, "PASS", "verdict with no Excel files")
                self.assertEqual(run.code, 0, "exit code with no Excel files")
                self.assertIn("nothing to check", run.verdict_line, "the line must say nothing was checked")

    def test_checks_flag_selects_the_checks_that_run(self):
        lines = mod("Public Sub Test(ByVal Tab As Long)", "End Sub")
        root = self.new_root()
        write_files(root, {"Module1.bas": vba(lines)})
        with self.subTest(case="ascii-source alone leaves reserved-names out"):
            self.need_module()
            run = run_cli(root, "ascii-source")
            self.assertEqual(run.verdict, "PASS", "verdict with only ascii-source selected")
            self.assertEqual(run.code, 0, "exit code with only ascii-source selected")
            self.assertEqual(hits(run, "reserved-names"), [], "an unselected check ran")
        with self.subTest(case="reserved-names runs when selected"):
            self.need_module()
            run = run_cli(root, "reserved-names")
            self.assertEqual(run.verdict, "FAIL", "verdict with reserved-names selected")
            self.assertEqual(run.code, 1, "exit code with reserved-names selected")
            self.assertHit(hits(run, "reserved-names"), hit_at("Module1.bas", "reserved-names", lines, "Tab"))

    def test_git_folder_is_not_scanned(self):
        self.need_module()
        root = self.new_root()
        write_files(root, {".git/hooks/sample.bas": vba(["' Caf\u00e9"]), "Module1.bas": vba(CLEAN_MODULE)})
        run = run_cli(root)
        self.assertEqual(run.verdict, "PASS", "verdict: the only hit is under .git")
        self.assertEqual(run.code, 0, "exit code: the only hit is under .git")
        self.assertNotIn("nothing to check", run.verdict_line, "Module1.bas was not checked")
        self.assertEqual(all_hits(run), [], "a file under .git was scanned")

    def test_subfolder_hit_names_its_path(self):
        self.need_module()
        lines = mod("Public Sub Main()", "    ' Caf\u00e9", "End Sub")
        root = self.new_root()
        write_files(root, {"src/Module1.bas": vba(lines)})
        run = run_cli(root, "ascii-source")
        self.assertEqual(run.code, 1, "exit code of a red subfolder file")
        self.assertHit(hits(run, "ascii-source"), r"src[\\/]" + hit_at("Module1.bas", "ascii-source", lines, "Caf"))

    def test_workbook_hit_has_sheet_object_and_detail(self):
        self.need_module()
        root = self.new_root()
        write_files(root, {"Book.xlsx": formula_book(INCIDENT_FORMULA)})
        run = run_cli(root, "sumproduct-iferror")
        self.assertHit(hits(run, "sumproduct-iferror"), r"Book\.xlsx: sumproduct-iferror: [^|]+ \| [^|]+ \| \S")

    def test_warning_only_run_passes_and_counts_the_warning(self):
        self.need_module()
        root = self.new_root()
        write_files(root, {"Book.xlsx": CONTROL_XLSX["a11y-contrast"]})
        run = run_cli(root)
        self.assertEqual(run.verdict, "PASS", "verdict: a WARN does not fail the run")
        self.assertEqual(run.code, 0, "exit code: a WARN does not fail the run")
        self.assertHit(hits(run, "a11y-contrast"), book_hit("Book.xlsx", "a11y-contrast"))
        self.assertTrue(re.search(r"(?i)\b1\b[^\n]*warn|warn[^\n]*\b1\b", run.verdict_line),
                        "the verdict line must count one warning: %s" % run.verdict_line)

    def test_folder_the_os_cannot_list_is_unknown_never_pass(self):
        self.need_module()
        root = self.new_root()
        locked = os.path.join(root, "locked")
        write_files(root, {
            "Module1.bas": vba(CLEAN_MODULE),
            "locked/Module1.bas": vba(mod("Public Sub Test()", "    Dim Tab As Long", "End Sub")),
        })
        control = run_cli_listing_denied(root, os.path.join(root, "nowhere"))
        self.assertTrue(any(re.search(r"locked[\\/]Module1\.bas:\d+: reserved-names: ", ln)
                            for ln in hits(control, "reserved-names")),
                        "control: the locked folder's Dim Tab is not reached without the denial")
        run = run_cli_listing_denied(root, locked)
        self.assertEqual(run.verdict, "UNKNOWN", "verdict: a folder that cannot be listed is UNKNOWN, never PASS")
        self.assertEqual(run.code, 2, "exit code: UNKNOWN is 2")

    def test_vba_project_bin_is_noted_and_the_run_passes(self):
        self.need_module()
        root = self.new_root()
        # The OLE compound-file header and filler: the macro body is never read, so its bytes do not matter.
        vba_bin = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512
        write_files(root, {"Book.xlsm": with_parts(CLEAN_BOOK, {"xl/vbaProject.bin": vba_bin})})
        run = run_cli(root)
        self.assertEqual(run.verdict, "PASS", "verdict: a macro project that is not read does not fail the run")
        self.assertEqual(run.code, 0, "exit code: a macro project that is not read does not fail the run")
        self.assertTrue(any("vbaProject.bin not read" in ln for ln in run.body),
                        "no visible note line says vbaProject.bin not read: %s" % run.text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
