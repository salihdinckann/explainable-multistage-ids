// Render a report spec (JSON) to .docx. Usage: node make_doc.js spec.json out.docx
// Block types: h1, h2, h3, p, bullets, table, image, caption, note, pagebreak. Text "**x**" = bold.
const fs = require("fs");
const { Document, Packer, Paragraph, TextRun, AlignmentType, HeadingLevel, Table, TableRow, TableCell, WidthType,
  ShadingType, BorderStyle, Footer, PageNumber, LevelFormat, ImageRun, PageBreak } = require("docx");

const [, , SPEC, OUT] = process.argv;
const spec = JSON.parse(fs.readFileSync(SPEC, "utf8"));
const FONT = "Times New Roman";
const W = 9638; // text width in DXA: A4 with 2 cm side margins

const runs = (text, o = {}) => String(text).split(/(\*\*[^*]+\*\*)/).filter(Boolean).map(s =>
  s.startsWith("**") ? new TextRun({ text: s.slice(2, -2), font: FONT, size: o.size || 22, bold: true, italics: o.italics })
                     : new TextRun({ text: s, font: FONT, size: o.size || 22, bold: o.bold, italics: o.italics }));
const border = { style: BorderStyle.SINGLE, size: 4, color: "A0A0A0" };
const borders = { top: border, bottom: border, left: border, right: border };

function table(b) {
  const n = b.header.length;
  const widths = b.widths || Array(n).fill(Math.floor(W / n));
  const scale = W / widths.reduce((a, c) => a + c, 0);
  const ws = widths.map(x => Math.floor(x * scale));
  const mk = (cells, head) => new TableRow({
    tableHeader: head,
    children: cells.map((c, i) => new TableCell({
      width: { size: ws[i], type: WidthType.DXA }, borders,
      margins: { top: 40, bottom: 40, left: 80, right: 80 },
      ...(head ? { shading: { type: ShadingType.CLEAR, color: "auto", fill: "E4ECF6" } } : {}),
      children: [new Paragraph({ alignment: i === 0 ? AlignmentType.LEFT : AlignmentType.CENTER, spacing: { after: 0 },
        children: runs(c, { size: b.size || 19, bold: head }) })],
    })),
  });
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: ws,
    rows: [mk(b.header, true), ...b.rows.map(r => mk(r, false))] });
}

const children = [
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 80 }, children: runs(spec.title, { size: 30, bold: true }) }),
  ...(spec.subtitle || []).map(s => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 40 }, children: runs(s, { size: 21, italics: true }) })),
  new Paragraph({ spacing: { after: 160 } }),
];
for (const b of spec.blocks) {
  if (b.type === "h1") children.push(new Paragraph({ heading: HeadingLevel.HEADING_1, children: runs(b.text, { size: 28, bold: true }) }));
  else if (b.type === "h2") children.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: runs(b.text, { size: 24, bold: true }) }));
  else if (b.type === "h3") children.push(new Paragraph({ heading: HeadingLevel.HEADING_3, children: runs(b.text, { size: 22, bold: true }) }));
  else if (b.type === "p") children.push(new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { line: 288, after: 120 }, children: runs(b.text) }));
  else if (b.type === "note") children.push(new Paragraph({ spacing: { after: 120 }, children: runs(b.text, { size: 18, italics: true }) }));
  else if (b.type === "bullets") b.items.forEach(t => children.push(new Paragraph({ numbering: { reference: "bullets", level: 0 },
    alignment: AlignmentType.JUSTIFIED, spacing: { line: 276, after: 60 }, children: runs(t) })));
  else if (b.type === "table") { children.push(table(b)); children.push(new Paragraph({ spacing: { after: 140 } })); }
  else if (b.type === "image") {
    const w = b.width || 600, h = Math.round(w * b.ratio);
    children.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 80, after: 40 }, keepNext: true,
      children: [new ImageRun({ type: "png", data: fs.readFileSync(b.path), transformation: { width: w, height: h } })] }));
  }
  else if (b.type === "caption") children.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 }, children: runs(b.text, { size: 19, italics: true }) }));
  else if (b.type === "pagebreak") children.push(new Paragraph({ children: [new PageBreak()] }));
}

const head = (id, size, before) => ({ id, name: id.replace("Heading", "Heading "), basedOn: "Normal", next: "Normal", quickFormat: true,
  run: { font: FONT, size, bold: true }, paragraph: { spacing: { before, after: 100 }, keepNext: true, outlineLevel: Number(id.slice(-1)) - 1 } });
const doc = new Document({
  styles: { default: { document: { run: { font: FONT, size: 22 } } },
    paragraphStyles: [head("Heading1", 28, 280), head("Heading2", 24, 220), head("Heading3", 22, 160)] },
  numbering: { config: [{ reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
    style: { paragraph: { indent: { left: 600, hanging: 300 } } } }] }] },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 18 })] })] }) },
    children,
  }],
});
Packer.toBuffer(doc).then(buf => { fs.writeFileSync(OUT, buf); console.log("written", OUT); });
