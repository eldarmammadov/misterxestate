import hmac
import os
import re
import secrets
import time
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import json
import urllib.request
import logging

def notify_telegram(service, phone, details):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return
    data = json.dumps({"chat_id": chat, "text": "\n".join(filter(None, [service, phone, details]))}).encode()
    req = urllib.request.Request("https://api.telegram.org/bot" + token + "/sendMessage",
                                 data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=4) as response:
            response.read()
    except OSError:
        logging.warning("Telegram bildirişi çatdırılmadı.")


from flask import (
    Flask, abort, jsonify, redirect, render_template, request,
    send_from_directory, session, url_for,
)
from sqlalchemy import Column, Index, Integer, MetaData, String, Table, create_engine, insert, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import event
from xml.etree import ElementTree as ET
from flask import Response
from werkzeug.middleware.proxy_fix import ProxyFix

BASE_DIR = Path(__file__).resolve().parent
SERVICES = {
    "villa": "Villa konsyerji",
    "watch": "Əmlaka nəzarət",
    "guest_concierge": "Qonaq konsyerji",
    "decoration": "Evin təqdimata hazırlanması və dekorasiyası",
    "apartment": "Mənzil konsyerji",
    "sale_preparation": "Evin satışa hazırlanması",
    "rent_preparation": "Evin kirayəyə hazırlanması",
    "homecoming": "Evə dönüş",
    "move_in": "Köçə hazır ev",
}
BAKU_TIME = ZoneInfo("Asia/Baku")
PAGE_SIZE = 50
metadata = MetaData()
callbacks = Table(
    "callback_requests",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("service", String(32), nullable=False),
    Column("phone", String(16), nullable=False),
    Column("created_at", Integer, nullable=False),
)
Index("callback_requests_dedup", callbacks.c.service, callbacks.c.phone, callbacks.c.created_at)


def normalize_phone(value):
    if not isinstance(value, str) or len(value) > 32:
        return None
    if not re.fullmatch(r"[+0-9().\s-]+", value, re.ASCII):
        return None
    phone = re.sub(r"[().\s-]", "", value, flags=re.ASCII)
    if phone.startswith("00"):
        phone = "+" + phone[2:]
    if re.fullmatch(r"0[0-9]{9}", phone):
        phone = "+994" + phone[1:]
    elif re.fullmatch(r"994[0-9]{9}", phone):
        phone = "+" + phone
    elif re.fullmatch(r"[1-9][0-9]{8}", phone):
        phone = "+994" + phone
    return phone if re.fullmatch(r"\+?[0-9]{7,15}", phone) else None


def database_engine(url):
    if url.startswith(("postgres://", "postgresql://")):
        url = "postgresql+psycopg://" + url.split("://", 1)[1]
    if not url.startswith(("postgresql+psycopg://", "sqlite:")):
        raise RuntimeError("DATABASE_URL must point to PostgreSQL or SQLite.")
    engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)
    if engine.dialect.name == "sqlite":
        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")
    return engine


callback_details = Table("mx_callback_details", metadata,
    Column("callback_id", Integer, primary_key=True), Column("details", String(900), nullable=False))

def record_callback(engine, service, phone, details):
    with engine.begin() as connection:
        if engine.dialect.name == "postgresql":
            # Serialize retries for this service and phone pair.
            connection.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                {"key": f"mister-x-callback:{service}:{phone}"},
            )
        else:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
        now = int(time.time())
        previous = connection.scalar(
            select(callbacks.c.id).select_from(callbacks.outerjoin(callback_details, callbacks.c.id == callback_details.c.callback_id)).where(
                callback_details.c.details == details,
                callbacks.c.service == service,
                callbacks.c.phone == phone,
                callbacks.c.created_at >= now - 600,
            ).limit(1)
        )
        if previous is None:
            result = connection.execute(insert(callbacks).values(service=service, phone=phone, created_at=now))
            connection.execute(callback_details.insert().values(callback_id=result.inserted_primary_key[0], details=details))
            return True
        return False


def local_session_key(instance_path):
    directory = Path(instance_path)
    directory.mkdir(parents=True, exist_ok=True)
    key_path = directory / ".session-key"
    if not key_path.exists():
        with tempfile.NamedTemporaryFile(dir=directory) as candidate:
            candidate.write(secrets.token_bytes(32))
            candidate.flush()
            try:
                os.link(candidate.name, key_path)
            except FileExistsError:
                pass
    return key_path.read_bytes()


