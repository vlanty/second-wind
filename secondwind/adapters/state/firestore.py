"""`StateStore` on Firestore.

Layout:
  users/{user_id}                  profile{...}, settings{...}, pending{...}
  users/{user_id}/goals/active     the current goal (one at a time)
  users/{user_id}/usage/{YYYY-MM}  calls, input_tokens, output_tokens, cost_usd
  users/{user_id}/dialog/{auto}    q, a, at: the last dialog exchanges (core/dialog.py)
  users/{user_id}/answers/{key}    text, at: the answer cache (core/answer_cache.py)
  users/{user_id}/cache/snapshot   the data for the model, per data version and day (architecture 2.6)
  identities/{provider:id}         user_id   (e.g. identities/telegram:123)
"""

from __future__ import annotations


class FirestoreStore:
    def __init__(self, project: str, client=None) -> None:
        from google.cloud import firestore  # imported lazily: tests don't need the package

        self._fs = firestore
        self.db = client or firestore.Client(project=project)

    def _doc(self, user_id):
        if not user_id:
            raise ValueError("user_id is required")
        return self.db.collection("users").document(str(user_id))

    def get_user(self, user_id):
        snap = self._doc(user_id).get()
        return (snap.to_dict() or {}) if snap.exists else {}

    def update_profile(self, user_id, fields):
        data = {f"profile.{k}": (self._fs.DELETE_FIELD if v is None else v) for k, v in fields.items()}
        self._update(user_id, data)

    def clear_profile(self, user_id):
        self._update(user_id, {"profile": {}})

    def update_settings(self, user_id, fields):
        self._update(user_id, {f"settings.{k}": v for k, v in fields.items()})

    def set_pending(self, user_id, pending):
        self._update(user_id, {"pending": self._fs.DELETE_FIELD if pending is None else pending})

    def _update(self, user_id, data):
        doc = self._doc(user_id)
        try:
            doc.update(data)
        except Exception as e:  # NotFound on the first write for this user
            if type(e).__name__ != "NotFound":
                raise
            doc.set({"profile": {}, "settings": {}})
            doc.update(data)

    def get_goal(self, user_id):
        snap = self._doc(user_id).collection("goals").document("active").get()
        return snap.to_dict() if snap.exists else None

    def set_goal(self, user_id, goal):
        self._doc(user_id).collection("goals").document("active").set(goal)

    def delete_goal(self, user_id):
        self._doc(user_id).collection("goals").document("active").delete()

    def add_usage(self, user_id, month, input_tokens, output_tokens, cost_usd):
        inc = self._fs.Increment
        self._doc(user_id).collection("usage").document(month).set({
            "calls": inc(1), "input_tokens": inc(input_tokens),
            "output_tokens": inc(output_tokens), "cost_usd": inc(cost_usd),
        }, merge=True)

    def get_usage(self, user_id, month):
        snap = self._doc(user_id).collection("usage").document(month).get()
        return (snap.to_dict() or {}) if snap.exists else {}

    def update_guard(self, user_id, guard):
        self._update(user_id, {"guard": guard})

    def add_dialog(self, user_id, entry):
        from secondwind.core.dialog import KEEP
        col = self._doc(user_id).collection("dialog")
        col.add(entry)
        for old in list(col.order_by("at", direction=self._fs.Query.DESCENDING).offset(KEEP).stream()):
            old.reference.delete()

    def get_dialog(self, user_id):
        return [d.to_dict() for d in self._doc(user_id).collection("dialog").order_by("at").stream()]

    def get_cached_answer(self, user_id, key):
        snap = self._doc(user_id).collection("answers").document(key).get()
        return (snap.to_dict() or {}).get("text") if snap.exists else None

    def put_cached_answer(self, user_id, key, text):
        from datetime import datetime, timezone
        from secondwind.core.answer_cache import KEEP
        col = self._doc(user_id).collection("answers")
        col.document(key).set({"text": text, "at": datetime.now(timezone.utc).isoformat()})
        for old in list(col.order_by("at", direction=self._fs.Query.DESCENDING).offset(KEEP).stream()):
            old.reference.delete()

    def get_snapshot(self, user_id):
        snap = self._doc(user_id).collection("cache").document("snapshot").get()
        return snap.to_dict() if snap.exists else None

    def put_snapshot(self, user_id, snapshot):
        self._doc(user_id).collection("cache").document("snapshot").set(snapshot)

    def get_identity(self, key):
        snap = self.db.collection("identities").document(key).get()
        return (snap.to_dict() or {}).get("user_id") if snap.exists else None

    def link_identity(self, key, user_id):
        self.db.collection("identities").document(key).set({"user_id": user_id})
