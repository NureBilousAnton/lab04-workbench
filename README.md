# lab04-workbench

Робоче місце для рев'ю коду Rust: команда агентів перевіряє файл за правилами з бази знань, людина підтверджує звіт і зберігає його в Obsidian.

    cp .env.example .env              # додати ключ Gemini API
    uv run python -m kb.indexer
    uv run streamlit run streamlit_app.py

Демонстраційний режим без ключа:

    PYTHONPATH=. uv run streamlit run tests/demo_app.py

- `app/`, `kb/`: команда агентів з lab03-mas і база знань з lab02-knowledge
- `workbench/`: сервісний шар, журнал, експорт
- `eval/`: справжні запуски, приклад SARIF
- `WORKBENCH-CARD.md`: паспорт робочого місця
- `report.pdf`: звіт
