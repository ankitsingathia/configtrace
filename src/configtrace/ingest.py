"""Turns a policy PDF into citeable pieces ("chunks").

Policy wordings are numbered legal documents: "3.35 Pre-Existing Disease",
"6.3 Specific Waiting Period". Splitting on those numbers keeps each rule in
one piece and lets a finding cite "clause 6.3, page 9". Fixed-size chunks
would cut a rule in half and lose its number.

Not every document is numbered, though. Some insurers put the terms in tables,
and a Customer Information Sheet is a table end to end. For those, the PDF's
own text blocks (paragraphs, table cells) are used instead. Either way every
chunk keeps the pages it came from.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import pymupdf

# A clause number at the start of a line: "6", "6.1", "3.35", "10.2.1", with or
# without a trailing dot, followed by text. Captures the number and the rest.
CLAUSE_LINE = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,2}){0,3})\.?\s+(\S.*)$")

# Below this many numbered lines a document is treated as unnumbered.
MIN_NUMBERED_LINES = 25
# Pieces shorter than this are merged into the previous one (stray list items,
# page furniture); pieces longer than this are split at paragraph breaks.
MIN_CHARS = 120
MAX_CHARS = 2500


@dataclass
class Chunk:
    id: str
    doc: str
    label: str  # clause number, or "p{page}-b{n}" for block chunks
    page_start: int
    page_end: int
    text: str
    method: str  # "clause" or "block"


def read_pages(path: str | Path) -> list[str]:
    """Plain text of each page (page 1 is index 0), in the better of two reading orders.

    Some PDFs store text blocks out of order (Liberty's wording), which sorting
    by position fixes; sorting scrambles documents with real columns (SBI's).
    So both are read, and the one whose clause numbers run in order wins.
    """
    with pymupdf.open(path) as doc:
        stored = [page.get_text() for page in doc]
        by_position = [page.get_text(sort=True) for page in doc]
    return max(stored, by_position, key=clauses_in_order)  # a tie keeps the stored order


def clauses_in_order(pages: list[str]) -> int:
    """How many times a numbered clause (6.1, 6.3 ...) is followed by a higher one."""
    numbers = [tuple(map(int, m.group(1).split("."))) for page in pages for line in page.splitlines()
               if (m := CLAUSE_LINE.match(line)) and "." in m.group(1)]
    return sum(b > a for a, b in zip(numbers, numbers[1:]))


def read_blocks(path: str | Path) -> list[tuple[int, str]]:
    """(page number, text) for each text block, in reading order."""
    out = []
    with pymupdf.open(path) as doc:
        for number, page in enumerate(doc, start=1):
            for block in page.get_text("blocks", sort=True):
                text = block[4].strip()
                if text:
                    out.append((number, text))
    return out


def count_numbered_lines(pages: list[str]) -> int:
    return sum(1 for page in pages for line in page.splitlines() if CLAUSE_LINE.match(line))


def split_by_clause(doc: str, pages: list[str]) -> list[Chunk]:
    """One chunk per numbered clause, carrying its first and last page."""
    pieces: list[dict] = []
    current = {"label": "front", "page_start": 1, "page_end": 1, "lines": []}
    for number, page in enumerate(pages, start=1):
        for line in page.splitlines():
            match = CLAUSE_LINE.match(line)
            if match:
                pieces.append(current)
                current = {"label": match.group(1), "page_start": number, "page_end": number, "lines": [line.strip()]}
            elif line.strip():
                current["lines"].append(line.strip())
                current["page_end"] = number
    pieces.append(current)

    merged: list[dict] = []
    for piece in pieces:
        # PDFs often carry doubled spaces ("48  Months"); one space everywhere
        # keeps text search and quote checks honest.
        text = re.sub(r"\s+", " ", " ".join(piece["lines"])).strip()
        if not text:
            continue
        if merged and len(text) < MIN_CHARS:
            merged[-1]["text"] += " " + text
            merged[-1]["page_end"] = piece["page_end"]
        else:
            merged.append({**piece, "text": text})

    chunks = []
    for piece in merged:
        for part_no, part in enumerate(_split_long(piece["text"])):
            label = piece["label"] if part_no == 0 else f"{piece['label']}~{part_no + 1}"
            chunks.append(Chunk(
                id=f"{doc}#{label}", doc=doc, label=label,
                page_start=piece["page_start"], page_end=piece["page_end"],
                text=part, method="clause",
            ))
    return _dedupe_ids(chunks)


def split_by_block(doc: str, blocks: list[tuple[int, str]]) -> list[Chunk]:
    """Groups consecutive text blocks on the same page into chunks of a few hundred characters."""
    chunks, buffer, buffer_page, block_no = [], [], None, 0
    for page, text in blocks:
        text = re.sub(r"\s+", " ", text)
        if buffer and (page != buffer_page or sum(map(len, buffer)) + len(text) > MAX_CHARS // 2):
            chunks.append(Chunk(f"{doc}#p{buffer_page}-b{block_no}", doc, f"p{buffer_page}-b{block_no}",
                                buffer_page, buffer_page, " ".join(buffer), "block"))
            buffer, block_no = [], block_no + 1
        if page != buffer_page:
            block_no = 0 if not buffer else block_no
        buffer_page = page
        buffer.append(text)
    if buffer:
        chunks.append(Chunk(f"{doc}#p{buffer_page}-b{block_no}", doc, f"p{buffer_page}-b{block_no}",
                            buffer_page, buffer_page, " ".join(buffer), "block"))
    return _dedupe_ids(chunks)


def chunk_document(path: str | Path, doc: str | None = None) -> list[Chunk]:
    """Splits by clause number if the document is numbered, otherwise by text block."""
    path = Path(path)
    doc = doc or path.stem
    pages = read_pages(path)
    if count_numbered_lines(pages) >= MIN_NUMBERED_LINES:
        return split_by_clause(doc, pages)
    return split_by_block(doc, read_blocks(path))


def write_jsonl(chunks: list[Chunk], out: str | Path) -> None:
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")


def read_jsonl(path: str | Path) -> list[Chunk]:
    with open(path, encoding="utf-8") as f:
        return [Chunk(**json.loads(line)) for line in f if line.strip()]


def _split_long(text: str) -> list[str]:
    """Splits text longer than MAX_CHARS at sentence ends, keeping order."""
    if len(text) <= MAX_CHARS:
        return [text]
    parts, current = [], ""
    for sentence in re.split(r"(?<=[.;:])\s+", text):
        if current and len(current) + len(sentence) + 1 > MAX_CHARS:
            parts.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        parts.append(current)
    return parts


def _dedupe_ids(chunks: list[Chunk]) -> list[Chunk]:
    """Documents reuse numbers ("1." in several lists); keeps every id unique."""
    seen: dict[str, int] = {}
    for chunk in chunks:
        if chunk.id in seen:
            seen[chunk.id] += 1
            chunk.id = f"{chunk.id}@{seen[chunk.id]}"
        else:
            seen[chunk.id] = 1
    return chunks
