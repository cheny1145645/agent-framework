---
name: pptx
description: >
  Use this skill any time a .pptx file is involved in any way — as input, output, or both.
  This includes: creating slide decks, pitch decks, or presentations from any source;
  reading, parsing, or extracting text from any .pptx file; editing, modifying, or
  updating existing presentations; combining or splitting slide files; working with
  templates, layouts, speaker notes, or comments.
triggers: ["pptx", "PPT", "演示文稿", "幻灯片", "做PPT", "生成PPT", "presentation", "slide", "deck"]
---

# PPTX Skill — Unified PPT Creation & Editing

Two paths depending on task complexity:

| Path | When to use | Output quality |
|------|------------|----------------|
| **A · Quick** (pptxgenjs) | ≤10 slides, no source doc, fast turnaround | Good |
| **B · Full Pipeline** (ppt-master SVG→PPTX) | From PDF/DOCX/URL/MD, 10+ slides, high visual quality | Excellent |
| **C · Edit** (unpack/pack XML) | Modifying an existing .pptx template | Preserves original |

## PATH A — Quick Creation (pptxgenjs)

### Setup
```bash
npm install -g pptxgenjs react react-icons react-dom sharp
```

### Core API
```javascript
const pptxgen = require("pptxgenjs");
let pres = new pptxgen();
pres.layout = 'LAYOUT_16x9';

let slide = pres.addSlide();
slide.addText("Title", { x: 0.5, y: 0.3, w: 9, h: 0.9, fontSize: 40, bold: true, color: "1E2761" });
pres.writeFile({ fileName: "output.pptx" });
```

### Key Rules

- **NEVER use `#` prefix on hex colors** — corrupts file. Use `"FF0000"` not `"#FF0000"`
- **NEVER encode opacity in hex** — `"00000020"` corrupts file. Use `opacity: 0.12` property
- **NEVER reuse option objects** — pptxgenjs mutates them. Use factory function `() => ({...})` each time
- **NEVER use unicode bullets `•`** — use `bullet: true` property

### Text

```javascript
// Multi-line
slide.addText([
  { text: "Line 1", options: { breakLine: true } },
  { text: "Line 2" }
], { x: 0.5, y: 0.5, w: 8, h: 2 });

// Bullets
slide.addText([
  { text: "Item 1", options: { bullet: true, breakLine: true } },
  { text: "Item 2", options: { bullet: true } }
], { x: 0.5, y: 1, w: 8, h: 2 });
```

### Charts

```javascript
slide.addChart(pres.charts.BAR, [{ name: "Data", labels: ["Q1","Q2","Q3"], values: [42,58,71] }], {
  x: 0.5, y: 1, w: 9, h: 4, barDir: "col",
  chartColors: ["0D9488"],
  showValue: true, showLegend: false,
});
```

## PATH B — Full Pipeline (ppt-master)

Use for high-quality presentations from source documents.

### Steps

1. **Source Processing** - Convert PDF/DOCX/URL to Markdown
2. **Project Init** - Create project structure
3. **Template Selection** - Choose and apply template
4. **Strategist Phase** - Define design spec
5. **SVG Generation** - Generate page SVGs
6. **Export PPTX** - Convert SVGs to PPTX

## PATH C — Edit Existing PPTX

```bash
# Unpack
python scripts/office/unpack.py template.pptx unpacked/

# Edit slide XML files

# Clean & repack
python scripts/clean.py unpacked/
python scripts/office/pack.py unpacked/ output.pptx --original template.pptx
```

### XML Editing Rules

- Bold headers: `b="1"` on `<a:rPr>`
- Never use unicode bullets `•` — use `<a:buChar>` or `<a:buAutoNum>`
- Smart quotes: use `&#x201C;` / `&#x201D;`
- Multi-item content: separate `<a:p>` per item
- Use `defusedxml.minidom`, NOT `xml.etree.ElementTree`

## Color Palettes

| Theme | Primary | Secondary | Accent |
|-------|---------|-----------|--------|
| Midnight Executive | `1E2761` navy | `CADCFC` ice blue | `FFFFFF` |
| Forest & Moss | `2C5F2D` forest | `97BC62` moss | `F5F5F5` |
| Coral Energy | `F96167` coral | `F9E795` gold | `2F3C7E` |
| Charcoal Minimal | `36454F` charcoal | `F2F2F2` off-white | `212121` |
| Teal Trust | `028090` teal | `00A896` seafoam | `02C39A` |
