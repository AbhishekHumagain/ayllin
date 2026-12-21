"""Durable owner conversations with short transactions and expiring generation leases."""

import json
import time
import uuid

from ayllin.domain.errors import ApplicationError
from ayllin.infrastructure.store import connect


class StoredConversations:
    def list(self):
        with connect() as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT id,title,created_at,updated_at FROM conversations ORDER BY updated_at DESC,id LIMIT 100"
                )
            ]

    def create(self):
        now = time.time()
        item = {
            "id": str(uuid.uuid4()),
            "title": "New conversation",
            "created_at": now,
            "updated_at": now,
        }
        with connect() as db:
            db.begin_write()
            if db.execute("SELECT count(*) FROM conversations").fetchone()[0] >= 100:
                raise ApplicationError("Delete an old conversation before creating another.", 409)
            db.execute(
                "INSERT INTO conversations(id,title,created_at,updated_at) VALUES (%s,%s,%s,%s)",
                tuple(item.values()),
            )
        return item

    def _get(self, db, conversation_id):
        row = db.execute("SELECT * FROM conversations WHERE id=%s", (conversation_id,)).fetchone()
        if row is None:
            raise ApplicationError("Conversation not found.", 404)
        return dict(row)

    def _messages(self, db, conversation_id, limit=400):
        rows = db.execute(
            "SELECT id,role,content,sources,created_at,turn FROM conversation_messages WHERE conversation_id=%s ORDER BY turn DESC,role ASC LIMIT %s",
            (conversation_id, limit),
        ).fetchall()
        return [dict(dict(r), sources=json.loads(r["sources"])) for r in reversed(rows)]

    def history(self, conversation_id):
        with connect() as db:
            row = self._get(db, conversation_id)
            return {
                "id": row["id"],
                "title": row["title"],
                "messages": self._messages(db, conversation_id),
            }

    def delete(self, conversation_id):
        with connect() as db:
            db.begin_write()
            self._get(db, conversation_id)
            db.execute(
                "DELETE FROM conversation_messages WHERE conversation_id=%s", (conversation_id,)
            )
            db.execute("DELETE FROM conversations WHERE id=%s", (conversation_id,))

    def claim(self, conversation_id):
        now = time.time()
        token = str(uuid.uuid4())
        with connect() as db:
            db.begin_write()
            row = self._get(db, conversation_id)
            if row["lease_until"] and row["lease_until"] > now:
                raise ApplicationError("This conversation is already answering. Please wait.", 409)
            if row["version"] >= 200:
                raise ApplicationError("This conversation is full. Start a new conversation.", 409)
            db.execute(
                "UPDATE conversations SET lease_token=%s,lease_until=%s WHERE id=%s",
                (token, now + 180, conversation_id),
            )
            return {"token": token, "messages": self._messages(db, conversation_id, 16)}

    def finish(self, conversation_id, token, question, answer):
        now = time.time()
        with connect() as db:
            db.begin_write()
            row = self._get(db, conversation_id)
            if row["lease_token"] != token or row["lease_until"] < now:
                raise ApplicationError("The conversation changed. Please retry your question.", 409)
            turn = row["version"] + 1
            records = []
            for role, content, sources in [
                ("user", question, []),
                ("assistant", answer["content"], answer["sources"]),
            ]:
                record = {
                    "id": str(uuid.uuid4()),
                    "role": role,
                    "content": content,
                    "sources": sources,
                    "created_at": now,
                    "turn": turn,
                }
                db.execute(
                    "INSERT INTO conversation_messages VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    (record["id"], conversation_id, turn, role, content, json.dumps(sources), now),
                )
                records.append(record)
            title = question[:70] if row["version"] == 0 else row["title"]
            db.execute(
                "UPDATE conversations SET title=%s,version=%s,updated_at=%s,lease_token=NULL,lease_until=NULL WHERE id=%s",
                (title, turn, now, conversation_id),
            )
            return {"conversation_id": conversation_id, "messages": records, "read_only": True}

    def release(self, conversation_id, token):
        with connect() as db:
            db.execute(
                "UPDATE conversations SET lease_token=NULL,lease_until=NULL WHERE id=%s AND lease_token=%s",
                (conversation_id, token),
            )

    def memories(self):
        with connect() as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT id,content,created_at FROM assistant_memories ORDER BY created_at,id LIMIT 20"
                )
            ]

    def remember(self, content):
        item = {"id": str(uuid.uuid4()), "content": content.strip(), "created_at": time.time()}
        with connect() as db:
            db.begin_write()
            if db.execute("SELECT count(*) FROM assistant_memories").fetchone()[0] >= 20:
                raise ApplicationError(
                    "Memory is full. Delete a preference before adding another.", 409
                )
            db.execute("INSERT INTO assistant_memories VALUES (%s,%s,%s)", tuple(item.values()))
        return item

    def forget(self, memory_id):
        with connect() as db:
            db.execute("DELETE FROM assistant_memories WHERE id=%s", (memory_id,))
