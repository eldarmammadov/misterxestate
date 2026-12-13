import hmac
import os
import re
import secrets
import time
import requests
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from flask import (
    Flask, Response, abort, jsonify, redirect, render_template, request,
    send_from_directory, session, url_for,
)
from sqlalchemy import Column, Index, Integer, MetaData, String, Table, create_engine, insert, select, text
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.middleware.proxy_fix import ProxyFix

BASE_DIR = Path(__file__).resolve().parent
SERVICES = {
    "villa": "Villa konsyerji",
    "watch": "Əmlaka nəzarət",
    "rental": "Airbnb idarəçiliyi",
    "decoration": "Home Staging və ev dekorasiyası",
    "real_estate": "Seçilmiş daşınmaz əmlak",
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
PUBLIC_PAGES = (
    "services.html", "properties.html", "portfolio.html", "about.html",
    "contact.html", "services/villa.html", "services/watch.html",
    "services/rental.html", "services/decoration.html", "services/real-estate.html",
)
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"




def canonical_origin(value):
    """Accept a configured HTTP(S) origin only, never a forwarded/request host."""
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    if not re.fullmatch(r"https?://[A-Za-z0-9.\[\]:-]+/?", value, re.ASCII):
        raise RuntimeError("PUBLIC_BASE_URL must be an absolute HTTP(S) origin, without a path.")
    try:
        parsed = urlsplit(value)
        if not parsed.hostname:
            raise ValueError()
        parsed.port
    except ValueError:
        raise RuntimeError("PUBLIC_BASE_URL is not a valid HTTP(S) origin.") from None
    return value.rstrip("/")


def telegram_notify_us(*, token, chat_id, service, phone, logger):
    """Notify only about a committed request; never expose Telegram errors or secrets."""
    category = request.form.get('service-select') or request.referrer or None
    print('category---<<>>', category)
    print(request.referrer)
    print(request.form.get('service-select'))
    print(request.endpoint)
    print(request.path)
    print(request.url)
    print(request.content_type)
    print(request.full_path)
    print(request.user_agent)
    print(request.origin)
    if not token or not chat_id:
        return False
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        logger.warning("Telegram notification skipped: invalid bot configuration.")
        return False

    message = f"Mister X Estate | Yeni geri zəng müraciəti\nXidmət: {SERVICES[service]}\nTelefon: {phone} \n Kategoqriya: {category}"
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": message},
            timeout=(2.5, 4),
            allow_redirects=False,
        )
        response.raise_for_status()
        payload = response.json()
        if response.status_code != 200 or not isinstance(payload, dict) or payload.get("ok") is not True:
            logger.warning("Telegram notification failed: provider rejected the request.")
            return False
    except (requests.RequestException, ValueError):
        # A requests exception may contain the bot URL (and token); do not log it.
        logger.warning("Telegram notification failed after the callback was saved.")
        return False
    return True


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
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


def record_callback(engine, service, phone):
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
            select(callbacks.c.id).where(
                callbacks.c.service == service,
                callbacks.c.phone == phone,
                callbacks.c.created_at >= now - 600,
            ).limit(1)
        )
        if previous is not None:
            return False
        connection.execute(insert(callbacks).values(service=service, phone=phone, created_at=now))
    return True


