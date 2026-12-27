"""The workbench without the API: scripted models and lexical embeddings."""

import shutil
from pathlib import Path

import chromadb

from app.agent import build_workflow
from app.kb_assistant import build_kb_assistant
from kb.config import PROJECT
from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.store import KnowledgeStore
from kb.tools import KnowledgeTools
from tests.scripted import ScriptedLlm, SearchingLlm
from workbench.service import WorkbenchService
from workbench.storage import HistoryStore

CODE = (PROJECT / "eval/samples/users.rs").read_text(encoding="utf-8")

INJECTION = {
    "line": 10,
    "code": "let query = format!(\"SELECT * FROM users WHERE username LIKE '%{name}%'\");",
    "severity": "critical",
    "problem": "Ім'я з адреси запиту потрапляє в текст SQL: можлива ін'єкція.",
    "suggestion": "Передайте ім'я параметром через bind.",
    "rule": "Доступ до бази даних#Чому sqlx, а не ORM?",
}
PANIC = {
    "line": 15,
    "code": ".unwrap();",
    "severity": "major",
    "problem": "Помилка бази даних завершує обробник панікою.",
    "suggestion": "Поверніть Result і використайте оператор ?.",
    "rule": "Вигадана нотатка#Розділ",
}
ANSWER = (
    "Рядок коду містить не більше 100 символів [[Форматування#Які відступи та довжина рядка?]]."
)


def build_offline_service(folder: Path) -> WorkbenchService:
    vault = Path(shutil.copytree(PROJECT / "kb-vault", folder / "kb-vault"))
    client = chromadb.PersistentClient(path=str(folder / "chroma"))
    store = KnowledgeStore(HashEmbedder(), "offline_kb", client)
    index_vault(vault, store, 800)
    tools = KnowledgeTools(store, vault, top_k=4, max_distance=0.95)

    team = ScriptedLlm(
        model="scripted",
        script={
            "style reviewer": [{"findings": []}],
            "bug hunter": [{"findings": [PANIC]}],
            "security reviewer": [{"findings": [INJECTION]}],
            "lead reviewer. Choose": [
                {
                    "kept": ["F1", "F2"],
                    "verdict": "REQUEST_CHANGES",
                    "summary": "Запит до бази потрібно переписати з параметром.",
                }
            ],
            "review critic": [{"decision": "ACCEPT", "comments": []}],
        },
    )

    return WorkbenchService(
        team=build_workflow(team, tools.search_knowledge),
        assistant=build_kb_assistant(SearchingLlm(model="scripted", answer=ANSWER), tools),
        tools=tools,
        history=HistoryStore(folder / "history.db"),
    )