def create_app(overrides=None):
    app = Flask(__name__, static_folder=None)
    production = os.environ.get("APP_ENV") == "production"
    app.config.from_mapping(
        DATABASE_URL=os.environ.get("DATABASE_URL"),
        ADMIN_EMAIL=os.environ.get("ADMIN_EMAIL", "").strip().lower(),
        ADMIN_PASSWORD=os.environ.get("ADMIN_PASSWORD", ""),
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        PRODUCTION=production,
        TRUST_PROXY=os.environ.get("TRUST_PROXY") == "1",
        SESSION_COOKIE_NAME="mister_x_estate_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=production,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        SESSION_REFRESH_EACH_REQUEST=False,
        MAX_CONTENT_LENGTH=16384,
    )
    app.config.update(overrides or {})
    if app.config["PRODUCTION"]:
        if not (app.config["DATABASE_URL"] or "").startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
            raise RuntimeError("Set DATABASE_URL to a persistent PostgreSQL database.")
        if not app.config["ADMIN_EMAIL"] or len(app.config["ADMIN_PASSWORD"]) < 16:
            raise RuntimeError("Set ADMIN_EMAIL and an ADMIN_PASSWORD of at least 16 characters.")
        if len(app.config["SECRET_KEY"] or "") < 32:
            raise RuntimeError("Set a random SECRET_KEY of at least 32 characters.")
    if not app.config["SECRET_KEY"]:
        app.config["SECRET_KEY"] = local_session_key(app.instance_path)
    if app.config["TRUST_PROXY"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)
    if not app.config["DATABASE_URL"]:
        instance = Path(app.instance_path)
        instance.mkdir(parents=True, exist_ok=True)
        app.config["DATABASE_URL"] = "sqlite:///" + str(instance / "mister-x.sqlite3")
    engine = database_engine(app.config["DATABASE_URL"])
    app.extensions["callback_engine"] = engine

    def initialize_schema():
        """Create missing tables once all application tables are registered."""
        with engine.begin() as connection:
            if engine.dialect.name == "postgresql":
                connection.execute(text("SELECT pg_advisory_xact_lock(76349153762)"))
            elif engine.dialect.name == "sqlite":
                connection.exec_driver_sql("BEGIN IMMEDIATE")
            metadata.create_all(connection)

    app.cli.command("init-db")(initialize_schema)

    @app.after_request
    def response_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.path.startswith(("/callback-requests", "/api/")):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.errorhandler(SQLAlchemyError)
    def database_unavailable(_error):
        app.logger.error("Callback database unavailable on %s", request.endpoint)
        if request.endpoint == "submit_callback":
            return jsonify(saved=False), 503
        return "Xidmət müvəqqəti əlçatan deyil.", 503

    @app.get("/")
    @app.get("/index.html")
    def home():
        return send_from_directory(BASE_DIR / "site", "index.html")

    @app.get("/<any(app.js,content.js,style.css):filename>")
    def public_code(filename):
        return send_from_directory(BASE_DIR / "site", filename)

    @app.get("/assets/<path:filename>")
    def public_asset(filename):
        return send_from_directory(BASE_DIR / "site" / "assets", filename)

    def public_origin():
        return os.environ.get("PUBLIC_BASE_URL", request.host_url).rstrip("/")

    @app.get("/robots.txt")
    def robots():
        return Response("User-agent: *\nAllow: /\nDisallow: /cabinet\nDisallow: /account\nDisallow: /staff/\nDisallow: /callback-requests\nSitemap: " + public_origin() + "/sitemap.xml\n", mimetype="text/plain")

    @app.get("/sitemap.xml")
    def sitemap():
        root = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
        for page in sorted((BASE_DIR / "site").rglob("*.html")):
            path = page.relative_to(BASE_DIR / "site").as_posix()
            ET.SubElement(ET.SubElement(root, "url"), "loc").text = public_origin() + "/" + ("" if path == "index.html" else path)
        return Response(ET.tostring(root, encoding="utf-8", xml_declaration=True), mimetype="application/xml")

    @app.get("/healthz")
    def health():
        with engine.connect() as connection:
            connection.execute(select(callbacks.c.id).limit(1))
        return "", 204

    @app.post("/api/callback-requests")
    def submit_callback():
        origin = request.headers.get("Origin")
        if request.headers.get("Sec-Fetch-Site") == "cross-site" or (
            origin and origin != request.host_url.rstrip("/")
        ):
            return jsonify(saved=False), 403
        if request.mimetype != "application/json":
            return jsonify(saved=False), 415
        request.max_content_length = 8192
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(saved=False), 422
        service = payload.get("service")
        phone = normalize_phone(payload.get("phone"))
        if not isinstance(service, str) or service not in SERVICES or phone is None:
            return jsonify(saved=False), 422
        area, work, arrival = payload.get("area"), payload.get("work", ""), payload.get("arrivalDate", "")
        if area is not None and (type(area) not in (int, float) or not 0 < area <= 1000000):
            return jsonify(saved=False), 422
        if not isinstance(work, str) or len(work) > 400 or ((area is not None or work) and service not in ("villa", "apartment")):
            return jsonify(saved=False), 422
        if arrival:
            try:
                if service != "homecoming" or datetime.strptime(arrival, "%Y-%m-%d").date().isoformat() != arrival:
                    raise ValueError
            except (TypeError, ValueError):
                return jsonify(saved=False), 422
        details = " · ".join(str(x) for x in [f"{area} m²" if area else "", work.strip(), arrival] if x)
        if record_callback(engine, service, phone, details):
            notify_telegram(SERVICES[service], phone, details)
        return jsonify(saved=True), 201

    def form_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    def valid_token():
        sent = request.form.get("csrf", "").encode()
        expected = session.get("csrf", "").encode()
        return bool(expected) and hmac.compare_digest(sent, expected)

    @app.route("/callback-requests/login", methods=["GET", "POST"])
    def owner_login():
        if not app.config["ADMIN_EMAIL"] or not app.config["ADMIN_PASSWORD"]:
            return render_template("login.html", configured=False), 503
        if session.get("owner"):
            return redirect(url_for("inbox"))
        if request.method == "GET":
            return render_template("login.html", configured=True, csrf=form_token())
        if not valid_token():
            abort(400)
        email = request.form.get("email", "").strip().lower().encode()
        password = request.form.get("password", "").encode()
        email_ok = hmac.compare_digest(email, app.config["ADMIN_EMAIL"].encode())
        password_ok = hmac.compare_digest(password, app.config["ADMIN_PASSWORD"].encode())
        if not (email_ok and password_ok):
            return render_template("login.html", configured=True, csrf=form_token(), failed=True), 401
        session.clear()
        session.permanent = True
        session["owner"] = True
        return redirect(url_for("inbox"))

    @app.get("/callback-requests")
    def inbox():
        if not session.get("owner"):
            return redirect(url_for("owner_login"))
        before = request.args.get("before", type=int)
        with engine.connect() as connection:
            query = select(callbacks, callback_details.c.details).outerjoin(callback_details, callbacks.c.id == callback_details.c.callback_id).order_by(callbacks.c.id.desc()).limit(PAGE_SIZE + 1)
            if before is not None and 0 < before < 2**31:
                query = query.where(callbacks.c.id < before)
            result = connection.execute(query).mappings().all()
        rows = [
            dict(row, title=SERVICES.get(row["service"], row["service"]),
                 date=datetime.fromtimestamp(row["created_at"], BAKU_TIME).strftime("%d.%m.%Y %H:%M"))
            for row in result[:PAGE_SIZE]
        ]
        older = rows[-1]["id"] if len(result) > PAGE_SIZE else None
        return render_template("inbox.html", rows=rows, older=older, before=before, csrf=form_token())

    @app.post("/callback-requests/logout")
    def logout():
        if not valid_token():
            abort(400)
        session.clear()
        return redirect(url_for("owner_login"))

    from cabinet import install
    install(app, engine, metadata, SERVICES, normalize_phone, form_token, valid_token)

    @app.get("/<path:filename>")
    def public_page(filename):
        return send_from_directory(BASE_DIR / "site", filename)

    initialize_schema()
    return app


app = create_app()

if __name__ == "__main__":
    app.run()
