"""Assemble the Rev C A3 set without rescaling CAD drawings."""

from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
SHEETS = [
    ("S-02 · Kasa ve adaptör", "s02/SSDrive_S02.pdf", 3),
    ("M-09 · Şasi ve tahrik", "m09/SSDrive_M09.pdf", 3),
    ("M-09 · K01 kaldırma", "m09/lift/K01.pdf", 1),
    ("L-02 · Palet, şasi ve aktarım", "l02/L02.pdf", 4),
]


def combine():
    toc = []
    with pymupdf.open() as output:
        for name, file, expected in SHEETS:
            toc.append([1, name, len(output) + 1])
            with pymupdf.open(HERE / file) as source:
                if len(source) != expected:
                    raise ValueError(file)
                for page in source:
                    if (
                        max(abs(v * 25.4 / 72 - mm) for v, mm in zip(page.rect[2:], (420, 297)))
                        > 0.1
                    ):
                        raise ValueError((file, page.number, "A3 size mismatch"))
                output.insert_pdf(source)
        output.set_toc(toc)
        output.set_metadata({"title": "SSDrive S · M · L   /   Rev C   /   Mekanik ön tasarım"})
        output.save(HERE / "SSDrive_RevC.pdf", garbage=4, deflate=True)


if __name__ == "__main__":
    combine()
