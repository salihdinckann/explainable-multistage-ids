"""
Fill the university thesis template (docs/template/Bitirme_Projesi_Sablonu.docx) with generated content.

The template's own pages (cover, declaration, abstract, özet, acknowledgements, table of contents, lists) keep their
layout; only their text is replaced. The body (chapters, references, appendices) is generated as WordprocessingML in the
template's typography: Times New Roman 12 pt, 1.5 line spacing, justified. The table of contents and the lists of tables
and figures are Word fields that are filled by Word (see update_with_word).
"""
import html
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

TEXT_WIDTH_DXA = 11906 - 2268 - 1134          # A4 minus the template's left (4 cm) and right (2 cm) margins
EMU_PER_DXA = 635
FONT = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
BULLET_NUM_ID = 90


def rpr(bold=False, italic=False, size=24, color=None, extra=""):
    return ("<w:rPr>" + FONT + ("<w:b/><w:bCs/>" if bold else "") + ("<w:i/><w:iCs/>" if italic else "")
            + (f'<w:color w:val="{color}"/>' if color else "") + extra
            + f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/><w:lang w:val="en-US"/></w:rPr>')


def runs(text, bold=False, italic=False, size=24):
    """Text with **bold** and *italic* markup to runs."""
    out = []
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", text):
        if not part:
            continue
        b, i, t = bold, italic, part
        if part.startswith("**"):
            b, t = True, part[2:-2]
        elif part.startswith("*"):
            i, t = True, part[1:-1]
        out.append(f'<w:r>{rpr(b, i, size)}<w:t xml:space="preserve">{escape(t)}</w:t></w:r>')
    return "".join(out)


def para(text="", jc="both", bold=False, italic=False, size=24, line=360, before=0, after=160, ind="", outline=None,
         style=None, keep_next=False, page_break_before=False, raw_runs=None):
    ppr = ((f'<w:pStyle w:val="{style}"/>' if style else "") + ("<w:keepNext/>" if keep_next else "")
           + ("<w:pageBreakBefore/>" if page_break_before else "")
           + f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>' + ind
           + f'<w:jc w:val="{jc}"/>' + (f'<w:outlineLvl w:val="{outline}"/>' if outline is not None else "")
           + rpr(bold, italic, size))
    return f"<w:p><w:pPr>{ppr}</w:pPr>{raw_runs if raw_runs is not None else runs(text, bold, italic, size)}</w:p>"


def page_break():
    return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


def tc_field(text, ident, level=1):
    """Hidden TC entry; the table of contents and the lists of tables and figures are TOC fields over these entries
    (locale independent, and headings need no outline level, so Word shows no collapse arrows next to them)."""
    t = escape(text.replace('"', "'"))
    return ('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
            f'<w:r><w:instrText xml:space="preserve"> TC "{t}" \\f {ident} \\l {level} </w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="end"/></w:r>')


def field_paragraph(instr, placeholder="Right-click and choose Update Field."):
    return ('<w:p><w:pPr><w:spacing w:after="0" w:line="360" w:lineRule="auto"/></w:pPr>'
            '<w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r>'
            f'<w:r><w:instrText xml:space="preserve"> {instr} </w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
            f'<w:r>{rpr()}<w:t>{escape(placeholder)}</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')


class Body:
    """Collects body XML with automatic chapter / section / figure / table numbering."""

    def __init__(self, media_dir):
        self.xml, self.media, self.media_dir = [], [], media_dir
        self.ch = self.sec = self.sub = 0
        self.fig = self.tab = 0
        self.appendix = None
        self.labels = {}

    # ----------------------------------------------------------------- headings
    def chapter(self, title, number=True):
        self.ch += 1 if number else 0
        self.sec = self.sub = self.fig = self.tab = 0
        txt = f"{self.ch}. {title.upper()}" if number else title.upper()
        self.xml.append(para(txt, jc="left", bold=True, after=240, outline=0, keep_next=True, page_break_before=True))

    def appendix_chapter(self, letter, title):
        self.appendix = letter
        self.fig = self.tab = 0
        self.xml.append(para(f"APPENDIX {letter}: {title.upper()}", jc="left", bold=True, after=240, outline=0,
                             keep_next=True, page_break_before=True))

    def section(self, title):
        self.sec += 1
        self.sub = 0
        self.xml.append(para(f"{self.ch}.{self.sec}. {title}", jc="left", bold=True, before=240, after=120, outline=1,
                             keep_next=True))

    def subsection(self, title):
        self.sub += 1
        self.xml.append(para(f"{self.ch}.{self.sec}.{self.sub}. {title}", jc="left", bold=True, italic=False, before=160,
                             after=100, outline=2, keep_next=True))

    def heading_plain(self, title):
        self.xml.append(para(title, jc="left", bold=True, before=120, after=80, keep_next=True))

    # ----------------------------------------------------------------- text
    def p(self, text):
        self.xml.append(para(text))

    def note(self, text):
        self.xml.append(para(text, size=20, italic=True, line=276, after=160))

    def equation(self, text, label=None):
        self.xml.append(para(text, jc="center", italic=True, before=60, after=160))

    def bullets(self, items, numbered=False):
        for k, t in enumerate(items, 1):
            if numbered:
                self.xml.append(para(t, ind='<w:ind w:left="567" w:hanging="425"/>', after=80,
                                     raw_runs=runs(f"{k}.") + '<w:r><w:tab/></w:r>' + runs(t)))
            else:
                ppr = (f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{BULLET_NUM_ID}"/></w:numPr>'
                       '<w:spacing w:before="0" w:after="80" w:line="360" w:lineRule="auto"/>'
                       '<w:ind w:left="567" w:hanging="283"/><w:jc w:val="both"/>' + rpr())
                self.xml.append(f"<w:p><w:pPr>{ppr}</w:pPr>{runs(t)}</w:p>")

    def reference(self, text):
        self.xml.append(para(text, ind='<w:ind w:left="567" w:hanging="567"/>', line=276, after=120))

    # ----------------------------------------------------------------- numbering helpers
    def _num(self, kind):
        prefix = self.appendix if self.appendix else str(self.ch)
        if kind == "fig":
            self.fig += 1
            return f"{prefix}.{self.fig}"
        self.tab += 1
        return f"{prefix}.{self.tab}"

    def ref(self, key):
        return self.labels[key]

    def resolve(self, xml):
        """Replace {F:key} placeholders by the figure labels assigned while building."""
        xml = re.sub(r"\{F:([A-Za-z0-9_]+)\}", lambda m: self.labels[m.group(1)], xml)
        # a group label is plural: "Figures 6.4–6.6 shows" -> "show"
        verbs = {"shows": "show", "compares": "compare", "breaks": "break", "relates": "relate",
                 "summarises": "summarise", "gives": "give", "illustrates": "illustrate"}
        return re.sub(r"(Figures \d+\.\d+–\d+\.\d+(?:</w:t>(?:(?!</w:p>).){0,300}?<w:t[^>]*>)?\s+)(" + "|".join(verbs) + r")\b",
                      lambda m: m.group(1) + verbs[m.group(2)], xml)

    # ----------------------------------------------------------------- figures and tables
    def figure(self, path, caption, width_frac=1.0, key=None):
        """One figure, or a group: path = [(path, caption prefix), ...] gives one numbered figure per panel."""
        if isinstance(path, list):
            nums = [self._single_figure(p, f"{pre}: {caption}" if pre else caption, width_frac) for p, pre in path]
            if key:
                self.labels[key] = f"Figure {nums[0]}" if len(nums) == 1 else f"Figures {nums[0]}–{nums[-1]}"
            return self.labels.get(key)
        n = self._single_figure(path, caption, width_frac)
        if key:
            self.labels[key] = f"Figure {n}"
        return f"Figure {n}"

    def _single_figure(self, path, caption, width_frac):
        n = self._num("fig")
        path = Path(path)
        w_px, h_px = Image.open(path).size
        cx = int(TEXT_WIDTH_DXA * EMU_PER_DXA * width_frac)
        cy = int(cx * h_px / w_px)
        max_cy = int(7.4 * 914400)                     # keep a figure on one page
        if cy > max_cy:
            cx, cy = int(cx * max_cy / cy), max_cy
        idx = len(self.media) + 1
        rid = f"rIdGen{idx}"
        name = f"gen_image{idx}{path.suffix.lower()}"
        shutil.copy(path, self.media_dir / name)
        self.media.append((rid, name))
        drawing = (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
                   f'<wp:docPr id="{1000 + idx}" name="Figure {idx}"/><wp:cNvGraphicFramePr>'
                   '<a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/>'
                   '</wp:cNvGraphicFramePr><a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                   '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                   '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                   f'<pic:nvPicPr><pic:cNvPr id="{idx}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
                   f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                   f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
                   '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
                   '</wp:inline></w:drawing></w:r>')
        self.xml.append('<w:p><w:pPr><w:keepNext/><w:spacing w:before="120" w:after="60" w:line="240" w:lineRule="auto"/>'
                        f'<w:jc w:val="center"/></w:pPr>{drawing}</w:p>')
        cap = runs(f"Figure {n}.", bold=True, size=22) + runs(" " + caption, size=22)
        cap += tc_field(f"Figure {n}. {re.sub(r'[*]', '', caption)}", "F")
        self.xml.append('<w:p><w:pPr><w:pStyle w:val="FigCap"/><w:spacing w:before="0" w:after="240" w:line="276" '
                        f'w:lineRule="auto"/><w:jc w:val="center"/></w:pPr>{cap}</w:p>')
        return n

    def table(self, header, rows, caption, widths=None, size=20, key=None, first_col_left=True):
        n = self._num("tab")
        if key:
            self.labels[key] = f"Table {n}"
        cap = runs(f"Table {n}.", bold=True, size=22) + runs(" " + caption, size=22)
        cap += tc_field(f"Table {n}. {re.sub(r'[*]', '', caption)}", "T")
        self.xml.append('<w:p><w:pPr><w:pStyle w:val="TabCap"/><w:keepNext/><w:spacing w:before="120" w:after="80" '
                        f'w:line="276" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr>{cap}</w:p>')
        k = len(header)
        keep_all = len(rows) <= 12         # small tables stay on one page
        widths = widths or [1] * k
        tot = sum(widths)
        ws = [int(TEXT_WIDTH_DXA * w / tot) for w in widths]
        border = '<w:{0} w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
        borders = "".join(border.format(b) for b in ("top", "left", "bottom", "right", "insideH", "insideV"))
        out = [f'<w:tbl><w:tblPr><w:tblW w:w="{sum(ws)}" w:type="dxa"/><w:jc w:val="center"/><w:tblBorders>{borders}'
               '</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="70" w:type="dxa"/>'
               '<w:right w:w="70" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'
               + "".join(f'<w:gridCol w:w="{w}"/>' for w in ws) + "</w:tblGrid>"]
        for ri, row in enumerate([header] + list(rows)):
            head = ri == 0
            trpr = "<w:trPr><w:cantSplit/>" + ("<w:tblHeader/>" if head else "") + "</w:trPr>"
            cells = []
            for ci, val in enumerate(row):
                shade = '<w:shd w:val="clear" w:color="auto" w:fill="D9E2F3"/>' if head else ""
                jc = "left" if (ci == 0 and first_col_left) else "center"
                cells.append(f'<w:tc><w:tcPr><w:tcW w:w="{ws[ci]}" w:type="dxa"/>{shade}<w:vAlign w:val="center"/></w:tcPr>'
                             f'<w:p><w:pPr>{"<w:keepNext/>" if (head or keep_all) else ""}<w:spacing w:before="20" w:after="20" w:line="240" w:lineRule="auto"/>'
                             f'<w:jc w:val="{jc}"/></w:pPr>{runs(str(val), bold=head, size=size)}</w:p></w:tc>')
            out.append(f"<w:tr>{trpr}{''.join(cells)}</w:tr>")
        out.append("</w:tbl>")
        self.xml.append("".join(out))
        self.xml.append(para("", after=120, line=240))
        return f"Table {n}"


# ===================================================================== template handling
def top_level_elements(body):
    return re.findall(r"<w:p[ >].*?</w:p>|<w:tbl>.*?</w:tbl>|<w:sdt>.*?</w:sdt>", body, re.S)


def text_of(el):
    return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", el))


def set_text(el, new_text):
    """Replace the visible text of a template paragraph, keeping its paragraph and first-run formatting."""
    ppr = re.search(r"<w:pPr>.*?</w:pPr>", el, re.S)
    first_rpr = re.search(r"<w:r[ >].*?(<w:rPr>.*?</w:rPr>)", el, re.S)
    rp = first_rpr.group(1) if first_rpr else rpr()
    head = re.match(r"<w:p[^>]*>", el).group(0)
    return f'{head}{ppr.group(0) if ppr else ""}<w:r>{rp}<w:t xml:space="preserve">{escape(new_text)}</w:t></w:r></w:p>'


def with_outline(el, level=0):
    """Give a template heading an outline level so the TOC field lists it."""
    if "<w:outlineLvl" in el:
        return el
    return re.sub(r"(<w:pPr>)", rf'\1<w:outlineLvl w:val="{level}"/>', el, count=1) if "<w:pPr>" in el else el


def patch_styles(styles_xml):
    """TOC entry styles in Times New Roman with right-aligned dot leaders; caption styles for the figure/table lists."""
    toc = ('<w:style w:type="paragraph" w:styleId="TOC{n}"><w:name w:val="toc {n}"/><w:basedOn w:val="Normal"/>'
           '<w:next w:val="Normal"/><w:uiPriority w:val="39"/><w:unhideWhenUsed/><w:pPr><w:tabs>'
           f'<w:tab w:val="right" w:leader="dot" w:pos="{TEXT_WIDTH_DXA}"/></w:tabs>'
           '<w:spacing w:before="0" w:after="60" w:line="300" w:lineRule="auto"/><w:ind w:left="{ind}"/><w:jc w:val="left"/>'
           '</w:pPr><w:rPr>' + FONT + '<w:sz w:val="24"/><w:szCs w:val="24"/><w:lang w:val="en-US"/></w:rPr></w:style>')
    for n, ind in ((1, 0), (2, 284), (3, 567)):
        styles_xml = re.sub(rf'<w:style w:type="paragraph" w:styleId="TOC{n}">.*?</w:style>', "", styles_xml, flags=re.S)
        styles_xml = styles_xml.replace("</w:styles>", toc.replace("{n}", str(n)).replace("{ind}", str(ind)) + "</w:styles>")
    cap = ('<w:style w:type="paragraph" w:customStyle="1" w:styleId="{id}"><w:name w:val="{id}"/><w:basedOn w:val="Normal"/>'
           '<w:qFormat/><w:pPr><w:jc w:val="center"/></w:pPr><w:rPr>' + FONT +
           '<w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="en-US"/></w:rPr></w:style>')
    for cid in ("FigCap", "TabCap"):
        if f'w:styleId="{cid}"' not in styles_xml:
            styles_xml = styles_xml.replace("</w:styles>", cap.replace("{id}", cid) + "</w:styles>")
    return styles_xml


def patch_numbering(num_xml):
    if f'w:numId="{BULLET_NUM_ID}"' in num_xml:
        return num_xml
    absn = (f'<w:abstractNum w:abstractNumId="{BULLET_NUM_ID}"><w:multiLevelType w:val="singleLevel"/>'
            '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/>'
            '<w:pPr><w:ind w:left="567" w:hanging="283"/></w:pPr><w:rPr>' + FONT + '</w:rPr></w:lvl></w:abstractNum>')
    num = f'<w:num w:numId="{BULLET_NUM_ID}"><w:abstractNumId w:val="{BULLET_NUM_ID}"/></w:num>'
    first_num = num_xml.index("<w:num ")
    num_xml = num_xml[:first_num] + absn + num_xml[first_num:]
    return num_xml.replace("</w:numbering>", num + "</w:numbering>")


def outline_to_tc(document_xml):
    """Replace every heading outline level by a hidden TC entry (identifier C) for the table of contents."""
    def one(m):
        el = m.group(0)
        lv = re.search(r'<w:outlineLvl w:val="(\d)"/>', el)
        if not lv:
            return el
        el = el.replace(lv.group(0), "")
        text = html.unescape("".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", el))).strip()
        return el[:-len("</w:p>")] + tc_field(text, "C", int(lv.group(1)) + 1) + "</w:p>" if text else el
    return re.sub(r"<w:p(?: [^>]*)?>(?:(?!</w:p>).)*</w:p>", one, document_xml, flags=re.S)


def write_docx(template, out_docx, document_xml, styles_xml, numbering_xml, media, media_dir):
    document_xml = outline_to_tc(document_xml)
    document_xml = re.sub(r'<w:pStyle w:val="(?:Balk|Heading)\d"/>', "", document_xml)  # e.g. the template's page-break paragraph
    styles_xml = re.sub(r'<w:outlineLvl w:val="\d"/>', "", styles_xml)  # template heading styles: no collapse arrows
    with zipfile.ZipFile(template) as zin, zipfile.ZipFile(out_docx, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                data = document_xml.encode("utf-8")
            elif item.filename == "word/styles.xml":
                data = styles_xml.encode("utf-8")
            elif item.filename == "word/numbering.xml":
                data = numbering_xml.encode("utf-8")
            elif item.filename == "word/_rels/document.xml.rels":
                rels = data.decode("utf-8")
                add = "".join(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                              f'relationships/image" Target="media/{name}"/>' for rid, name in media)
                data = rels.replace("</Relationships>", add + "</Relationships>").encode("utf-8")
            elif item.filename == "[Content_Types].xml":
                ct = data.decode("utf-8")
                if 'Extension="png"' not in ct:
                    ct = ct.replace("<Default ", '<Default Extension="png" ContentType="image/png"/><Default ', 1)
                data = ct.encode("utf-8")
            zout.writestr(item, data)
        for _, name in media:
            zout.write(media_dir / name, f"word/media/{name}")


def update_with_word(docx, pdf, replace=None):
    """Open in Word, update all fields (TOC, lists), fill the page count placeholder, save and export PDF."""
    replace = replace or {}
    ps = f"""
$ErrorActionPreference = 'Stop'
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {{
  $d = $w.Documents.Open('{docx}')
  $d.Fields.Update() | Out-Null
  foreach ($t in $d.TablesOfContents) {{ $t.Update() | Out-Null }}
  $d.Repaginate()
  $pages = $d.ComputeStatistics(2)
  $body = $d.Range($d.Sections($d.Sections.Count).Range.Start, $d.Content.End).ComputeStatistics(2)
  foreach ($k in @({', '.join("'" + k + "'" for k in replace)})) {{
    $f = $d.Content.Find
    $val = if ($k -eq '{{PAGES}}') {{ "$pages" }} else {{ '' }}
    $f.Execute($k, $false, $false, $false, $false, $false, $true, 1, $false, $val, 2) | Out-Null
  }}
  foreach ($t in $d.TablesOfContents) {{ $t.Update() | Out-Null; $t.Range.Font.Bold = 0 }}
  $d.Save()
  $d.ExportAsFixedFormat('{pdf}', 17)
  Write-Output "pages=$pages body=$body"
  $d.Close($false)
}} finally {{ $w.Quit() }}
"""
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    print(r.stdout.strip(), r.stderr.strip()[-2000:])
    return r.stdout
