import os, requests
from flask import Flask,render_template,request,redirect,session,flash,url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash,check_password_hash
from flask_wtf.csrf import CSRFProtect
from translations import LANG
app=Flask(__name__)
app.secret_key=os.environ.get('SECRET_KEY') or os.urandom(32)
uri=os.environ.get('DATABASE_URL','sqlite:///local.db').replace('postgres://','postgresql://',1)
app.config.update(SQLALCHEMY_DATABASE_URI=uri,SQLALCHEMY_TRACK_MODIFICATIONS=False,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=bool(os.environ.get('RENDER')))
db=SQLAlchemy(app); CSRFProtect(app)
class User(db.Model):
 id=db.Column(db.Integer,primary_key=True); email=db.Column(db.String(254),unique=True,nullable=False); password=db.Column(db.String(255),nullable=False)
class Callback(db.Model):
 __tablename__='callback_requests'
 id=db.Column(db.Integer,primary_key=True); phone=db.Column(db.String(64),nullable=False); service=db.Column(db.String(100)); created_at=db.Column(db.DateTime,server_default=db.func.now()); telegram_sent=db.Column(db.Boolean,default=False)
@app.context_processor
def context():
 lang=session.get('lang','az'); return dict(t=LANG[lang],lang=lang,languages=LANG)
@app.get('/language/<lang>')
def language(lang):
 if lang in LANG: session['lang']=lang
 return redirect('/')
@app.get('/')
def home(): return render_template('index.html',service=None)
@app.get('/service/<int:i>')
def service(i):
 if not 0<=i<6: return '',404
 return render_template('index.html',service=i)
@app.post('/callback')
def callback():
 phone=request.form.get('phone','').strip(); service=request.form.get('service','')[:100]
 if not 5<=len(phone)<=64: flash('invalid'); return redirect('/')
 item=Callback(phone=phone,service=service)
 try: db.session.add(item); db.session.commit()
 except Exception: db.session.rollback(); app.logger.exception('Callback database unavailable'); flash('error'); return redirect('/')
 token=os.getenv('TELEGRAM_BOT_TOKEN'); chat=os.getenv('TELEGRAM_CHAT_ID')
 if token and chat:
  try:
   r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':f'Mister X Estate\n{service}\n{phone}'},timeout=8); r.raise_for_status(); item.telegram_sent=bool(r.json().get('ok')); db.session.commit()
  except Exception: db.session.rollback(); app.logger.warning('Telegram notification failed')
 flash('saved'); return redirect('/')
@app.route('/account/<mode>',methods=['GET','POST'])
def account(mode):
 if mode not in ('login','register'): return '',404
 if request.method=='POST':
  email=request.form.get('email','').strip().lower(); password=request.form.get('password',''); user=User.query.filter_by(email=email).first()
  if mode=='register' and not user and '@' in email and len(email)<=254 and 8<=len(password)<=128:
   try: user=User(email=email,password=generate_password_hash(password)); db.session.add(user); db.session.commit(); session['uid']=user.id; return redirect('/')
   except Exception: db.session.rollback()
  if mode=='login' and user and check_password_hash(user.password,password): session['uid']=user.id; return redirect('/')
  flash('invalid')
 return render_template('account.html',mode=mode)
@app.post('/logout')
def logout(): session.pop('uid',None); return redirect('/')
@app.get('/robots.txt')
def robots(): return 'User-agent: *\nAllow: /\nSitemap: '+os.getenv('PUBLIC_URL','https://misterxestate.com').rstrip('/')+'/sitemap.xml\n',200,{'Content-Type':'text/plain'}
@app.get('/sitemap.xml')
def sitemap():
 base=os.getenv('PUBLIC_URL','https://misterxestate.com').rstrip('/'); return '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(f'<url><loc>{base}{p}</loc></url>' for p in ['/']+[f'/service/{i}' for i in range(6)])+'</urlset>',200,{'Content-Type':'application/xml'}

@app.get('/services/<page>.html')
def page_jumper(page):
 return render_template(f'services/{page}.html')

with app.app_context(): db.create_all()
if __name__=='__main__': app.run()
