from __future__ import annotations

import json
from pathlib import Path

from docx import Document as DocxDocument
from reportlab.pdfgen.canvas import Canvas


ROOT = Path(__file__).parent
SENTENCE = "Cyber Xianren knowledge fixture."


def main() -> None:
    (ROOT / "sample.json").write_text(
        json.dumps(
            {
                "title": "fixture",
                "nested": {"enabled": True},
                "items": [{"name": SENTENCE}],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    (ROOT / "sample.txt").write_text(f"{SENTENCE}\n", encoding="utf-8")
    (ROOT / "sample.md").write_text(
        f"# Fixture\n\n{SENTENCE}\n", encoding="utf-8"
    )
    canvas = Canvas(str(ROOT / "sample.pdf"), invariant=1)
    canvas.drawString(72, 720, SENTENCE)
    canvas.save()
    docx = DocxDocument()
    docx.add_paragraph(SENTENCE)
    docx.add_table(rows=1, cols=1).cell(0, 0).text = SENTENCE
    docx.save(ROOT / "sample.docx")


if __name__ == "__main__":
    main()
