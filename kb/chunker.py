import re
from dataclasses import dataclass

from .vault import Note, strip_wikilinks

HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


@dataclass(frozen=True)
class Chunk:
    id: str
    path: str
    title: str
    heading: str
    text: str
    embed_text: str


def split_sections(body: str) -> list[tuple[str, str]]:
    """Returns (heading, text) pairs. Headings inside code fences are plain text."""
    sections: list[tuple[str, list[str]]] = [("", [])]
    in_code = False

    for line in body.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code

        match = None if in_code else HEADING.match(line)
        if match:
            sections.append((match.group(2), []))
        else:
            sections[-1][1].append(line)

    texts = [(heading, "\n".join(lines).strip()) for heading, lines in sections]

    return [(heading, text) for heading, text in texts if text]


def pack(text: str, max_chars: int) -> list[str]:
    """Joins paragraphs greedily into parts of up to max_chars, a longer paragraph stays whole."""
    parts: list[str] = []

    for paragraph in re.split(r"\n\s*\n", text):
        if parts and len(parts[-1]) + len(paragraph) + 2 <= max_chars:
            parts[-1] += f"\n\n{paragraph}"
        else:
            parts.append(paragraph)

    return parts


def chunk_note(note: Note, max_chars: int) -> list[Chunk]:
    chunks: list[Chunk] = []

    for heading, text in split_sections(note.body):
        heading = heading or note.title

        for part in pack(text, max_chars):
            context = f"Нотатка: {note.title}\nРозділ: {heading}\nТеги: {', '.join(note.tags)}\n\n"
            chunks.append(
                Chunk(
                    id=f"{note.path}::{len(chunks)}",
                    path=note.path,
                    title=note.title,
                    heading=heading,
                    text=part,
                    embed_text=context + strip_wikilinks(part),
                )
            )

    return chunks
