import os
import requests
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect, text
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(100))
    subscribed = db.Column(db.Boolean, default=False)
class Callback(db.Model):
    __tablename__ = 'callback_requests'
    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(64), nullable=False)
    service = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, server_default=db.func.now())
    telegram_sent = db.Column(db.Boolean, default=False)
    area = db.Column(db.Float)
    work = db.Column(db.Text)
    arrival_date = db.Column(db.String(10))
class DatabaseAdapter:
    def initialize(self, app):
        uri = os.getenv('DATABASE_URL') or 'sqlite:///local.db'
        if uri.startswith(('postgres://','postgresql://')):
            uri = 'postgresql+psycopg2://' + uri.split('://',1)[1]
        app.config.update(SQLALCHEMY_DATABASE_URI=uri, SQLALCHEMY_TRACK_MODIFICATIONS=False, SQLALCHEMY_ENGINE_OPTIONS={'pool_pre_ping':True})
        db.init_app(app)
        with app.app_context():
            db.create_all()
            # Additive migration for the original v11 schema; no destructive changes.
            with db.engine.begin() as conn:
                if conn.dialect.name == 'postgresql':
                    conn.execute(text('SELECT pg_advisory_xact_lock(739821)'))
                for table, columns in {'user':{'name':'VARCHAR(100)','subscribed':'BOOLEAN DEFAULT FALSE'},'callback_requests':{'area':'FLOAT','work':'TEXT','arrival_date':'VARCHAR(10)','telegram_sent':'BOOLEAN DEFAULT FALSE'}}.items():
                    existing = {c['name'] for c in inspect(conn).get_columns(table)}
                    for name, kind in columns.items():
                        if name not in existing:
                            conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN {name} {kind}'))
    def save_callback(self, **data):
        item = Callback(**data); db.session.add(item); self.commit(); return item
    def commit(self):
        try: db.session.commit()
        except Exception: db.session.rollback(); raise
    def mark_sent(self, item):
        item.telegram_sent = True; self.commit()
    def user(self, uid):
        return db.session.get(User, uid) if uid else None
    def authenticate(self, email, password, register=False, name=''):
        user = User.query.filter_by(email=email).first()
        if register:
            if user: return None
            user = User(email=email,password=generate_password_hash(password),name=name)
            db.session.add(user); self.commit(); return user
        return user if user and check_password_hash(user.password,password) else None
class TelegramAdapter:
    def __init__(self, token, chat): self.token, self.chat = token, chat
    def notify(self, data):
        if not self.token or not self.chat: return False
        message = 'Mister X Estate | Yeni müraciət\n' + '\n'.join(f'{k}: {v}' for k,v in data.items() if v is not None and v != '')
        try:
            r = requests.post(f'https://api.telegram.org/bot{self.token}/sendMessage',json={'chat_id':self.chat,'text':message[:4096]},timeout=(3,5))
            return r.ok and r.json().get('ok') is True
        except (requests.RequestException, ValueError): return False
class AdapterFactory:
    @staticmethod
    def database(app):
        adapter = DatabaseAdapter(); adapter.initialize(app); return adapter
    @staticmethod
    def notifier():
        return TelegramAdapter(os.getenv('TELEGRAM_BOT_TOKEN','').strip(),os.getenv('TELEGRAM_CHAT_ID','').strip())
