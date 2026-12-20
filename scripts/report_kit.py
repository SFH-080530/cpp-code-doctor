"""Helpers for building the course-design report from the official template.

The builder preserves the template's cover and teacher-evaluation table, removes
the green instruction text and example body, and rebuilds the content section
with the required fonts, spacing, figure/table captions and page numbers.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterable, Sequence
from xml.sax.saxutils import escape as xml_escape

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONT_SONG = "宋体"
FONT_HEI = "黑体"
FONT_MONO = "Consolas"
BLACK = RGBColor(0, 0, 0)
GREEN = RGBColor(0, 128, 0)

INLINE_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\{\{\d+\}\}|\{\{fn:.+?\}\})")


def _set_run_font(run, name: str, size: float | None = None, *, bold: bool | None = None,
                  italic: bool | None = None, color: RGBColor | None = None,
                  superscript: bool | None = None) -> None:
    run.font.name = name
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    if superscript is not None:
        run.font.superscript = superscript
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    rfonts.set(qn("w:eastAsia"), name)
    rfonts.set(qn("w:cs"), name)


def _set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def _set_cell_margins(cell, top=60, start=90, bottom=60, end=90) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for tag, value in (("w:top", top), ("w:start", start), ("w:bottom", bottom), ("w:end", end)):
        node = tc_mar.find(qn(tag))
        if node is None:
            node = OxmlElement(tag)
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def _add_page_field(paragraph) -> None:
    run = paragraph.add_run("第 ")
    _set_run_font(run, FONT_SONG, 9)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run2 = paragraph.add_run()
    run2._r.append(fld_begin)
    run2._r.append(instr)
    run2._r.append(fld_end)
    _set_run_font(run2, FONT_SONG, 9)
    run3 = paragraph.add_run(" 页")
    _set_run_font(run3, FONT_SONG, 9)


class ReportBuilder:
    def __init__(self, template_path: str | Path, out_path: str | Path, cover: dict[str, str] | None = None):
        self.template_path = Path(template_path)
        self.out_path = Path(out_path)
        self.cover = cover or {}
        self.doc = Document(str(self.template_path))
        self.fig_no = 0
        self.tab_no = 0
        self.footnotes: list[tuple[int, str]] = []
        self._footnote_next = 1
        self._prepare_document()

    # ------------------------------------------------------------------ cover
    def _prepare_document(self) -> None:
        self._clean_cover()
        self._fill_cover()
        self._clean_body()
        self._add_page_numbers()

    def _remove_paragraph(self, p) -> None:
        el = p._element
        parent = el.getparent()
        if parent is not None:
            parent.remove(el)

    def _clean_cover(self) -> None:
        # Remove template labels / green notes, keep the cover, the teacher
        # comment table and the section break.
        for p in list(self.doc.paragraphs):
            text = p.text.strip()
            if text.startswith("附件2") or "封面纸推荐用" in text or "编辑完后需将全文绿色说明文字删除" in text:
                self._remove_paragraph(p)
        # Keep only cover content + teacher table + section break; drop the
        # template's example body. The final sectPr must remain.
        body = self.doc.element.body
        children = list(body)
        sect_break = None
        for child in children:
            if child.tag == qn("w:p"):
                ppr = child.find(qn("w:pPr"))
                if ppr is not None and ppr.find(qn("w:sectPr")) is not None:
                    sect_break = child
                    break
        if sect_break is None:
            raise RuntimeError("模板中未找到封面所在节的 section break")
        found = False
        for child in list(body):
            if child is sect_break:
                found = True
                continue
            if found and child.tag != qn("w:sectPr"):
                body.remove(child)

    def _fill_cover(self) -> None:
        title = self.cover.get("title", "基于 C++ 知识的代码修改和学习助手")
        title_display = self.cover.get("title_display", title)
        for p in self.doc.paragraphs:
            if p.text.strip().startswith("题目："):
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                runs = p.runs
                if runs:
                    runs[0].text = "题目："
                    _set_run_font(runs[0], FONT_HEI, 22, bold=True, color=BLACK)
                parts = title_display.split("\n")
                if len(runs) >= 2:
                    runs[1].text = parts[0]
                    _set_run_font(runs[1], FONT_HEI, 22, bold=True, color=BLACK)
                    for part in parts[1:]:
                        r = p.add_run()
                        r.add_break()
                        r.add_text(part)
                        _set_run_font(r, FONT_HEI, 22, bold=True, color=BLACK)
                else:
                    r = p.add_run(parts[0])
                    _set_run_font(r, FONT_HEI, 22, bold=True, color=BLACK)
                    for part in parts[1:]:
                        r = p.add_run()
                        r.add_break()
                        r.add_text(part)
                        _set_run_font(r, FONT_HEI, 22, bold=True, color=BLACK)
                break

        labels = {
            "学  院": self.cover.get("college", "电力学院"),
            "专  业": self.cover.get("major", "________"),
            "学生姓名": self.cover.get("name", "________"),
            "学生学号": self.cover.get("student_id", "________"),
            "指导教师": self.cover.get("advisor", "唐文虎"),
            "课程编号": self.cover.get("course_no", "________"),
            "课程学分": self.cover.get("credits", "2"),
            "起始日期": self.cover.get("start_date", "2026/12/09"),
        }
        for p in self.doc.paragraphs:
            text = p.text
            for label, value in labels.items():
                normalized = label.replace(" ", "")
                if normalized and normalized in text.replace(" ", ""):
                    runs = p.runs
                    if not runs:
                        continue
                    # Replace only the value run, preserving its underline and
                    # the label's formatting. The last run is the value.
                    runs[-1].text = f"   {value}   "
                    _set_run_font(runs[-1], FONT_SONG, 15, bold=True)
                    break

    def _clean_body(self) -> None:
        pass

    def _add_page_numbers(self) -> None:
        # Section 1 is the content section (section 0 is cover + table).
        if len(self.doc.sections) < 2:
            return
        footer = self.doc.sections[1].footer
        p = footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        _add_page_field(p)

    # ------------------------------------------------------------- formatting
    def _blank(self, size: float = 12) -> None:
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(20)
        r = p.add_run("")
        _set_run_font(r, FONT_SONG, size)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT

    def footnote_ref(self, p, text: str) -> None:
        """Append a real Word footnote reference and remember its text."""
        fid = self._footnote_next
        self._footnote_next += 1
        self.footnotes.append((fid, text))
        run = p.add_run()
        rpr = OxmlElement("w:rPr")
        va = OxmlElement("w:vertAlign")
        va.set(qn("w:val"), "superscript")
        rpr.append(va)
        run._r.append(rpr)
        ref = OxmlElement("w:footnoteReference")
        ref.set(qn("w:id"), str(fid))
        run._r.append(ref)

    def _inline(self, p, text: str, *, default_size: float = 12, bold_default: bool = False,
                color: RGBColor | None = None) -> None:
        for token in INLINE_RE.split(text):
            if not token:
                continue
            m_fn = re.fullmatch(r"\{\{fn:(.+?)\}\}", token)
            if m_fn:
                self.footnote_ref(p, m_fn.group(1))
                continue
            m_cite = re.fullmatch(r"\{\{(\d+)\}\}", token)
            if m_cite:
                r = p.add_run(f"[{m_cite.group(1)}]")
                _set_run_font(r, FONT_SONG, default_size, bold=False, superscript=True, color=color)
            elif token.startswith("**") and token.endswith("**") and len(token) > 4:
                r = p.add_run(token[2:-2])
                _set_run_font(r, FONT_SONG, default_size, bold=True, color=color)
            elif token.startswith("`") and token.endswith("`") and len(token) > 2:
                r = p.add_run(token[1:-1])
                _set_run_font(r, FONT_MONO, default_size - 1, bold=bold_default, color=color)
            else:
                r = p.add_run(token)
                _set_run_font(r, FONT_SONG, default_size, bold=bold_default, color=color)

    def add_title(self, text: str) -> None:
        self._blank()
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(28)
        r = p.add_run(text)
        _set_run_font(r, FONT_SONG, 16, bold=True)
        self._blank()

    def h1(self, text: str) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(20)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        _set_run_font(r, FONT_SONG, 14, bold=True)

    def h2(self, text: str) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(20)
        p.paragraph_format.keep_with_next = True
        self._inline(p, text, default_size=12, bold_default=True)

    def p(self, text: str, *, indent: bool = True) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(20)
        p.paragraph_format.left_indent = Pt(0)
        p.paragraph_format.right_indent = Pt(0)
        p.paragraph_format.first_line_indent = Pt(24) if indent else Pt(0)
        self._inline(p, text)

    def item(self, text: str) -> None:
        """A list-like paragraph without a Word list style (stable layout)."""
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(20)
        p.paragraph_format.left_indent = Pt(24)
        p.paragraph_format.first_line_indent = Pt(-12)
        self._inline(p, text)

    def caption(self, text: str) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(18)
        r = p.add_run(text)
        _set_run_font(r, FONT_SONG, 10.5, bold=False)

    def fig(self, image_path: str | Path, caption: str, *, width_cm: float = 15.2) -> None:
        path = Path(image_path)
        if not path.exists():
            raise FileNotFoundError(path)
        self.fig_no += 1
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        p.add_run().add_picture(str(path), width=Cm(width_cm))
        self.caption(f"图{self.fig_no} {caption}")

    def table(self, headers: Sequence[str], rows: Iterable[Sequence[Any]], caption: str,
              *, widths_cm: Sequence[float] | None = None, font_size: float = 9.5,
              align_center: bool = True) -> None:
        self.tab_no += 1
        self.caption(f"表{self.tab_no} {caption}")
        rows = [list(r) for r in rows]
        table = self.doc.add_table(rows=1, cols=len(headers))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = True
        # The supplied template has no "Table Grid" style; draw borders directly.
        tbl_pr = table._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            node = OxmlElement(f"w:{edge}")
            node.set(qn("w:val"), "single")
            node.set(qn("w:sz"), "4")
            node.set(qn("w:space"), "0")
            node.set(qn("w:color"), "808080")
            borders.append(node)
        tbl_pr.append(borders)
        # Repeat the header row when a long table spans pages, and avoid
        # splitting a row across pages.
        header_tr_pr = table.rows[0]._tr.get_or_add_trPr()
        tbl_header = OxmlElement("w:tblHeader")
        tbl_header.set(qn("w:val"), "true")
        header_tr_pr.append(tbl_header)
        hdr = table.rows[0].cells
        for i, h in enumerate(headers):
            hdr[i].text = ""
            p = hdr[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(h))
            _set_run_font(r, FONT_SONG, font_size, bold=True)
            hdr[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_shading(hdr[i], "EAF3EF")
            _set_cell_margins(hdr[i])
        for row in rows:
            cells = table.add_row().cells
            for i, val in enumerate(row):
                cells[i].text = ""
                p = cells[i].paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER if align_center else WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
                r = p.add_run(str(val))
                _set_run_font(r, FONT_SONG, font_size)
                cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                _set_cell_margins(cells[i])
        # Keep every data row intact across page breaks (header row repeats).
        for row in table.rows:
            tr_pr = row._tr.get_or_add_trPr()
            cant = OxmlElement("w:cantSplit")
            cant.set(qn("w:val"), "true")
            tr_pr.append(cant)
        if widths_cm:
            table.autofit = False
            tbl_pr = table._tbl.tblPr
            layout = OxmlElement("w:tblLayout")
            layout.set(qn("w:type"), "fixed")
            tbl_pr.append(layout)
            total_twips = int(sum(widths_cm) * 567)
            tbl_w = tbl_pr.find(qn("w:tblW"))
            if tbl_w is None:
                tbl_w = OxmlElement("w:tblW")
                tbl_pr.append(tbl_w)
            tbl_w.set(qn("w:w"), str(total_twips))
            tbl_w.set(qn("w:type"), "dxa")
            for i, w in enumerate(widths_cm):
                table.columns[i].width = Cm(w)
            for row in table.rows:
                for i, w in enumerate(widths_cm):
                    row.cells[i].width = Cm(w)
        # spacer after table
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(0)
        sp.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        sp.paragraph_format.line_spacing = Pt(6)

    def references(self, entries: Sequence[str]) -> None:
        self.h1("参考文献")
        # The template asks for a 3号 (16pt) bold centered heading; override the
        # paragraph just created.
        p = self.doc.paragraphs[-1]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(6)
        for run in p.runs:
            _set_run_font(run, FONT_SONG, 16, bold=True)
        for i, entry in enumerate(entries, 1):
            ep = self.doc.add_paragraph()
            ep.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            ep.paragraph_format.space_before = Pt(0)
            ep.paragraph_format.space_after = Pt(0)
            ep.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            ep.paragraph_format.line_spacing = Pt(20)
            ep.paragraph_format.left_indent = Pt(0)
            ep.paragraph_format.first_line_indent = Pt(0)
            r = ep.add_run(f"[{i}] {entry}")
            _set_run_font(r, FONT_SONG, 10.5)

    def page_break(self) -> None:
        from docx.enum.text import WD_BREAK

        p = self.doc.add_paragraph()
        p.add_run().add_break(WD_BREAK.PAGE)

    def _attach_footnotes(self) -> None:
        if not self.footnotes:
            return
        # Skip if the template already had a footnotes part.
        existing = [p for p in self.doc.part.package.parts if str(p.partname) == "/word/footnotes.xml"]
        if existing:
            self.doc.part.relate_to(existing[0], RT.FOOTNOTES)
            return
        body = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">',
            '<w:footnote w:type="separator" w:id="-1"><w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
            '<w:r><w:separator/></w:r></w:p></w:footnote>',
            '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
            '<w:r><w:continuationSeparator/></w:r></w:p></w:footnote>',
        ]
        for fid, text in self.footnotes:
            body.append(
                f'<w:footnote w:id="{fid}"><w:p>'
                '<w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
                '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>'
                '<w:r><w:rPr><w:rFonts w:ascii="宋体" w:hAnsi="宋体" w:eastAsia="宋体"/><w:sz w:val="18"/></w:rPr>'
                f'<w:t xml:space="preserve"> {xml_escape(text)}</w:t></w:r>'
                '</w:p></w:footnote>'
            )
        body.append("</w:footnotes>")
        blob = "".join(body).encode("utf-8")
        part = Part(
            PackURI("/word/footnotes.xml"),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml",
            blob,
            self.doc.part.package,
        )
        self.doc.part.relate_to(part, RT.FOOTNOTES)

    def save(self) -> Path:
        self.out_path.parent.mkdir(parents=True, exist_ok=True)
        self._attach_footnotes()
        self.doc.save(str(self.out_path))
        return self.out_path
