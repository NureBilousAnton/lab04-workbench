from streamlit.testing.v1 import AppTest

from tests.offline import CODE


def start(service=None) -> AppTest:
    app = AppTest.from_file("../streamlit_app.py", default_timeout=60)
    if service:
        app.session_state["service"] = service

    return app.run()


def button(app: AppTest, label: str):
    return next(b for b in app.button if b.label == label)


def run_review(app: AppTest) -> AppTest:
    app.text_area[0].input(CODE)

    return button(app, "Перевірити").click().run()


def test_three_tabs(service):
    app = start(service)

    assert not app.exception
    assert [tab.label for tab in app.tabs] == ["Рев'ю коду", "База знань", "Історія і метрики"]


def test_review_shows_the_report_with_links(service):
    app = run_review(start(service))
    report = next(md.value for md in app.markdown if "Висновок:" in md.value)

    assert not app.exception
    assert "Рядок 10 (critical)" in report
    assert "(obsidian://open?vault=kb-vault" in report


def test_saving_needs_a_name_and_a_confirmation(service):
    app = run_review(start(service))
    assert button(app, "Зберегти в базу знань").disabled

    app.text_input[0].input("Білоус")
    app.checkbox[0].check().run()
    button(app, "Зберегти в базу знань").click().run()

    assert "Збережено" in app.success[0].value
    assert len(list((service.vault / "Inbox").glob("*.md"))) == 1


def test_chat_keeps_the_conversation(service):
    app = start(service)
    app.chat_input[0].set_value("Яка довжина рядка?").run()
    app.chat_input[0].set_value("А відступи?").run()

    assert [m.name for m in app.chat_message] == ["user", "assistant"] * 2
    assert "Знайдені нотатки" in app.chat_message[1].markdown[0].value


def test_sample_can_be_reviewed(service):
    app = button(start(service), "Вставити приклад").click().run()
    assert app.text_area[0].value == CODE

    app = button(app, "Перевірити").click().run()
    assert app.metric[0].value == "2"


def test_demo_refuses_other_code(service):
    app = start(service)
    app.session_state["demo_code"] = CODE
    app.text_area[0].input("fn main() {}")
    button(app, "Перевірити").click().run()

    assert "лише приклад" in app.warning[0].value
    assert not app.metric


def test_reviews_are_limited(service):
    app = start(service)
    app.session_state["reviews"] = 10

    assert button(app.run(), "Перевірити").disabled


def test_missing_configuration_is_reported(monkeypatch):
    monkeypatch.setenv("OBSIDIAN_VAULT", "/nowhere")
    app = start()

    assert not app.exception
    assert "Не вдалося запустити сервіс" in app.error[0].value
