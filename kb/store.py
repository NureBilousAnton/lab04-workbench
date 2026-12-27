from dataclasses import dataclass

import chromadb

from .chunker import Chunk
from .embedder import Embedder


class EmbedderMismatch(RuntimeError):
    """The collection was built with another embedding model."""


@dataclass(frozen=True)
class Hit:
    path: str
    title: str
    heading: str
    text: str
    distance: float


class KnowledgeStore:
    def __init__(self, embedder: Embedder, collection: str, client):
        self.embedder = embedder
        # Vectors are passed explicitly: documents and queries use different task types.
        self.collection = client.get_or_create_collection(
            name=collection,
            embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}},
            metadata={"embedder": embedder.name},
        )

        built_with = self.collection.metadata["embedder"]
        if built_with != embedder.name:
            raise EmbedderMismatch(
                f"collection was built with {built_with}, current embedder is {embedder.name}"
            )

    def count(self) -> int:
        return self.collection.count()

    def indexed_hashes(self) -> dict[str, str]:
        rows = self.collection.get(include=["metadatas"])["metadatas"]

        return {row["path"]: row["note_hash"] for row in rows}

    def replace_note(self, chunks: list[Chunk], note_hash: str, tags: list[str]) -> None:
        # A shorter version of the note must not leave its old tail in the index.
        self.delete_note(chunks[0].path)

        metadatas = []
        for chunk in chunks:
            metadata = {
                "path": chunk.path,
                "title": chunk.title,
                "heading": chunk.heading,
                "note_hash": note_hash,
            }
            # Chroma rejects empty lists.
            if tags:
                metadata["tags"] = tags
            metadatas.append(metadata)

        self.collection.upsert(
            ids=[chunk.id for chunk in chunks],
            embeddings=self.embedder.embed_documents([chunk.embed_text for chunk in chunks]),
            documents=[chunk.text for chunk in chunks],
            metadatas=metadatas,
        )

    def delete_note(self, path: str) -> None:
        self.collection.delete(where={"path": path})

    def search(self, query: str, k: int, tag: str | None = None) -> list[Hit]:
        if self.count() == 0:
            return []

        result = self.collection.query(
            query_embeddings=[self.embedder.embed_query(query)],
            n_results=min(k, self.count()),
            where={"tags": {"$contains": tag.lower()}} if tag else None,
            include=["documents", "metadatas", "distances"],
        )
        rows = zip(result["documents"][0], result["metadatas"][0], result["distances"][0])

        return [
            Hit(meta["path"], meta["title"], meta["heading"], text, float(distance))
            for text, meta, distance in rows
        ]


def open_store(config, embedder: Embedder) -> KnowledgeStore:
    client = chromadb.PersistentClient(path=str(config.chroma))

    return KnowledgeStore(embedder, config.collection, client)
