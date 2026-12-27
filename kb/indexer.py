import argparse
import time
from dataclasses import dataclass
from pathlib import Path

import chromadb

from .chunker import chunk_note
from .config import load_config
from .embedder import GeminiEmbedder
from .store import KnowledgeStore, open_store
from .vault import iter_notes


@dataclass
class IndexReport:
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    deleted: int = 0
    chunks: int = 0


def index_vault(vault: Path, store: KnowledgeStore, chunk_chars: int) -> IndexReport:
    report = IndexReport()
    indexed = store.indexed_hashes()
    seen = set()

    for note in iter_notes(vault):
        seen.add(note.path)
        if indexed.get(note.path) == note.content_hash:
            report.unchanged += 1
            continue

        chunks = chunk_note(note, chunk_chars)
        store.replace_note(chunks, note.content_hash, note.tags)
        report.chunks += len(chunks)

        if note.path in indexed:
            report.updated += 1
        else:
            report.added += 1

    for path in indexed.keys() - seen:
        store.delete_note(path)
        report.deleted += 1

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Індексація сховища Obsidian у Chroma")
    parser.add_argument("--rebuild", action="store_true", help="побудувати колекцію заново")
    args = parser.parse_args()

    config = load_config()
    if args.rebuild:
        client = chromadb.PersistentClient(path=str(config.chroma))
        if config.collection in [c.name for c in client.list_collections()]:
            client.delete_collection(config.collection)

    embedder = GeminiEmbedder(config.embed_model, config.embed_dim)
    store = open_store(config, embedder)

    started = time.perf_counter()
    report = index_vault(config.vault, store, config.chunk_chars)

    print(
        f"added {report.added}, updated {report.updated}, unchanged {report.unchanged}, "
        f"deleted {report.deleted}, chunks written {report.chunks}"
    )
    print(
        f"collection: {store.count()} chunks, embedding calls: {embedder.calls}, "
        f"time: {time.perf_counter() - started:.1f} s"
    )


if __name__ == "__main__":
    main()
