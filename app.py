"""タスク管理ツール (Task Manager)

Flask + SQLite で作られたシンプルなタスク管理 Web アプリ。

機能:
  - タスクの追加・完了切り替え・削除
  - 期限 (締切) の設定
  - 優先度 (高 / 中 / 低)
  - タグ (カンマ区切り) による分類
  - SQLite ファイルへの永続保存
"""

import os
import sqlite3
from datetime import datetime

from flask import Flask, g, jsonify, render_template, request

app = Flask(__name__)

# データベースファイルの場所。環境変数で上書き可能（デプロイ時に便利）。
DATABASE = os.environ.get("TASKS_DB", os.path.join(os.path.dirname(__file__), "tasks.db"))

PRIORITIES = ("high", "medium", "low")


# ---------------------------------------------------------------------------
# データベース接続まわり
# ---------------------------------------------------------------------------
def get_db():
    """リクエストごとに 1 つの DB 接続を使い回す。"""
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """テーブルが無ければ作成する。"""
    db = sqlite3.connect(DATABASE)
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            title      TEXT    NOT NULL,
            done       INTEGER NOT NULL DEFAULT 0,
            priority   TEXT    NOT NULL DEFAULT 'medium',
            due_date   TEXT,
            tags       TEXT    NOT NULL DEFAULT '',
            created_at TEXT    NOT NULL
        )
        """
    )
    db.commit()
    db.close()


# ---------------------------------------------------------------------------
# ヘルパー
# ---------------------------------------------------------------------------
def row_to_dict(row):
    """SQLite の Row を JSON で返せる dict に変換する。"""
    return {
        "id": row["id"],
        "title": row["title"],
        "done": bool(row["done"]),
        "priority": row["priority"],
        "due_date": row["due_date"],
        "tags": [t for t in (row["tags"] or "").split(",") if t],
        "created_at": row["created_at"],
    }


def normalize_priority(value):
    return value if value in PRIORITIES else "medium"


def normalize_tags(value):
    """文字列またはリストで来たタグを正規化してカンマ区切り文字列にする。"""
    if isinstance(value, list):
        parts = value
    else:
        parts = (value or "").split(",")
    cleaned = [p.strip() for p in parts if p and p.strip()]
    return ",".join(cleaned)


# ---------------------------------------------------------------------------
# ルーティング
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.get("/api/tasks")
def list_tasks():
    """タスク一覧。優先度の高い順 → 締切の近い順に並べる。"""
    db = get_db()
    rows = db.execute(
        """
        SELECT * FROM tasks
        ORDER BY
            done ASC,
            CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END ASC,
            (due_date IS NULL) ASC,
            due_date ASC,
            created_at DESC
        """
    ).fetchall()
    return jsonify([row_to_dict(r) for r in rows])


@app.post("/api/tasks")
def create_task():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "title is required"}), 400

    db = get_db()
    cur = db.execute(
        """
        INSERT INTO tasks (title, done, priority, due_date, tags, created_at)
        VALUES (?, 0, ?, ?, ?, ?)
        """,
        (
            title,
            normalize_priority(data.get("priority")),
            (data.get("due_date") or "").strip() or None,
            normalize_tags(data.get("tags")),
            datetime.utcnow().isoformat(timespec="seconds"),
        ),
    )
    db.commit()
    row = db.execute("SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(row_to_dict(row)), 201


@app.patch("/api/tasks/<int:task_id>")
def update_task(task_id):
    """タスクの部分更新（完了切り替え・編集など）。"""
    data = request.get_json(silent=True) or {}
    db = get_db()
    row = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if row is None:
        return jsonify({"error": "not found"}), 404

    title = row["title"]
    if "title" in data:
        new_title = (data.get("title") or "").strip()
        if not new_title:
            return jsonify({"error": "title cannot be empty"}), 400
        title = new_title

    done = int(bool(data["done"])) if "done" in data else row["done"]
    priority = normalize_priority(data["priority"]) if "priority" in data else row["priority"]
    due_date = ((data.get("due_date") or "").strip() or None) if "due_date" in data else row["due_date"]
    tags = normalize_tags(data["tags"]) if "tags" in data else row["tags"]

    db.execute(
        """
        UPDATE tasks
        SET title = ?, done = ?, priority = ?, due_date = ?, tags = ?
        WHERE id = ?
        """,
        (title, done, priority, due_date, tags, task_id),
    )
    db.commit()
    row = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return jsonify(row_to_dict(row))


@app.delete("/api/tasks/<int:task_id>")
def delete_task(task_id):
    db = get_db()
    cur = db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "not found"}), 404
    return "", 204


# アプリ読み込み時に DB を初期化しておく（gunicorn などでも確実に作られる）。
init_db()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
