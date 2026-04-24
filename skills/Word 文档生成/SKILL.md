---
name: minimax-docx
description: >
  Professional DOCX document creation, editing, and formatting using OpenXML SDK (.NET).
  Three pipelines: (A) create new documents from scratch, (B) fill/edit content in existing
  documents, (C) apply template formatting with XSD validation gate-check.
triggers: ["docx", "Word", "word文档", "生成文档", "文档生成", "DOCX", "word document"]
---

# Word 文档生成 Skill

Create, edit, and format DOCX documents via CLI tools or direct C# scripts built on OpenXML SDK (.NET).

## Setup

**First time:** `bash scripts/setup.sh` (or `powershell scripts/setup.ps1` on Windows)

**First operation in session:** `scripts/env_check.sh` — do not proceed if `NOT READY`.

## Pipeline Routing

Route by checking: does the user have an input .docx file?

```
User task
├─ No input file → Pipeline A: CREATE
│   signals: "write", "create", "draft", "generate"
│
└─ Has input .docx
    ├─ Replace/fill/modify content → Pipeline B: FILL-EDIT
    │   signals: "fill in", "replace", "update"
    │
    └─ Reformat/apply style/template → Pipeline C: FORMAT-APPLY
        signals: "reformat", "apply template", "套模板"
```

## Pipeline A: Create

Read `references/scenario_a_create.md` first.

**Choose your path:**
- **Simple** (plain text, minimal formatting): use CLI
- **Structural** (custom styles, TOC, images, complex tables): write C# directly

## Pipeline B: Edit / Fill

Preview before editing: `scripts/docx_preview.sh document.docx`

```bash
$CLI edit replace-text --input in.docx --output out.docx --find "OLD" --replace "NEW"
$CLI edit fill-placeholders --input in.docx --output out.docx --data '{"name":"John"}'
```

## Pipeline C: Apply Template

```bash
$CLI apply-template --input source.docx --template template.docx --output out.docx
```

Run the **validation pipeline**, then the **hard gate-check**:
```bash
$CLI validate --input out.docx --gate-check assets/xsd/business-rules.xsd
```

## Critical rules (Element order)

| Parent | Order |
|--------|-------|
| `w:p`  | `pPr` → runs |
| `w:r`  | `rPr` → `t`/`br`/`tab` |
| `w:tbl`| `tblPr` → `tblGrid` → `tr` |
| `w:tr` | `trPr` → `tc` |
| `w:tc` | `tcPr` → `p` (min 1 `<w:p/>`) |
| `w:body` | block content → `sectPr` (LAST child) |

**Font size:** `w:sz` = points × 2 (12pt → `sz="24"`)

**Heading styles MUST have OutlineLevel:**
When defining heading styles, always include `new OutlineLevel { Val = N }` (H1→0, H2→1, H3→2)

## Validation Pipeline

Run after every write operation:

```bash
$CLI merge-runs --input doc.docx
$CLI validate --input doc.docx --xsd assets/xsd/wml-subset.xsd
$CLI validate --input doc.docx --business
```

## References

### C# code samples (read when writing code)

| File | Topic |
|------|-------|
| `DocumentCreationSamples.cs` | Document lifecycle: create, open, save |
| `StyleSystemSamples.cs` | Styles: Normal/Heading chain |
| `CharacterFormattingSamples.cs` | Fonts, size, bold/italic, color |
| `ParagraphFormattingSamples.cs` | Justification, spacing, borders |
| `TableSamples.cs` | Borders, cell props, merge |
| `HeaderFooterSamples.cs` | Page numbers, headers, footers |
| `ImageSamples.cs` | Images: inline, floating |
| `FieldAndTocSamples.cs` | TOC, DATE/PAGE/REF fields |

### Markdown references

| File | When |
|------|------|
| `references/openxml_element_order.md` | XML element ordering rules |
| `references/typography_guide.md` | Font pairing, sizes, spacing |
| `references/cjk_typography.md` | CJK fonts, GB/T 9704 公文 |
| `references/troubleshooting.md` | 13 common problems indexed by symptom |
