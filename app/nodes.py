import re

from google.adk import Context, Event

MAX_DRAFTS = 3
MAX_LINES = 400
SEVERITIES = ("critical", "major", "minor")
RUST_ITEM = re.compile(
    r"^\s*(pub(\(.+?\))?\s+)?(async\s+|unsafe\s+)?(fn|struct|enum|impl|trait|mod|use|const)\b",
    re.MULTILINE,
)


def as_text(node_input) -> str:
    """The first message of a graph comes as types.Content, later inputs are plain values."""
    if hasattr(node_input, "parts"):
        return "".join(part.text or "" for part in node_input.parts or [])

    return str(node_input or "")


def strip_fence(text: str) -> str:
    match = re.fullmatch(r"\s*```(?:rust|rs)?\n(.*?)\n?```\s*", text, re.DOTALL)

    return match.group(1) if match else text.strip("\n")


def intake(ctx: Context, node_input) -> Event:
    code = strip_fence(as_text(node_input))
    lines = code.splitlines()

    if not RUST_ITEM.search(code):
        return Event(
            route="reject",
            output="Надішліть код Rust: не знайдено жодного елемента мови.",
        )
    if len(lines) > MAX_LINES:
        return Event(route="reject", output=f"Код довший за {MAX_LINES} рядків, розділіть його.")

    ctx.state["lines"] = lines
    ctx.state["listing"] = "\n".join(f"{n:>3} | {line}" for n, line in enumerate(lines, 1))
    ctx.state["drafts"] = 0
    ctx.state["feedback"] = ""

    return Event(route="ok", output=code)


def squeeze(text: str) -> str:
    return re.sub(r"\s+", "", text)


def locate(finding: dict, lines: list[str]) -> int | None:
    """Returns the line the finding is really about, or None when its code is not in the file."""
    code = squeeze(finding["code"])
    if not code:
        return None

    matches = [n for n, line in enumerate(lines, 1) if squeeze(line) and code in squeeze(line)]
    if finding["line"] in matches:
        return finding["line"]

    return matches[0] if len(matches) == 1 else None


def check_lines(findings: list[dict], lines: list[str]) -> tuple[list[dict], list[dict]]:
    """Splits findings into confirmed (with a corrected line) and rejected."""
    confirmed, rejected = [], []

    for finding in findings:
        line = locate(finding, lines)
        if line is None:
            rejected.append(finding)
        else:
            confirmed.append({**finding, "line": line})

    return confirmed, rejected


def check_rule(finding: dict, rules: list[str]) -> dict:
    """Clears a reference to a rule the reviewer was not given."""
    rule = finding["rule"].strip("[] ")

    return {**finding, "rule": rule if rule in rules else ""}


def collect(ctx: Context, node_input: dict) -> Event:
    findings = [
        {"source": source, **finding}
        for source, review in sorted(node_input.items())
        for finding in review["findings"]
    ]
    confirmed, rejected = check_lines(findings, ctx.state["lines"])
    confirmed = [check_rule(finding, ctx.state["rules"]) for finding in confirmed]
    confirmed.sort(key=lambda f: (SEVERITIES.index(f["severity"]), f["line"]))

    ctx.state["candidates"] = [{"id": f"F{n}", **f} for n, f in enumerate(confirmed, 1)]
    ctx.state["rejected"] = rejected

    if not confirmed:
        ctx.state["lead_report"] = {"kept": [], "verdict": "APPROVE", "summary": ""}
        ctx.state["stop_reason"] = "no_findings"
        return Event(route="clean", output=[])

    return Event(route="ok", output=ctx.state["candidates"])


def report_issues(report: dict, candidates: list[dict]) -> list[str]:
    known = {finding["id"]: finding for finding in candidates}
    kept = report["kept"]
    issues = []

    if unknown := [i for i in kept if i not in known]:
        issues.append(f"Немає зауважень з ідентифікаторами {', '.join(unknown)}.")
    if len(set(kept)) != len(kept):
        issues.append("Ідентифікатори повторюються.")

    serious = any(known[i]["severity"] != "minor" for i in kept if i in known)
    expected = "REQUEST_CHANGES" if serious else "APPROVE"
    if report["verdict"] != expected:
        issues.append(f"Для вибраних зауважень висновок має бути {expected}.")

    return issues


def report_check(ctx: Context, node_input: dict) -> Event:
    ctx.state["drafts"] += 1
    issues = report_issues(node_input, ctx.state["candidates"])

    if not issues:
        return Event(route="ok", output=node_input)

    if ctx.state["drafts"] < MAX_DRAFTS:
        ctx.state["feedback"] = " ".join(issues)
        return Event(route="fix", output=issues)

    # The last draft is repaired by code: unknown ids go away, the verdict follows severity.
    known = {finding["id"]: finding for finding in ctx.state["candidates"]}
    kept = [i for i in dict.fromkeys(node_input["kept"]) if i in known]
    serious = any(known[i]["severity"] != "minor" for i in kept)
    ctx.state["lead_report"] = {
        **node_input,
        "kept": kept,
        "verdict": "REQUEST_CHANGES" if serious else "APPROVE",
    }

    return Event(route="ok", output=ctx.state["lead_report"])


def gate(ctx: Context, node_input: dict) -> Event:
    if node_input["decision"] == "ACCEPT":
        ctx.state["stop_reason"] = "accepted"
        return Event(route="publish", output=node_input)

    if ctx.state["drafts"] >= MAX_DRAFTS:
        ctx.state["stop_reason"] = "max_drafts"
        return Event(route="publish", output=node_input)

    ctx.state["feedback"] = "; ".join(node_input["comments"])

    return Event(route="revise", output=node_input)


def published(state: dict) -> list[dict]:
    known = {finding["id"]: finding for finding in state["candidates"]}

    return [known[i] for i in state["lead_report"]["kept"]]


def render_report(findings: list[dict], verdict: str, summary: str) -> str:
    titles = {
        "APPROVE": "зміни можна прийняти",
        "REQUEST_CHANGES": "потрібні виправлення",
    }
    lines = ["# Звіт рев'ю", "", f"Висновок: {titles[verdict]}.", ""]

    if summary:
        lines += [summary, ""]
    if not findings:
        lines += ["Зауважень немає.", ""]

    for n, finding in enumerate(findings, 1):
        lines += [
            f"## {n}. Рядок {finding['line']} ({finding['severity']})",
            "",
            f"`{finding['code'].strip()}`",
            "",
            finding["problem"],
            "",
            f"Як виправити: {finding['suggestion']}",
            "",
        ]
        if finding["rule"]:
            lines += [f"Правило проєкту: [[{finding['rule']}]]", ""]

    return "\n".join(lines).rstrip() + "\n"


def publish(ctx: Context, node_input) -> Event:
    state = ctx.state.to_dict()
    lead = state["lead_report"]
    findings = published(state)
    report = render_report(findings, lead["verdict"], lead["summary"])

    ctx.state["findings"] = findings
    ctx.state["report"] = report

    return Event(message=report, output=report)


def reject(node_input: str) -> Event:
    return Event(message=f"Запит відхилено: {node_input}")
