import os, re, math
from datetime import date, datetime, timezone
from xml.sax.saxutils import escape
from flask import Flask, render_template, request, redirect, session, flash, url_for, abort, jsonify
from flask_wtf.csrf import CSRFProtect
from adapters import AdapterFactory
from translations import LANG
app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY') or os.urandom(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=bool(os.getenv('RENDER')), MAX_CONTENT_LENGTH=32768)
CSRFProtect(app)
store = AdapterFactory.database(app)
notifier = AdapterFactory.notifier()
PAGES = ('services','properties','portfolio','about','contact')
SERVICES = ('villa','watch','rental','decoration','sale-preparation','rent-preparation','homecoming','move-in','apartment')
KEYS = ('villa','watch','guest_concierge','decoration','sale_preparation','rent_preparation','homecoming','move_in','apartment')
@app.context_processor
def context():
    lang = session.get('lang','az'); return dict(t=LANG[lang],lang=lang,languages=LANG)
@app.get('/language/<lang>')
def language(lang):
    if lang in LANG: session['lang']=lang
    return redirect(url_for('home'))
@app.get('/')
def home(): return render_template('index.html')
@app.get('/index.html')
def old_home(): return redirect(url_for('home'),301)
@app.get('/<page>.html')
def public_page(page):
    if page == 'account': return redirect(url_for('account',mode='login'))
    if page not in PAGES: abort(404)
    return render_template(page+'.html')
@app.get('/services/<page>.html')
def page_jumper(page):
    if page == 'real-estate': return redirect(url_for('public_page',page='properties'),301)
    if page not in SERVICES: abort(404)
    return render_template('services/'+page+'.html')
@app.get('/service/<int:i>')
def service(i):
    if i >= len(SERVICES): abort(404)
    return redirect(url_for('page_jumper',page=SERVICES[i]),301)
@app.post('/callback')
@app.post('/api/callback-requests')
def callback():
    data = request.get_json(silent=True) if request.is_json else request.form
    if not hasattr(data,'get'): return jsonify(saved=False),422
    phone = str(data.get('phone','')).strip(); service = data.get('service','')
    try:
        if not re.fullmatch(r'[+0-9 ()-]{5,32}',phone) or len(re.sub(r'\D','',phone))<5 or service not in KEYS: raise ValueError()
        area = float(data['area']) if data.get('area') not in (None,'') else None
        if area is not None and (not math.isfinite(area) or not 0<area<=1000000): raise ValueError()
        work = str(data.get('work') or '')[:2000]; arrival = data.get('arrivalDate') or data.get('arrival_date') or None
        if arrival: date.fromisoformat(arrival)
    except (ValueError,TypeError): return jsonify(saved=False),422
    payload = dict(phone=phone,service=service,area=area,work=work,arrival_date=arrival, created_at=datetime.now(timezone.utc))
    try: item=store.save_callback(**payload)
    except Exception:
        app.logger.exception('Callback database unavailable'); return jsonify(saved=False),503
    sent=notifier.notify(payload)
    if sent:
        try: store.mark_sent(item)
        except Exception: app.logger.exception('Notification status update failed')
    else: app.logger.warning('Telegram notification not delivered')
    if request.is_json: return jsonify(saved=True,telegram_sent=sent),201
    flash('saved'); return redirect(url_for('home'))
@app.route('/account/<mode>',methods=['GET','POST'])
def account(mode):
    if mode not in ('login','register'): abort(404)
    if request.method=='POST':
        email=request.form.get('email','').strip().lower(); password=request.form.get('password',''); name=request.form.get('name','').strip()[:100]
        if re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) and len(email)<=254 and 8<=len(password)<=128:
            try:
                user=store.authenticate(email,password,mode=='register',name)
                if user:
                    session.clear(); session['uid']=user.id; return redirect(url_for('account',mode='login'))
            except Exception: app.logger.exception('Account operation failed')
        flash('invalid')
    return render_template('account.html',mode=mode,user=store.user(session.get('uid')))
@app.post('/profile')
def profile():
    user=store.user(session.get('uid'))
    if not user: abort(401)
    name=request.form.get('name','').strip()
    if not 1<=len(name)<=100: abort(400)
    user.name=name; user.subscribed='subscribed' in request.form; store.commit(); return redirect(url_for('account',mode='login'))
@app.post('/logout')
def logout(): session.clear(); return redirect(url_for('home'))

@app.get('/robots.txt')
def robots():
    content = (
        'User-agent: *\n'
        'Allow: /\n'
        'Disallow: /account\n'
        'Disallow: /api/\n'
        'Disallow: /language/\n'
        f'Sitemap: {PUBLIC_BASE_URL}/sitemap.xml\n'
    )

    return content, 200, {
        'Content-Type': 'text/plain; charset=utf-8',
        'Cache-Control': 'public, max-age=3600'
    }


@app.get('/sitemap.xml')
def sitemap():
    # Only public pages that should be discoverable by search engines.
    paths = [
        url_for('home'),
        *[
            url_for('public_page', page=page)
            for page in PAGES
        ],
        *[
            url_for('page_jumper', page=page)
            for page in SERVICES
        ]
    ]

    # Remove duplicates while preserving order.
    paths = list(dict.fromkeys(paths))

    urls = ''.join(
        f'<url><loc>{escape(PUBLIC_BASE_URL + path)}</loc></url>'
        for path in paths
    )

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f'{urls}'
        '</urlset>'
    )

    return xml, 200, {
        'Content-Type': 'application/xml; charset=utf-8',
        'Cache-Control': 'public, max-age=3600'
    }
if __name__=='__main__': app.run()
