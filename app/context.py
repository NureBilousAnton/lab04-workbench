import re
from collections.abc import Callable

from google.adk import Context

KbSearch = Callable[[str], str]

# What the code contains -> what to look up in the knowledge base.
TOPICS: list[tuple[str, str]] = [
    (r"\bfn\s+\w*[A-Z]", "Який стиль імен мають функції та змінні?"),
    (r"\.unwrap\(\)|\.expect\(|let _ =", "Як хендлер повертає помилку замість unwrap?"),
    (r"SELECT|INSERT|UPDATE|DELETE|sqlx::", "Чому sqlx і як передаються параметри SQL-запиту?"),
    (r"(delete|update|remove)_\w+", "Де перевіряються права доступу до ресурсу?"),
    (r"(?i)password|md5|sha1|argon", "Як хешуються паролі користувачів?"),
    (r"(?i)secret|token|api_?key", "Де зберігається секрет JWT?"),
    (r"(?i)device\w*key|x-api-key", "Як автентифікуються пристрої?"),
    (r"Json<|Deserialize", "Чим перевіряються вхідні дані запиту?"),
    (r"FOR UPDATE|\.begin\(\)|SET\s+\w+\s*=", "Як уникнути рішень на основі застарілих даних?"),
    (r"color_temp|\btemp\b|sunset|sleep_start", "Які фази має циркадний розклад?"),
]
MAX_TOPICS = 6

FRAGMENT = re.compile(r'<fragment source="\[\[(.+?)\]\]".*?</fragment>', re.DOTALL)


def topics_of(code: str) -> list[str]:
    return [query for pattern, query in TOPICS if re.search(pattern, code)][:MAX_TOPICS]


def find_rules(code: str, kb_search: KbSearch) -> dict[str, str]:
    """Returns the note fragments that concern the code: {"Note#Heading": "<fragment ...>"}."""
    rules: dict[str, str] = {}

    for query in topics_of(code):
        # Two best fragments of a topic are enough, the rest only makes the prompt longer.
        for match in list(FRAGMENT.finditer(kb_search(query)))[:2]:
            rules.setdefault(match.group(1), match.group(0))

    return rules


def build_context_node(kb_search: KbSearch):
    def retrieve_context(ctx: Context, node_input: str) -> str:
        rules = find_rules(node_input, kb_search)
        ctx.state["rules"] = sorted(rules)
        ctx.state["kb_context"] = "\n".join(rules.values()) or "NOT_FOUND"

        return node_input

    return retrieve_context
