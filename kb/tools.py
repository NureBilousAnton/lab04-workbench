from pathlib import Path

from .config import load_config
from .embedder import GeminiEmbedder
from .store import KnowledgeStore, open_store
from .vault import parse_note, resolve_note_path, strip_wikilinks

NOT_FOUND = "NOT_FOUND"
MAX_NOTE_CHARS = 4000


class KnowledgeTools:
    def __init__(self, store: KnowledgeStore, vault: Path, top_k: int, max_distance: float):
        self.store = store
        self.vault = vault
        self.top_k = top_k
        self.max_distance = max_distance

    def search_knowledge(self, query: str, tag: str | None = None) -> str:
        """Return note fragments closest in meaning to the query."""
        hits = self.store.search(query, self.top_k, tag)
        relevant = [hit for hit in hits if hit.distance <= self.max_distance]
        if not relevant:
            return f"{NOT_FOUND}: no notes about '{query}'."

        # The tags separate data of the notes from the agent's instructions.
        return "\n".join(
            f'<fragment source="[[{hit.title}#{hit.heading}]]" path="{hit.path}" '
            f'distance="{hit.distance:.3f}">\n{strip_wikilinks(hit.text)}\n</fragment>'
            for hit in relevant
        )

    def read_note(self, path: str) -> str:
        """Return the full text of one note by its path or title."""
        try:
            file = resolve_note_path(self.vault, path)
        except ValueError as error:
            return f"ERROR: {error}"
        except FileNotFoundError:
            return f"{NOT_FOUND}: note '{path}' does not exist."

        note = parse_note(self.vault, file)
        text = strip_wikilinks(note.body)[:MAX_NOTE_CHARS]

        return f'<note source="[[{note.title}]]" path="{note.path}">\n{text}\n</note>'


def build_tools() -> KnowledgeTools:
    config = load_config()
    store = open_store(config, GeminiEmbedder(config.embed_model, config.embed_dim))

    return KnowledgeTools(store, config.vault, config.top_k, config.max_distance)
