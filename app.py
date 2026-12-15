import hmac
import os
import sys
from contextlib import contextmanager

import psycopg
from flask import Flask, abort, jsonify, request
from psycopg.rows import dict_row

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4096

@contextmanager
def database():
    with psycopg.connect(os.environ["DATABASE_URL"], sslmode="require",
                         connect_timeout=5, row_factory=dict_row) as connection:
        yield connection

def initialize():
    with database() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS mx_estate_members (
                user_id text PRIMARY KEY, email text NOT NULL, name text NOT NULL,
                subscribed boolean NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
                updated_at timestamptz NOT NULL DEFAULT now()
            )
        """)

@app.after_request
def private_response(response):
    response.headers["Cache-Control"] = "no-store"
    return response

@app.post("/v1/member")
def member():
    secret = os.environ.get("MEMBER_API_TOKEN", "")
    if len(secret) < 32 or not hmac.compare_digest(
        request.headers.get("Authorization", "").encode(), ("Bearer " + secret).encode()
    ):
        abort(403)
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400)
    uid, op = data.get("id"), data.get("op")
    if not isinstance(uid, str) or not 1 <= len(uid) <= 512 or op not in ("get","save","import"):
        abort(400)
    with database() as conn:
        if op != "get":
            email, name, subscribed = data.get("email"), data.get("name"), data.get("subscribed")
            if not isinstance(email, str) or not 1 <= len(email) <= 320 or not isinstance(name,str) or not 1 <= len(name.strip()) <= 100 or not isinstance(subscribed,bool):
                abort(422)
            conflict = ("DO NOTHING" if op == "import" else
                        "DO UPDATE SET email=excluded.email,name=excluded.name,subscribed=excluded.subscribed,updated_at=now()")
            conn.execute("""
                INSERT INTO mx_estate_members(user_id,email,name,subscribed)
                VALUES(%s,%s,%s,%s) ON CONFLICT(user_id)
            """ + conflict, (uid,email,name.strip(),subscribed))
        profile = conn.execute("SELECT name,subscribed FROM mx_estate_members WHERE user_id=%s",(uid,)).fetchone()
    return jsonify(profile=profile)

if __name__ == "__main__" and sys.argv[1:] == ["init"]:
    initialize()
