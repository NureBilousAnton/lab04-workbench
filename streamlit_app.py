import pandas as pd
import streamlit as st

from kb.config import PROJECT
from workbench.service import WorkbenchService, build_service

MAX_REVIEWS = 10
SAMPLE = PROJECT / "eval/samples/users.rs"

NODES = {
    "intake": "Перевірка вхідного коду",
    "retrieve_context": "Пошук правил проєкту в базі знань",
    "style_reviewer": "Рецензент зі стилю завершив роботу",
    "bug_hunter": "Рецензент із помилок завершив роботу",
    "security_reviewer": "Рецензент із безпеки завершив роботу",
    "collect": "Перевірка номерів рядків",
    "lead_reviewer": "Головний рецензент склав звіт",
    "report_check": "Перевірка звіту",
    "critic": "Критик перевірив звіт",
    "gate": "Рішення щодо звіту",
    "publish": "Формування звіту",
    "reject": "Запит відхилено",
}
COLUMNS = {
    "id": "№",
    "kind": "Дія",
    "created": "Час запуску",
    "input": "Запит",
    "findings": "Зауважень",
    "llm_calls": "Викликів моделі",
    "tokens": "Токенів",
    "seconds": "Час, с",
    "stop_reason": "Причина зупинки",
    "rating": "Оцінка",
    "saved_path": "Нотатка",
}

st.set_page_config(page_title="Робоче місце рев'ю Rust")


@st.cache_resource
def cached_service() -> WorkbenchService:
    return build_service()


def get_service() -> WorkbenchService:
    # Tests and the demo put their own service into the session.
    if "service" in st.session_state:
        return st.session_state.service

    try:
        return cached_service()
    except (RuntimeError, ValueError) as error:
        st.error(f"Не вдалося запустити сервіс: {error}")
        st.info("Перевірте файл .env і побудуйте індекс: uv run python -m kb.indexer")
        st.stop()


def show_review(service: WorkbenchService, review) -> None:
    if not review.accepted:
        st.warning(review.report)
        return

    result = review.result
    columns = st.columns(4)
    columns[0].metric("Зауважень", len(review.findings))
    columns[1].metric("Викликів моделі", result.llm_calls)
    columns[2].metric("Токенів", result.tokens)
    columns[3].metric("Час, с", result.seconds)

    if review.findings:
        table = pd.DataFrame(review.findings)[["line", "severity", "problem"]]
        table.columns = ["Рядок", "Серйозність", "Проблема"]
        st.dataframe(table, hide_index=True)

    with st.container(border=True):
        # The page has its own title, so the headings of the report go two levels down.
        body = review.report.removeprefix("# Звіт рев'ю").replace("\n## ", "\n#### ")
        st.markdown(service.link_citations(body))

    columns = st.columns(2)
    columns[0].download_button("Завантажити звіт .md", review.report, file_name="review.md")
    columns[1].download_button(
        "Завантажити SARIF .json", review.sarif, file_name="review.sarif.json"
    )

    st.subheader("Перевірка людиною")
    reviewer = st.text_input("Ваше ім'я", key=f"reviewer_{review.run_id}")
    confirmed = st.checkbox("Зауваження перевірено за кодом", key=f"confirmed_{review.run_id}")
    if st.button("Зберегти в базу знань", disabled=not (confirmed and reviewer.strip())):
        path = service.save_review(review, reviewer)
        st.success(f"Збережено: Inbox/{path.name}")

    st.caption("Чи корисний звіт?")
    rating = st.feedback("thumbs", key=f"rating_{review.run_id}")
    if rating is not None:
        service.history.rate(review.run_id, bool(rating))


def insert_sample() -> None:
    st.session_state.pasted = SAMPLE.read_text(encoding="utf-8")


