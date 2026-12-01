// Build the group report as an editable Word file from report.json.
// Layout follows cw2026-paper.sty: A4, 17/18 mm margins, 10 pt sans body,
// title across the page, two columns 7 mm apart, footer with page number.
const fs = require('fs');
const path = require('path');
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell,
  AlignmentType, BorderStyle, WidthType, SectionType, Footer, Header, PageNumber, PageBreak,
  TabStopType, ShadingType,
} = require('docx');

const [, , jsonPath, outPath, fontArg, sizeArg] = process.argv;
const data = JSON.parse(fs.readFileSync(jsonPath, 'utf8'));
const FONT = fontArg || 'Arial';
const BODY = Number(sizeArg || 20);         // half-points (20 = 10 pt)
const MONO = 'Courier New';
const FIGSCALE = Number(process.env.FIGSCALE || 1);
const MM = 56.6929;                          // twips per mm
const COLW_MM = (210 - 34 - 7) / 2;          // 84.5 mm column

function runs(list, base = {}) {
  const out = [];
  for (const r of list) {
    const opts = { font: r.m ? MONO : FONT, size: base.size || BODY, bold: !!(r.b || base.bold), italics: !!r.i };
    if (r.m) opts.size = (base.size || BODY) - 2;
    // subscripts such as d_twin inside maths
    const parts = r.i ? r.t.split(/(_[a-z]+)/) : [r.t];
    for (const p of parts) {
      if (!p) continue;
      if (p.startsWith('_')) out.push(new TextRun({ ...opts, text: p.slice(1), subScript: true }));
      else out.push(new TextRun({ ...opts, text: p.replace(/ {2,}/g, ' ') }));
    }
  }
  return out;
}

const para = (children, o = {}) => new Paragraph({
  children, alignment: o.align || AlignmentType.JUSTIFIED,
  spacing: { before: o.before ?? 0, after: o.after ?? 60, line: o.line ?? 240 },
  keepNext: !!o.keepNext, keepLines: !!o.keepLines,
});

const children = [];
let tableNo = 0;
for (const b of data.blocks) {
  if (b.type === 'pagebreak') {
    children.push(new Paragraph({ children: [new PageBreak()] }));
  } else if (b.type === 'h1') {
    children.push(new Paragraph({ children: [new TextRun({ text: b.text, font: FONT, bold: true, size: BODY + 4 })],
      spacing: { before: 120, after: 40 }, keepNext: true }));
  } else if (b.type === 'h2') {
    children.push(new Paragraph({ children: [new TextRun({ text: b.text, font: FONT, bold: true, size: BODY })],
      spacing: { before: 80, after: 30 }, keepNext: true }));
  } else if (b.type === 'p') {
    const size = b.small ? BODY - 2 : BODY;
    children.push(para(runs(b.runs, { size }), { align: b.small ? AlignmentType.LEFT : AlignmentType.JUSTIFIED }));
  } else if (b.type === 'ref') {
    children.push(para(runs(b.runs, { size: BODY - 4 }), { align: AlignmentType.LEFT, after: 20 }));
  } else if (b.type === 'fig') {
    const aspect = b.wpt / b.hpt;
    let wmm = Math.min(COLW_MM, b.hmm * FIGSCALE * aspect);
    let hmm = wmm / aspect;
    const px = (mm) => Math.round(mm / 25.4 * 96);
    children.push(new Paragraph({
      alignment: AlignmentType.CENTER, spacing: { before: 80, after: 40 }, keepNext: true,
      children: [new ImageRun({ type: 'png', data: fs.readFileSync(b.png),
        transformation: { width: px(wmm), height: px(hmm) },
        altText: { title: `Figure ${b.num}`, description: b.cap.map(r => r.t).join(''), name: `fig${b.num}` } })],
    }));
    children.push(para([new TextRun({ text: `Figure ${b.num}. `, font: FONT, bold: true, size: BODY - 2 }),
      ...runs(b.cap, { size: BODY - 2 })], { align: AlignmentType.LEFT, after: 100 }));
  } else if (b.type === 'table') {
    tableNo += 1;
    children.push(para([new TextRun({ text: `Table ${tableNo}. `, font: FONT, bold: true, size: BODY - 2 }),
      ...runs(b.cap, { size: BODY - 2 })], { align: AlignmentType.LEFT, keepNext: true, after: 40 }));
    const ncol = b.rows[0].length;
    const widths = (ncol === 3 ? [9, 31, COLW_MM - 40] : [12, 20, 15, 14, COLW_MM - 61]).map(w => Math.round(w * MM));
    const total = widths.reduce((a, c) => a + c, 0);
    const line = { style: BorderStyle.SINGLE, size: 6, color: '000000' };
    const none = { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' };
    const rows = b.rows.map((row, ri) => new TableRow({

      children: row.map((cell, ci) => new TableCell({
        width: { size: widths[ci], type: WidthType.DXA },
        margins: { top: 20, bottom: 20, left: 30, right: 30 },
        borders: { left: none, right: none,
          top: ri === 0 ? line : (ri === 1 ? { ...line, size: 4 } : none),
          bottom: ri === b.rows.length - 1 ? line : none },
        children: [new Paragraph({ spacing: { before: 0, after: 0 },
          children: runs(cell, { size: BODY - 2, bold: ri === 0 }) })],
      })),
    }));
    children.push(new Table({ width: { size: total, type: WidthType.DXA }, columnWidths: widths, rows,
      borders: { top: line, bottom: line, left: none, right: none, insideHorizontal: none, insideVertical: none } }));
    children.push(para([], { after: 60 }));
  }
}

const footer = new Footer({ children: [new Paragraph({
  tabStops: [{ type: TabStopType.RIGHT, position: Math.round((210 - 34) * MM) }],
  children: [
    new TextRun({ text: 'SEMTM0043/42  |  Assessment 2, Group Basis: Scientific Report', font: FONT, size: 15, color: '666666' }),
    new TextRun({ children: ['\t', PageNumber.CURRENT], font: FONT, size: 18 }),
  ] })] });

const page = {
  size: { width: Math.round(210 * MM), height: Math.round(297 * MM) },
  margin: { top: Math.round(17 * MM), bottom: Math.round(18 * MM), left: Math.round(17 * MM),
            right: Math.round(17 * MM), footer: Math.round(9 * MM) },
};

const ID = '[7-digit student ID]';
const doc = new Document({
  creator: '', title: data.title, description: 'Assessment 2, Group Basis: Scientific Report',
  styles: { default: { document: { run: { font: FONT, size: BODY } } } },
  sections: [
    { properties: { page: { ...page, margin: { ...page.margin, header: Math.round(17 * MM) } }, titlePage: true,
        column: { count: 2, space: Math.round(7 * MM), equalWidth: true } },
      headers: {
        first: new Header({ children: [
          new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 0, after: 80, line: 276 },
            children: [new TextRun({ text: data.title, font: FONT, bold: true, size: 34 })] }),
          new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 0, after: 240 },
            children: [new TextRun({ text: (process.env.IDS || [ID, ID, ID, ID].join(',')).split(',').join('     '), font: FONT, size: BODY })] }),
        ] }),
        default: new Header({ children: [new Paragraph({ children: [] })] }),
      },
      footers: { default: footer, first: footer }, children },
  ],
});

Packer.toBuffer(doc).then(buf => { fs.writeFileSync(outPath, buf); console.log('wrote', outPath); });
