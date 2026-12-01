"""`StateStore` on Postgres: the bot's profile, settings, goal, usage, dialog, caches, identities.

Tables (created by schema.migrate):
  bot_users       user_id -> doc {profile, settings, pending, guard}
  bot_goals       user_id -> the current goal
  bot_usage       (user_id, month) -> calls, tokens, cost
  bot_dialog      the last dialog.KEEP exchanges per user
  bot_answers     the last answer_cache.KEEP answers per user
  bot_snapshots   user_id -> the data snapshot for the model
  bot_identities  "<provider>:<id>" -> user_id
"""

from __future__ import annotations

from datetime import datetime, timezone

from psycopg.types.json import Jsonb

from secondwind.adapters.postgres import connect, ident


class PostgresStore:
    def __init__(self, url: str, schema: str) -> None:
        self.url, self.s = url, ident(schema)

    @staticmethod
    def _uid(user_id) -> str:
        if not user_id:
            raise ValueError("user_id is required")
        return str(user_id)

    def _one(self, sql: str, *params):
        """`sql` names tables as {s}.name; JSON literals go in as parameters, never in the text."""
        with connect(self.url) as conn:
            return conn.execute(sql.replace("{s}", self.s), params).fetchone()

    def _run(self, sql: str, *params) -> None:
        with connect(self.url) as conn:
            conn.execute(sql.replace("{s}", self.s), params)

    # ── user record ──
    def get_user(self, user_id):
        row = self._one("SELECT doc FROM {s}.bot_users WHERE user_id = %s", self._uid(user_id))
        return row["doc"] if row else {}

    def _patch(self, user_id, update: str, *params) -> None:
        """Creates the user ({profile: {}, settings: {}}) on the first write, then sets doc = `update`."""
        uid = self._uid(user_id)
        with connect(self.url) as conn:
            conn.execute(f"INSERT INTO {self.s}.bot_users (user_id, doc) VALUES (%s, %s) ON CONFLICT (user_id) DO NOTHING",
                         (uid, Jsonb({"profile": {}, "settings": {}})))
            conn.execute(f"UPDATE {self.s}.bot_users AS u SET doc = {update} WHERE user_id = %s", (*params, uid))

    def update_profile(self, user_id, fields):
        keep = {k: v for k, v in fields.items() if v is not None}
        drop = [k for k, v in fields.items() if v is None]
        self._patch(user_id, "jsonb_set(u.doc, ARRAY['profile'], "
                             "(COALESCE(u.doc->'profile', '{}'::jsonb) - CAST(%s AS text[])) || %s)", drop, Jsonb(keep))

    def clear_profile(self, user_id):
        self._patch(user_id, "jsonb_set(u.doc, ARRAY['profile'], '{}'::jsonb)")

    def update_settings(self, user_id, fields):
        self._patch(user_id, "jsonb_set(u.doc, ARRAY['settings'], COALESCE(u.doc->'settings', '{}'::jsonb) || %s)",
                    Jsonb(fields))

    def set_pending(self, user_id, pending):
        if pending is None:
            self._patch(user_id, "u.doc - 'pending'")
        else:
            self._patch(user_id, "jsonb_set(u.doc, ARRAY['pending'], %s)", Jsonb(pending))

    def update_guard(self, user_id, guard):
        self._patch(user_id, "jsonb_set(u.doc, ARRAY['guard'], %s)", Jsonb(guard))

    # ── goal ──
    def get_goal(self, user_id):
        row = self._one("SELECT goal FROM {s}.bot_goals WHERE user_id = %s", self._uid(user_id))
        return row["goal"] if row else None

    def set_goal(self, user_id, goal):
        self._run("INSERT INTO {s}.bot_goals (user_id, goal) VALUES (%s, %s) "
                  "ON CONFLICT (user_id) DO UPDATE SET goal = EXCLUDED.goal", self._uid(user_id), Jsonb(goal))

    def delete_goal(self, user_id):
        self._run("DELETE FROM {s}.bot_goals WHERE user_id = %s", self._uid(user_id))

    # ── AI usage ──
    def add_usage(self, user_id, month, input_tokens, output_tokens, cost_usd):
        self._run("INSERT INTO {s}.bot_usage AS u (user_id, month, calls, input_tokens, output_tokens, cost_usd) "
                  "VALUES (%s, %s, 1, %s, %s, %s) ON CONFLICT (user_id, month) DO UPDATE SET "
                  "calls = u.calls + 1, input_tokens = u.input_tokens + EXCLUDED.input_tokens, "
                  "output_tokens = u.output_tokens + EXCLUDED.output_tokens, cost_usd = u.cost_usd + EXCLUDED.cost_usd",
                  self._uid(user_id), month, int(input_tokens), int(output_tokens), float(cost_usd))

    def get_usage(self, user_id, month):
        row = self._one("SELECT calls, input_tokens, output_tokens, cost_usd FROM {s}.bot_usage "
                        "WHERE user_id = %s AND month = %s", self._uid(user_id), month)
        return dict(row) if row else {}

    # ── dialog history ──
    def add_dialog(self, user_id, entry):
        from secondwind.core.dialog import KEEP
        uid = self._uid(user_id)
        with connect(self.url) as conn:
            conn.execute(f"INSERT INTO {self.s}.bot_dialog (user_id, at, entry) VALUES (%s, %s, %s)",
                         (uid, str(entry.get("at", "")), Jsonb(entry)))
            conn.execute(f"DELETE FROM {self.s}.bot_dialog WHERE user_id = %s AND id NOT IN "
                         f"(SELECT id FROM {self.s}.bot_dialog WHERE user_id = %s ORDER BY at DESC, id DESC LIMIT %s)",
                         (uid, uid, KEEP))

    def get_dialog(self, user_id):
        with connect(self.url) as conn:
            rows = conn.execute(f"SELECT entry FROM {self.s}.bot_dialog WHERE user_id = %s ORDER BY at, id",
                                (self._uid(user_id),)).fetchall()
        return [r["entry"] for r in rows]

    # ── answer cache ──
    def get_cached_answer(self, user_id, key):
        row = self._one("SELECT text FROM {s}.bot_answers WHERE user_id = %s AND key = %s", self._uid(user_id), key)
        return row["text"] if row else None

    def put_cached_answer(self, user_id, key, text):
        from secondwind.core.answer_cache import KEEP
        uid = self._uid(user_id)
        with connect(self.url) as conn:
            conn.execute(f"INSERT INTO {self.s}.bot_answers (user_id, key, text, at) VALUES (%s, %s, %s, %s) "
                         "ON CONFLICT (user_id, key) DO UPDATE SET text = EXCLUDED.text, at = EXCLUDED.at, "
                         f"seq = nextval(pg_get_serial_sequence('{self.s}.bot_answers', 'seq'))",
                         (uid, key, text, datetime.now(timezone.utc)))
            conn.execute(f"DELETE FROM {self.s}.bot_answers WHERE user_id = %s AND key NOT IN "
                         f"(SELECT key FROM {self.s}.bot_answers WHERE user_id = %s ORDER BY seq DESC LIMIT %s)",
                         (uid, uid, KEEP))

    # ── data snapshot ──
    def get_snapshot(self, user_id):
        row = self._one("SELECT snapshot FROM {s}.bot_snapshots WHERE user_id = %s", self._uid(user_id))
        return row["snapshot"] if row else None

    def put_snapshot(self, user_id, snapshot):
        self._run("INSERT INTO {s}.bot_snapshots (user_id, snapshot) VALUES (%s, %s) "
                  "ON CONFLICT (user_id) DO UPDATE SET snapshot = EXCLUDED.snapshot",
                  self._uid(user_id), Jsonb(snapshot))

    # ── identities ──
    def get_identity(self, key):
        row = self._one("SELECT user_id FROM {s}.bot_identities WHERE key = %s", key)
        return row["user_id"] if row else None

    def link_identity(self, key, user_id):
        self._run("INSERT INTO {s}.bot_identities (key, user_id) VALUES (%s, %s) "
                  "ON CONFLICT (key) DO UPDATE SET user_id = EXCLUDED.user_id", key, self._uid(user_id))
