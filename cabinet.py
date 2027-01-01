import hashlib
import os
import re
import smtplib
import ssl
import time
from datetime import datetime
from decimal import Decimal, InvalidOperation
from email.message import EmailMessage
from zoneinfo import ZoneInfo

from flask import abort, flash, redirect, render_template, request, session, url_for
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy import (Boolean, Column, ForeignKey, Integer, MetaData, Numeric, String,
                        Table, delete, insert, select, update)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from werkzeug.security import check_password_hash, generate_password_hash

schema = MetaData()
members = Table("mx_members", schema,
    Column("id", Integer, primary_key=True), Column("email", String(254), unique=True, nullable=False),
    Column("name", String(120), nullable=False), Column("password", String(255), nullable=False),
    Column("version", Integer, nullable=False, default=1), Column("subscribed", Boolean, nullable=False))
orders = Table("mx_orders", schema,
    Column("id", Integer, primary_key=True), Column("member_id", ForeignKey("mx_members.id"), nullable=False, index=True),
    Column("created", Integer, nullable=False), Column("service", String(32), nullable=False),
    Column("amount", Numeric(12, 2)), Column("name", String(120), nullable=False),
    Column("phone", String(16), nullable=False), Column("email", String(254), nullable=False),
    Column("address", String(300), nullable=False), Column("area", Numeric(10, 2), nullable=False),
    Column("rooms", Integer, nullable=False), Column("status", String(32), nullable=False))
history = Table("mx_order_history", schema,
    Column("id", Integer, primary_key=True), Column("order_id", ForeignKey("mx_orders.id"), nullable=False, index=True),
    Column("created", Integer, nullable=False), Column("note", String(1200), nullable=False),
    Column("status", String(32), nullable=False), Column("amount", Numeric(12, 2)))
attempts = Table("mx_auth_attempts", schema, Column("key", String(64), primary_key=True),
                 Column("bucket", Integer, nullable=False), Column("count", Integer, nullable=False))
STATES = ("Qəbul edilib", "İcra olunur", "Tamamlanıb", "Ləğv edilib")
BAKU = ZoneInfo("Asia/Baku")

def value(field, limit):
    result = request.form.get(field, "").strip()
    if not result or len(result) > limit:
        abort(422, description="Xanaları yoxlayın.")
    return result

def email_value():
    email = value("email", 254).lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        abort(422, description="E-poçt ünvanını yoxlayın.")
    return email

def decimal_value(field, maximum):
    try:
        number = Decimal(value(field, 20))
        if number.is_finite() and 0 <= number <= maximum and number == number.quantize(Decimal(".01")):
            return number
    except InvalidOperation:
        pass
    abort(422, description="Rəqəmi yoxlayın.")

def new_password():
    pwd = request.form.get("password", "")
    if not 10 <= len(pwd) <= 128:
        abort(422, description="Parol 10–128 simvoldan ibarət olmalıdır.")
    return generate_password_hash(pwd)

def send_reset(email, link):
    message = EmailMessage()
    message["From"] = os.environ["SMTP_FROM"]
    message["To"] = email
    message["Subject"] = "Mister X Estate · Parolun bərpası"
    message.set_content("Parolunuzu yeniləmək üçün 30 dəqiqə ərzində bu keçidi açın.\n" + link)
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=8) as server:
        server.starttls(context=ssl.create_default_context())
        if os.getenv("SMTP_USER"):
            server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        server.send_message(message)

