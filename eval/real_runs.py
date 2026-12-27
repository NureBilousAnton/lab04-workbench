"""Reviews every sample twice and asks five questions with the real model and knowledge base.

Fills the history of the workbench and writes runs.csv and defects_found.json.
"""

import json
import time
from pathlib import Path

import pandas as pd

from workbench.service import build_service

HERE = Path(__file__).parent
REPEATS = 2
QUESTIONS = [
    "Яка найбільша довжина рядка коду?",
    "Чому в хендлерах не використовують unwrap?",
    "Де зберігається секрет JWT і як його оновити?",
    "Порівняй Rename та Extract Method",
    "Як у LumiRum налаштовано Kubernetes?",
]


def main() -> None:
    service = build_service()
    samples = json.loads((HERE / "defects.json").read_text(encoding="utf-8"))
    rows = []

    for attempt in range(1, REPEATS + 1):
        for sample, defects in samples.items():
            code = (HERE / "samples" / f"{sample}.rs").read_text(encoding="utf-8")
            review = service.review(code, f"{sample}.rs")

            lines = {finding["line"] for finding in review.findings}
            row = {
                "sample": sample,
                "attempt": attempt,
                "defects": len(defects),
                "found": [d["id"] for d in defects if lines & set(d["lines"])],
                "rules_given": len(review.result.state.get("rules", [])),
                "rules_cited": sorted({f["rule"] for f in review.findings if f["rule"]}),
                "findings": review.findings,
                "tokens": review.result.tokens,
                "seconds": review.result.seconds,
            }
            rows.append(row)
            print({key: value for key, value in row.items() if key != "findings"})
            time.sleep(5)

    for question in QUESTIONS:
        answer = service.ask(question)
        print(question, len(answer.sources), answer.invalid, answer.text[:200])
        time.sleep(3)

    path = HERE / "defects_found.json"
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    pd.DataFrame(service.history.list()).to_csv(HERE / "runs.csv", index=False)


if __name__ == "__main__":
    main()