def review_tab(service: WorkbenchService) -> None:
    state = st.session_state

    st.button("Вставити приклад", on_click=insert_sample)

    with st.form("review"):
        upload = st.file_uploader("Файл .rs", type="rs")
        pasted = st.text_area("або код", height=160, placeholder="fn main() { ... }", key="pasted")
        submitted = st.form_submit_button("Перевірити", disabled=state.reviews >= MAX_REVIEWS)

    code = upload.getvalue().decode("utf-8", errors="replace") if upload else pasted
    if submitted and "demo_code" in state and code.strip() != state.demo_code.strip():
        # The scripted answers fit one file, any other would look free of problems.
        state.pop("last_review", None)
        st.warning("Демонстраційний режим перевіряє лише приклад users.rs.")
    elif submitted and code.strip():
        state.reviews += 1

        with st.status("Команда перевіряє код", expanded=True) as status:

            def show(record: dict) -> None:
                if record["node"] in NODES:
                    route = f" ({record['route']})" if record["route"] else ""
                    status.write(NODES[record["node"]] + route)

            name = upload.name if upload else "snippet.rs"
            state.last_review = service.review(code, name, show)
            status.update(label="Перевірку завершено", state="complete", expanded=False)

    if "last_review" in state:
        show_review(service, state.last_review)


def ask_tab(service: WorkbenchService) -> None:
    messages = st.session_state.messages

    for message in messages:
        st.chat_message(message["role"]).markdown(message["text"])

    if not messages:
        st.caption(
            "Наприклад: Яка найбільша довжина рядка коду? Де зберігається секрет JWT? "
            "Що це за проєкт?"
        )

    question = st.chat_input("Запитайте про конвенції або рішення проєкту")
    if not question:
        return

    messages.append({"role": "user", "text": question})
    st.chat_message("user").markdown(question)

    with st.spinner("Пошук у базі знань"):
        answer = service.ask(question)

    text = service.link_citations(answer.text)
    if answer.sources:
        notes = sorted({label.split("#")[0] for label in answer.sources})
        links = ", ".join(f"[{note}]({service.obsidian_url(note)})" for note in notes)
        text += f"\n\nЗнайдені нотатки: {links}"
    if answer.invalid:
        text += f"\n\nПосилання без підтвердження: {', '.join(answer.invalid)}"

    messages.append({"role": "assistant", "text": text})
    st.rerun()


def history_tab(service: WorkbenchService) -> None:
    rows = service.history.list()
    if not rows:
        st.caption("Запусків ще немає.")
        return

    summary = service.history.summary()
    positive = summary["positive"]
    columns = st.columns(4)
    columns[0].metric("Запусків", summary["runs"])
    columns[1].metric("Викликів моделі, середнє", round(summary["llm_calls"], 1))
    columns[2].metric("Час, середнє, с", round(summary["seconds"], 1))
    columns[3].metric("Корисних", "немає" if positive is None else f"{positive:.0%}")

    table = pd.DataFrame(rows)
    st.dataframe(table.rename(columns=COLUMNS), hide_index=True)
    st.download_button("Експорт CSV", table.to_csv(index=False), file_name="runs.csv")


service = get_service()
st.session_state.setdefault("messages", [])
st.session_state.setdefault("reviews", 0)

st.title("Робоче місце рев'ю Rust")
st.write(
    "Для розробників проєкту LumiRum: агенти перевіряють один файл Rust за правилами проєкту, "
    "а база знань відповідає на запитання про них. Немає свого файлу? Вставте приклад."
)
if "demo_code" in st.session_state:
    st.info(
        "Демонстраційний режим без моделі: відповіді записано заздалегідь. Перевіряється лише "
        "приклад, а база знань завжди відповідає про довжину рядка."
    )
limits = st.empty()

tabs = st.tabs(["Рев'ю коду", "База знань", "Історія і метрики"])
with tabs[0]:
    review_tab(service)
with tabs[1]:
    ask_tab(service)
with tabs[2]:
    history_tab(service)

# Filled last to count the review of this very run.
limits.caption(
    f"Перевірок у сесії: {st.session_state.reviews} з {MAX_REVIEWS}. База знань: {service.vault.name}"
)
