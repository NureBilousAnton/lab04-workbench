import hashlib
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import frontmatter

# [[Note]], [[Note|label]], [[Note#Section|label]]
WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:#([^\]|]*))?(?:\|([^\]]+))?\]\]")


@dataclass(frozen=True)
class Note:
    path: str
    title: str
    body: str
    tags: list[str]
    links: list[str]
    content_hash: str


def strip_wikilinks(text: str) -> str:
    return WIKILINK.sub(lambda m: (m.group(3) or m.group(1)).strip(), text)


def is_service(path: Path) -> bool:
    return any(part.startswith((".", "_")) for part in path.parts)


def parse_note(vault: Path, file: Path) -> Note:
    raw = file.read_text(encoding="utf-8")
    post = frontmatter.loads(raw)

    return Note(
        path=file.relative_to(vault).as_posix(),
        title=file.stem,
        body=post.content,
        tags=[str(tag).lower() for tag in post.get("tags") or []],
        links=sorted({m.group(1).strip() for m in WIKILINK.finditer(post.content)}),
        content_hash=hashlib.sha256(raw.encode()).hexdigest(),
    )


def iter_notes(vault: Path) -> Iterator[Note]:
    for file in sorted(vault.rglob("*.md")):
        if not is_service(file.relative_to(vault)):
            yield parse_note(vault, file)


def resolve_note_path(vault: Path, name: str) -> Path:
    """Finds a note by its path or title.

    Raises ValueError for a path outside the vault and FileNotFoundError for a missing note.
    """
    vault = vault.resolve()
    name = name.strip().strip("[]").split("#")[0].split("|")[0].removesuffix(".md")

    target = (vault / f"{name}.md").resolve()
    if not target.is_relative_to(vault):
        raise ValueError(f"path outside the vault: {name!r}")

    if target.is_file() and not is_service(target.relative_to(vault)):
        return target

    for file in vault.rglob("*.md"):
        if file.stem.lower() == name.lower() and not is_service(file.relative_to(vault)):
            return file

    raise FileNotFoundError(name)
