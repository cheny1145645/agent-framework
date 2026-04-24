---
name: "markitdown"
description: "微软开源文档转Markdown工具。当用户需要将PDF/Word/PPT/Excel/HTML等格式转换为Markdown，或者需要读取/解析各类文档内容时使用。支持格式：PDF、Word、PowerPoint、Excel、图片（OCR）、音频（语音转录）、HTML、CSV、JSON、XML、ZIP、YouTube字幕、EPub。"
triggers: ["文档转换", "markdown", "PDF转md", "word转md", "格式转换", "markitdown", "文档解析"]
---

# MarkItDown 文档转换技能

## 核心用法

### Python API
```python
from markitdown import MarkItDown

md = MarkItDown()
result = md.convert("file.docx")
print(result.text_content)
```

### 命令行
```bash
markitdown 文件.docx -o 输出.md
```

## 常用场景

### 1. 转换单个文件
```python
from markitdown import MarkItDown

md = MarkItDown()
result = md.convert("document.pdf")
# result.text_content 包含转换后的markdown文本
```

### 2. 批量转换（结合glob）
```python
from markitdown import MarkItDown
from pathlib import Path

md = MarkItDown()
for f in Path("docs/").glob("*.docx"):
    result = md.convert(str(f))
    output = Path("output") / f.with_suffix(".md").name
    output.write_text(result.text_content, encoding="utf-8")
```

### 3. 保留结构信息
MarkItDown 会保留：
- 标题层级（# ## ###）
- 表格结构
- 列表和链接
- 代码块
- 图片引用

## Python路径
`C:\Users\27567\.workbuddy\binaries\python\versions\3.14.3\python.exe`

## 依赖格式
| 格式 | 所需依赖 |
|------|----------|
| PDF | pdfminer.six, pdfplumber |
| Word | mammoth |
| Excel | pandas, openpyxl |
| PowerPoint | python-pptx |
| 图片OCR | azure-ai-documentintelligence |
| 音频转录 | SpeechRecognition, pydub |
