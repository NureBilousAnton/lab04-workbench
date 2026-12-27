import json

import pytest

from app.context import topics_of
from tests.offline import CODE
from workbench.exporters import save_to_inbox


def test_topics_follow_the_code():
    assert topics_of("fn main() {}") == []
    assert len(topics_of(CODE)) == 4


def test_team_gets_rules_from_the_knowledge_base(service):
    nodes = []
    review = service.review(CODE, "users.rs", lambda record: nodes.append(record["node"]))

    assert nodes[:2] == ["intake", "retrieve_context"]
    assert review.result.state["kb_context"].startswith("<fragment")
    assert len(review.findings) == 2


def test_rule_the_reviewer_was_not_given_is_cleared(service):
    rules = [finding["rule"] for finding in service.review(CODE, "users.rs").findings]

    assert "Вигадана нотатка#Розділ" not in rules


def test_sarif_points_at_the_lines(service):
    sarif = json.loads(service.review(CODE, "users.rs").sarif)
    results = sarif["runs"][0]["results"]
    location = results[0]["locations"][0]["physicalLocation"]

    assert sarif["version"] == "2.1.0"
    assert [result["level"] for result in results] == ["error", "warning"]
    assert location["artifactLocation"]["uri"] == "users.rs"
    assert location["region"]["startLine"] == 10


def test_answer_has_confirmed_sources(service):
    answer = service.ask("Яка довжина рядка коду?")

    assert answer.sources
    assert answer.invalid == []
    assert "obsidian://open?vault=kb-vault&file=" in service.link_citations(answer.text)


def test_review_is_saved_only_with_a_reviewer(service):
    review = service.review(CODE, "users.rs")
    with pytest.raises(ValueError):
        service.save_review(review, "  ")

    path = service.save_review(review, "Білоус")
    assert path.parent == service.vault / "Inbox"
    assert 'approved_by: "Білоус"' in path.read_text(encoding="utf-8")
    assert service.history.list()[0]["saved_path"] == f"Inbox/{path.name}"


def test_text_without_code_is_logged_but_not_saved(service):
    review = service.review("Перевір мій проєкт", "snippet.rs")

    assert not review.accepted
    assert service.history.list()[0]["stop_reason"] == "rejected"
    with pytest.raises(ValueError):
        service.save_review(review, "Білоус")


def test_inbox_never_overwrites(tmp_path):
    paths = [save_to_inbox(tmp_path, text, "Рев'ю ../../a.rs") for text in ("1", "2")]

    assert [path.read_text() for path in paths] == ["1", "2"]
    assert all(path.parent == tmp_path / "Inbox" for path in paths)


def test_history_counts_ratings(service):
    run_id = service.ask("Питання").run_id
    service.ask("Друге питання")
    service.history.rate(run_id, True)

    assert service.history.summary()["runs"] == 2
    assert service.history.summary()["positive"] == 1
