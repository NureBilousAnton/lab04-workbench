import json
import re
from datetime import date
from pathlib import Path

LEVELS = {"critical": "error", "major": "warning", "minor": "note"}
AREAS = {
    "style_reviewer": ("style", "Стиль та ідіоми Rust"),
    "bug_hunter": ("bug", "Логічні помилки та паніки"),
    "security_reviewer": ("security", "Безпека"),
}


def to_sarif(findings: list[dict], file_name: str) -> str:
    """SARIF 2.1.0: GitHub code scanning and editors show it next to the lines."""
    results = []
    for finding in findings:
        text = f"{finding['problem']} Як виправити: {finding['suggestion']}"
        if finding["rule"]:
            text += f" Правило проєкту: {finding['rule']}"

        results.append(
            {
                "ruleId": AREAS[finding["source"]][0],
                "level": LEVELS[finding["severity"]],
                "message": {"text": text},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": file_name},
                            "region": {
                                "startLine": finding["line"],
                                "snippet": {"text": finding["code"]},
                            },
                        }
                    }
                ],
            }
        )

    driver = {
        "name": "rust-review-workbench",
        "version": "1.0.0",
        "rules": [
            {"id": rule_id, "shortDescription": {"text": text}} for rule_id, text in AREAS.values()
        ],
    }
    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{"tool": {"driver": driver}, "results": results}],
    }

    return json.dumps(sarif, ensure_ascii=False, indent=2)


def to_note(report: str, run_id: int, reviewer: str) -> str:
    # json.dumps also escapes quotes for YAML.
    return (
        f"---\ntags: [рев'ю, inbox]\nsource: \"Робоче місце рев'ю, запуск {run_id}\"\n"
        f"approved_by: {json.dumps(reviewer, ensure_ascii=False)}\n"
        f"updated: {date.today().isoformat()}\n---\n{report}"
    )


def save_to_inbox(vault: Path, note: str, title: str) -> Path:
    """Writes a new note to Inbox/, an existing file is never overwritten."""
    inbox = vault / "Inbox"
    inbox.mkdir(exist_ok=True)

    name = re.sub(r"[^\w '.-]", " ", title).strip()
    path = inbox / f"{name}.md"
    n = 2
    while path.exists():
        path = inbox / f"{name} {n}.md"
        n += 1

    path.write_text(note, encoding="utf-8")

    return path
