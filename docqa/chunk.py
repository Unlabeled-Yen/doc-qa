"""步驟二：把文字切成小段（chunk），每段帶標題、條號和頁碼。

為什麼：檢索的單位是段落。太長會混進不相干內容、也讓小模型漏看；
太短會失去上下文。所以優先照文件自己的「章、條」切，過長才再依句子切。
"""

import re
from dataclasses import dataclass

from . import config
from .parse import HEADING, Line
from .textnorm import chinese_to_int


@dataclass
class Chunk:
    text: str
    heading: str
    clause: int | None  # 第幾條；不是條文就是 None
    page: int | None
    page_end: int | None


CLAUSE = re.compile(r"^[#\s]*第\s*([一二三四五六七八九十百零〇\d]+)\s*條")


def clause_of(line: str) -> int | None:
    match = CLAUSE.match(line)
    return chinese_to_int(match.group(1)) if match else None


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？!?；;])|\n", text)
    return [p.strip() for p in parts if p.strip()]


def chunk(lines: list[Line], limit: int = 0) -> list[Chunk]:
    limit = limit or config.CHUNK_CHARS
    sections: list[tuple[str, list[Line]]] = [("", [])]
    for page, text in lines:
        if HEADING.match(text):
            heading = text.lstrip("# ").strip()
            # 「第四條 住宿費上限為…」整行很長時，只拿前段當標題，內文保留
            short = re.split(r"[\s：:。]", heading, maxsplit=1)[0] if len(heading) > 24 else heading
            previous_heading, previous_body = sections[-1]
            if previous_heading and not previous_body:  # 章標題下直接接條標題
                sections[-1] = (f"{previous_heading} {short}", [])
            else:
                sections.append((short, []))
            if short != heading:
                sections[-1][1].append((page, text))
        else:
            sections[-1][1].append((page, text))

    chunks: list[Chunk] = []
    for heading, body in sections:
        if not body:
            if heading:
                chunks.append(Chunk(heading, heading, None, None, None))
            continue
        clause = None
        for part in heading.split():
            clause = clause_of(part) if clause_of(part) is not None else clause
        pieces: list[Line] = []
        for page, text in body:
            if len(text) > limit:
                pieces += [(page, s) for s in split_sentences(text)]
            else:
                pieces.append((page, text))
        buffer: list[Line] = []
        for piece in pieces:
            if buffer and sum(len(t) for _, t in buffer) + len(piece[1]) > limit:
                chunks.append(_make(heading, clause, buffer))
                buffer = buffer[-1:] if len(buffer[-1][1]) <= config.CHUNK_OVERLAP else []
            buffer.append(piece)
        if buffer:
            chunks.append(_make(heading, clause, buffer))
    return chunks


def _make(heading: str, clause: int | None, buffer: list[Line]) -> Chunk:
    pages = [p for p, _ in buffer if p is not None]
    text = "\n".join(t for _, t in buffer)
    return Chunk(text, heading, clause, min(pages) if pages else None, max(pages) if pages else None)