def create_app(overrides=None):
    app = Flask(__name__, static_folder=None)
    production = os.environ.get("APP_ENV") == "production"
    app.config.from_mapping(
        DATABASE_URL=os.environ.get("DATABASE_URL"),
        PUBLIC_BASE_URL=os.environ.get("PUBLIC_BASE_URL") or os.environ.get("RENDER_EXTERNAL_URL"),
        TELEGRAM_BOT_TOKEN=os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(),
        TELEGRAM_CHAT_ID=os.environ.get("TELEGRAM_CHAT_ID", "").strip(),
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
    print('---->>>>>>',app.config["DATABASE_URL"])
    print('---->>>>>>', app.config["PUBLIC_BASE_URL"])
    print('---->>>>>>', app.config["TELEGRAM_BOT_TOKEN"])
    print('---->>>>>>', production)
    app.config.update(overrides or {})
    base_url = canonical_origin(app.config["PUBLIC_BASE_URL"])
    if app.config["PRODUCTION"] and base_url and not base_url.startswith("https://"):
        raise RuntimeError("Set an HTTPS PUBLIC_BASE_URL in production.")
    if not app.config["PRODUCTION"] and not base_url:
        base_url = "http://127.0.0.1:5000"
    site_dir = BASE_DIR / "site"
    if app.config["PRODUCTION"]:
        if not (app.config["DATABASE_URL"] or "").startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
            raise RuntimeError("Set DATABASE_URL to a persistent PostgreSQL database.")
        if not app.config["ADMIN_EMAIL"] or len(app.config["ADMIN_PASSWORD"]) < 16:
            raise RuntimeError("Set ADMIN_EMAIL and an ADMIN_PASSWORD of at least 16 characters.")
        if len(app.config["SECRET_KEY"] or "") < 32:
            raise RuntimeError("Set a random SECRET_KEY of at least 32 characters.")
    if not app.config["SECRET_KEY"]:
        app.config["SECRET_KEY"] = secrets.token_hex(32)
    if app.config["TRUST_PROXY"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)
    if not app.config["DATABASE_URL"]:
        print(app.config["DATABASE_URL"])
        if app.config['PRODUCTION']:
            raise RuntimeError('DATABASE_URL is required')
        instance = Path(app.instance_path)
        instance.mkdir(parents=True, exist_ok=True)
        app.config["DATABASE_URL"] = "sqlite:///" + str(instance / "mister-x.sqlite3")
    engine = database_engine(app.config["DATABASE_URL"])
    app.extensions["callback_engine"] = engine

    @app.cli.command("init-db")
    def init_db():
        """Create the callback table and indexes if they are missing."""
        with engine.begin() as connection:
            if engine.dialect.name == "postgresql":
                connection.execute(text("SELECT pg_advisory_xact_lock(76349153762)"))
            metadata.create_all(connection)

    @app.after_request
    def response_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.path.startswith(("/callback-requests", "/api/")):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        elif request.path == "/healthz":
            response.headers["X-Robots-Tag"] = "noindex"
        elif (response.status_code == 200 and base_url and
              (request.path == "/" or request.path[1:] in PUBLIC_PAGES)):
            response.headers.add("Link", f'<{base_url}{request.path}>; rel="canonical"')
        return response

    # @app.errorhandler(SQLAlchemyError)
    # def database_unavailable(_error):
    #     app.logger.error("Callback database unavailable on %s", request.endpoint)
    #     if request.endpoint == "submit_callback":
    #         return jsonify(saved=False), 503
    #     return "Xidmət müvəqqəti əlçatan deyil.", 503

    @app.errorhandler(SQLAlchemyError)
    def database_unavailable(error):
        print('---->>>>>>', app.config["DATABASE_URL"])
        print('---->>>>>>', app.config["PUBLIC_BASE_URL"])
        print('---->>>>>>', app.config["TELEGRAM_BOT_TOKEN"])
        print('---->>>>>>', production)
        app.logger.exception(
            "Database operation failed on endpoint %s",
            request.endpoint,
        )

        if request.endpoint == "submit_callback":
            return jsonify(saved=False), 503

        return "Xidmət müvəqqəti əlçatan deyil.", 503

    @app.get("/")
    def home():
        return send_from_directory(site_dir, "index.html")

    @app.get("/index.html")
    def home_alias():
        return redirect(url_for("home"), code=301)

    @app.get("/<path:filename>")
    def public_page(filename):
        if filename not in PUBLIC_PAGES:
            abort(404)
        return send_from_directory(site_dir, filename)

    @app.get("/sitemap.xml")
    def sitemap():
        if not base_url:
            return Response("Set PUBLIC_BASE_URL to the public HTTPS origin.\n",
                            status=503, mimetype="text/plain")
        root = ET.Element("urlset", xmlns=SITEMAP_NAMESPACE)
        for page in ("", *PUBLIC_PAGES):
            if not (site_dir / (page or "index.html")).is_file():
                continue
            ET.SubElement(ET.SubElement(root, "url"), "loc").text = f"{base_url}/{page}"
        return Response(ET.tostring(root, encoding="utf-8", xml_declaration=True),
                        mimetype="application/xml")

    @app.get("/robots.txt")
    def robots():
        rules = ["User-agent: *", "Allow: /", "Disallow: /api/",
                 "Disallow: /callback-requests", "Disallow: /healthz"]
        if base_url:
            rules += ["", f"Sitemap: {base_url}/sitemap.xml"]
        return Response("\n".join(rules) + "\n", mimetype="text/plain")

    @app.get("/<any(app.js,content.js,style.css):filename>")
    def public_code(filename):
        return send_from_directory(BASE_DIR / "site", filename)

    @app.get("/assets/<path:filename>")
    def public_asset(filename):
        return send_from_directory(BASE_DIR / "site" / "assets", filename)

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
        request.max_content_length = 1024
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(saved=False), 422
        service = payload.get("service")
        phone = normalize_phone(payload.get("phone"))
        if not isinstance(service, str) or service not in SERVICES or phone is None:
            return jsonify(saved=False), 422
        created = record_callback(engine, service, phone)
        if created:
            telegram_notify_us(
                token=app.config["TELEGRAM_BOT_TOKEN"],
                chat_id=app.config["TELEGRAM_CHAT_ID"],
                service=service,
                phone=phone,
                logger=app.logger,
            )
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
            query = select(callbacks).order_by(callbacks.c.id.desc()).limit(PAGE_SIZE + 1)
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

    return app


app = create_app()
def comm(a=[]):
	n = len(a)
	for i in range(n):
		j = i
		while j>0 and a[j] < a[j-1]:
			print('a[j]\t',a[j])
			print('a[j-1]\t',a[j-1])
			a[j],a[j-1] = a[j-1],a[j]
			print('a[j]\t',a[j])
			print('a[j-1]\t',a[j-1])
			j = j -1
	return a