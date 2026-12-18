# Mister X Estate Flask v12
Render build: `pip install -r requirements.txt`; start: `gunicorn app:app`.
Set SECRET_KEY, DATABASE_URL (Render PostgreSQL internal URL), TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID and PUBLIC_URL in Render environment. Rotate previously exposed credentials. Local development: `python app.py` (SQLite fallback).

Canonical URLs retain /services/<page>.html and top-level .html pages. Old /service/<index> URLs redirect. Static assets use Flask static URLs. Callback API accepts JSON with CSRF header, stores phone, service, area, work and arrival date, then attempts Telegram delivery. Failed delivery does not discard the request. No automatic retry. Telegram contact and Instagram links retain original values; live ownership and delivery not verified.

DatabaseAdapter and TelegramAdapter in adapters.py are the stable integration boundary; use AdapterFactory. Back up existing PostgreSQL before deployment. Startup adds missing optional columns for the original v11 schema; other incompatible schemas require manual migration. No user/callback foreign key is imposed because public callbacks are anonymous. Account uses local email/password authentication, not OpenAI sign-in; email verification and password reset are not implemented. Legacy worker scripts are archived and not served. Local database and Git metadata excluded for privacy.

Validation: Python compilation, JavaScript syntax and Jinja parsing; full runtime and live integrations not verified because dependencies cannot be installed in the offline environment.
