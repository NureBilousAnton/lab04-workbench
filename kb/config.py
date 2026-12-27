import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT = Path(__file__).parent.parent


@dataclass(frozen=True)
class KBConfig:
    vault: Path
    chroma: Path
    collection: str
    embed_model: str
    embed_dim: int
    chunk_chars: int
    top_k: int
    max_distance: float


def load_config() -> KBConfig:
    vault = (PROJECT / os.getenv("OBSIDIAN_VAULT", "kb-vault")).resolve()
    if not vault.is_dir():
        raise RuntimeError(f"vault not found: {vault}")

    return KBConfig(
        vault=vault,
        chroma=(PROJECT / os.getenv("CHROMA_PATH", "chroma_data")).resolve(),
        collection=os.getenv("KB_COLLECTION", "obsidian_kb"),
        embed_model=os.getenv("EMBED_MODEL", "gemini-embedding-001"),
        embed_dim=int(os.getenv("EMBED_DIM", "768")),
        chunk_chars=int(os.getenv("KB_CHUNK_CHARS", "800")),
        top_k=int(os.getenv("KB_TOP_K", "4")),
        max_distance=float(os.getenv("KB_MAX_DISTANCE", "0.38")),
    )
