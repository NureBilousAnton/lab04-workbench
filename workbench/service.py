import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from app.agent import build_model, build_workflow
from app.kb_assistant import build_kb_assistant
from kb.tools import KnowledgeTools, build_tools

from .exporters import save_to_inbox, to_note, to_sarif
from .runner import OnEvent, RunResult, run_agent
from .storage import HistoryStore

SOURCE = re.compile(r'source="\[\[([^\]]+)\]\]" path="([^"]+)"')
CITATION = re.compile(r"\[\[([^\]]+)\]\]")


@dataclass(frozen=True)
class Answer:
    run_id: int
    text: str
    sources: dict[str, str]
    invalid: list[str]


@dataclass(frozen=True)
class Review:
    run_id: int
    file_name: str
    findings: list[dict]
    report: str
    sarif: str
    accepted: bool
    result: RunResult


class WorkbenchService:
    def __init__(self, team, assistant, tools: KnowledgeTools, history: HistoryStore):
        self.team = team
        self.assistant = assistant
        self.vault = tools.vault
        self.history = history

    def obsidian_url(self, note: str) -> str:
        return f"obsidian://open?vault={quote(self.vault.name)}&file={quote(note, safe='')}"

    def link_citations(self, text: str) -> str:
        """Turns [[Note#Heading]] into links that open the note in Obsidian."""
        return CITATION.sub(lambda m: f"[{m.group(1)}]({self.obsidian_url(m.group(1))})", text)

    def ask(self, question: str, on_event: OnEvent = lambda record: None) -> Answer:
        result = run_agent(self.assistant, question, on_event)

        # Sources come from the tool results: the model may cite a note it has never received.
        sources = {
            label: path for output in result.tool_outputs for label, path in SOURCE.findall(output)
        }
        titles = {label.split("#")[0] for label in sources}
        cited = set(CITATION.findall(result.text))
        invalid = sorted(cited - sources.keys() - titles)

        run_id = self.history.add(
            kind="ask",
            input=question,
            output=result.text,
            llm_calls=result.llm_calls,
            tokens=result.tokens,
            seconds=result.seconds,
        )

        return Answer(run_id, result.text, sources, invalid)

    def review(self, code: str, file_name: str, on_event: OnEvent = lambda record: None) -> Review:
        result = run_agent(self.team, code, on_event)
        report = result.state.get("report")
        findings = result.state.get("findings", [])

        run_id = self.history.add(
            kind="review",
            input=file_name,
            output=report or result.text,
            findings=len(findings),
            llm_calls=result.llm_calls,
            tokens=result.tokens,
            seconds=result.seconds,
            stop_reason=result.state.get("stop_reason", "rejected"),
        )

        return Review(
            run_id=run_id,
            file_name=file_name,
            findings=findings,
            report=report or result.text,
            sarif=to_sarif(findings, file_name),
            accepted=report is not None,
            result=result,
        )

    def save_review(self, review: Review, reviewer: str) -> Path:
        """Saves a review a person has checked as a note of the knowledge base."""
        reviewer = reviewer.strip()
        if not reviewer:
            raise ValueError("reviewer name is required")
        if not review.accepted:
            raise ValueError("a rejected request has no report to save")

        note = to_note(review.report, review.run_id, reviewer)
        path = save_to_inbox(self.vault, note, f"Рев'ю {review.file_name}")
        self.history.mark_saved(review.run_id, path.relative_to(self.vault).as_posix())

        return path


def build_service() -> WorkbenchService:
    tools = build_tools()
    if tools.store.count() == 0:
        raise RuntimeError("індекс порожній")

    return WorkbenchService(
        team=build_workflow(build_model(), tools.search_knowledge),
        assistant=build_kb_assistant(build_model(), tools),
        tools=tools,
        history=HistoryStore(os.getenv("WORKBENCH_DB", "workbench.db")),
    )
