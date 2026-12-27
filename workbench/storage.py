import sqlite3
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")


class HistoryStore:
    def __init__(self, path: Path | str):
        self.path = path
        self.execute(SCHEMA)

    def execute(self, sql: str, params: tuple = ()) -> list[dict]:
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        try:
            with db:
                return [dict(row) for row in db.execute(sql, params)]
        finally:
            db.close()

    def add(self, **fields) -> int:
        columns = ", ".join(fields)
        marks = ", ".join("?" * len(fields))
        sql = f"INSERT INTO runs ({columns}) VALUES ({marks}) RETURNING id"

        return self.execute(sql, tuple(fields.values()))[0]["id"]

    def rate(self, run_id: int, positive: bool) -> None:
        self.execute("UPDATE runs SET rating = ? WHERE id = ?", (int(positive), run_id))

    def mark_saved(self, run_id: int, path: str) -> None:
        self.execute("UPDATE runs SET saved_path = ? WHERE id = ?", (path, run_id))

    def list(self) -> list[dict]:
        return self.execute(
            "SELECT id, kind, created, input, findings, llm_calls, tokens, seconds, stop_reason,"
            " rating, saved_path FROM runs ORDER BY id DESC"
        )

    def summary(self) -> dict:
        return self.execute(
            "SELECT count(*) AS runs, avg(llm_calls) AS llm_calls, avg(seconds) AS seconds,"
            " avg(rating) AS positive FROM runs"
        )[0]