def install(app, engine, metadata, services, normalize_phone, csrf, valid_csrf):
    for table in schema.sorted_tables:
        if table.name not in metadata.tables:
            table.to_metadata(metadata)
    tokens = URLSafeTimedSerializer(app.secret_key, salt="member-password-v1")
    app.jinja_env.filters["baku"] = lambda stamp: datetime.fromtimestamp(stamp, BAKU).strftime("%d.%m.%Y %H:%M")

    def member():
        if session.get("uid") is None:
            return None
        with engine.connect() as conn:
            return conn.execute(select(members).where(members.c.id == session.get("uid"),
                members.c.version == session.get("version"))).mappings().first()

    def sign_in(row):
        selected = session.get("selected")
        session.clear()
        session.update(uid=row["id"], version=row["version"], selected=selected)
        session.permanent = True
        return redirect(url_for("cabinet"))

    @app.before_request
    def protect_forms():
        if request.endpoint in {"access", "recover", "reset", "cabinet", "subscription", "member_logout", "staff_update", "owner_login"} and request.method == "POST":
            if not valid_csrf():
                abort(403)
            if request.endpoint in {"access", "recover", "reset", "owner_login"}:
                bucket = int(time.time()) // 900
                key = hashlib.sha256(f"{request.remote_addr}:{request.endpoint}:{bucket}".encode()).hexdigest()
                stmt = (pg_insert if engine.dialect.name == "postgresql" else sqlite_insert)(attempts)
                with engine.begin() as conn:
                    conn.execute(delete(attempts).where(attempts.c.bucket < bucket))
                    count = conn.scalar(stmt.values(key=key, bucket=bucket, count=1).on_conflict_do_update(
                        index_elements=[attempts.c.key], set_={"count": attempts.c.count + 1}).returning(attempts.c.count))
                if count > 30:
                    abort(429)

    @app.after_request
    def private_pages(response):
        if request.endpoint in {"access","cabinet","subscription","order_detail","staff_list","staff_update","reset","recover","member_logout"}:
            response.headers.update({"Cache-Control":"no-store","Referrer-Policy":"no-referrer"})
        return response

    @app.route("/account", methods=["GET", "POST"], strict_slashes=False)
    @app.route("/account.html", methods=["GET", "POST"])
    def access():
        if request.args.get("service") in services:
            session["selected"] = request.args["service"]
        if member():
            return redirect(url_for("cabinet"))
        if request.method == "POST":
            email = email_value()
            if request.form.get("mode") == "register":
                try:
                    with engine.begin() as conn:
                        row = conn.execute(insert(members).values(name=value("name", 120), email=email,
                            password=new_password(), subscribed="subscribed" in request.form).returning(members)).mappings().one()
                    return sign_in(row)
                except IntegrityError:
                    flash("Bu e-poçt ünvanı üçün giriş və ya parol bərpasından istifadə edin.")
            else:
                with engine.connect() as conn:
                    row = conn.execute(select(members).where(members.c.email == email)).mappings().first()
                if row and check_password_hash(row.password, request.form.get("password", "")):
                    return sign_in(row)
                flash("E-poçt ünvanını və parolu yoxlayın.")
        return render_template("account.html", csrf=csrf())

    @app.route("/account/recover", methods=["GET","POST"])
    def recover():
        if request.method == "POST":
            email = email_value()
            base = app.config.get("PUBLIC_BASE_URL") or os.getenv("PUBLIC_BASE_URL", "")
            sender = app.config.get("SEND_RESET")
            if not base.startswith("https://") or not (sender or (os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM"))):
                abort(503, description="Parol bərpası üçün e-poçt xidməti qoşulmalıdır.")
            with engine.connect() as conn:
                row = conn.execute(select(members).where(members.c.email == email)).mappings().first()
            if row:
                token = tokens.dumps([row.id, row.version])
                try:
                    (sender or send_reset)(email, base.rstrip("/") + url_for("reset", token=token))
                except (OSError, KeyError):
                    abort(503, description="E-poçt xidməti müvəqqəti əlçatan deyil.")
            flash("Hesabınız varsa, bərpa keçidi e-poçtunuza göndərildi.")
            return redirect(url_for("access"))
        return render_template("recovery.html", csrf=csrf(), changing=False)

    @app.route("/account/reset/<token>", methods=["GET","POST"])
    def reset(token):
        try:
            uid, version = tokens.loads(token, max_age=1800)
        except BadSignature:
            abort(400)
        condition = (members.c.id == uid) & (members.c.version == version)
        with engine.begin() as conn:
            if not conn.scalar(select(members.c.id).where(condition)):
                abort(400)
            if request.method == "POST":
                if conn.execute(update(members).where(condition).values(password=new_password(), version=version+1)).rowcount != 1:
                    abort(400)
                session.clear()
                return redirect(url_for("access"))
        return render_template("recovery.html", csrf=csrf(), changing=True)

    @app.post("/account/logout")
    def member_logout():
        session.clear()
        return redirect(url_for("access"))

    @app.post("/account/subscription")
    def subscription():
        user = member()
        if not user:
            abort(401)
        with engine.begin() as conn:
            changes = {"subscribed": "subscribed" in request.form}
            if "name" in request.form:
                changes["name"] = value("name",120)
            conn.execute(update(members).where(members.c.id == user.id).values(**changes))
        return redirect(url_for("cabinet"))

    @app.route("/cabinet", methods=["GET","POST"])
    def cabinet():
        user = member()
        if not user:
            return redirect(url_for("access"))
        if request.method == "POST":
            service = value("service",32)
            phone = normalize_phone(request.form.get("phone"))
            area = decimal_value("area", 1000000)
            rooms = request.form.get("rooms", type=int)
            if service not in services or not phone or not area or not rooms or not 1 <= rooms <= 1000:
                abort(422, description="Xidmət, telefon, sahə və otaq sayını yoxlayın.")
            now = int(time.time())
            with engine.begin() as conn:
                oid = conn.scalar(insert(orders).values(member_id=user.id, created=now, service=service,
                    name=value("name",120), email=email_value(), phone=phone, area=area, rooms=rooms,
                    address=value("address",300), status=STATES[0]).returning(orders.c.id))
                conn.execute(insert(history).values(order_id=oid, created=now, status=STATES[0], note="Sifariş qeydə alındı."))
            session.pop("selected",None)
            flash("Sifariş uğurla qeydə alındı.")
            return redirect(url_for("cabinet", created=oid) + "#orders")
        with engine.connect() as conn:
            rows = conn.execute(select(orders).where(orders.c.member_id == user.id).order_by(orders.c.id.desc())).mappings().all()
        return render_template("cabinet.html", user=user, rows=rows, services=services, csrf=csrf(), created=request.args.get("created", type=int))

    @app.get("/cabinet/orders/<int:oid>")
    def order_detail(oid):
        user = member()
        if not user:
            return redirect(url_for("access"))
        with engine.connect() as conn:
            row = conn.execute(select(orders).where(orders.c.id == oid, orders.c.member_id == user.id)).mappings().first()
            if row is None:
                abort(404)
            events = conn.execute(select(history).where(history.c.order_id == oid).order_by(history.c.id.desc())).mappings().all()
        return render_template("order.html", row=row, events=events, services=services)

    @app.get("/staff/orders")
    def staff_list():
        if not session.get("owner"):
            return redirect(url_for("owner_login"))
        with engine.connect() as conn:
            rows = conn.execute(select(orders).order_by(orders.c.id.desc())).mappings().all()
        return render_template("staff.html", rows=rows, services=services, states=STATES, csrf=csrf())

    @app.post("/staff/orders/<int:oid>")
    def staff_update(oid):
        if not session.get("owner"):
            abort(403)
        status = value("status",32)
        if status not in STATES:
            abort(422)
        changes = {"status":status}
        if request.form.get("amount","").strip():
            changes["amount"] = decimal_value("amount",9999999999)
        with engine.begin() as conn:
            row = conn.execute(update(orders).where(orders.c.id == oid).values(**changes).returning(orders.c.id, orders.c.amount)).first()
            if not row:
                abort(404)
            conn.execute(insert(history).values(order_id=oid, created=int(time.time()), note=value("note",1200),
                                               status=status, amount=row.amount))
        return redirect(url_for("staff_list"))
