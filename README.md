# Mister X Estate

Tam sayt və Python/Flask serveri. Saytın beş dili, xidmət kartları, şəkillər, portfel, əlaqə nömrəsi, geri zəng forması və Telegram düyməsi paketdədir.

- `site/` — HTML, CSS, JavaScript və şəkillər.
- `app.py` — Flask serveri, müraciətlərin qəbulu, verilənlər bazası və sahib girişi.
- `templates/` — sahibin giriş və müraciətlər səhifələri.
- `render.yaml` — Render Blueprint konfiqurasiyası.

## Kompüterdə sınaq

Python 3.12 və ya uyğun daha yeni Python 3 versiyası ilə terminalda ZIP-dən çıxardığınız qovluğu açın. Aşağıdakı nümunə macOS və Linux üçündür.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export ADMIN_EMAIL='sizin-epoct@example.com'
read -rsp 'Sahib parolu: ' ADMIN_PASSWORD
export ADMIN_PASSWORD
printf '\n'
flask --app app init-db
flask --app app run
```

Sayt `http://127.0.0.1:5000` ünvanındadır. Sahib girişi `http://127.0.0.1:5000/callback-requests` ünvanındadır. E-poçt və təyin etdiyiniz parolla daxil olun. Lokal müraciətlər `instance/mister-x.sqlite3` faylında saxlanır.

## Render-də yerləşdirmə

1. ZIP-i çıxarın və qovluğun **içindəki** faylları öz şəxsi GitHub repozitoriyanızın kökünə yükləyin. `render.yaml` repozitoriyanın kökündə olmalıdır.
2. Render-də PostgreSQL bazası yaradın və onun bağlantı ünvanını götürün. Render üzərində həm tətbiq, həm də baza eyni regiondadırsa, bazanın **Internal Database URL** dəyərindən istifadə edin.
3. Render Dashboard-da **New → Blueprint** seçin və repozitoriyanızı qoşun. Forma istəyəndə `DATABASE_URL` üçün bazanın bağlantı ünvanını, `ADMIN_EMAIL` üçün iş e-poçtunuzu, `ADMIN_PASSWORD` üçün ən azı 16 simvolluq yeni parolu yazın. `SECRET_KEY` Blueprint tərəfindən yaradılır.
4. Yayımdan sonra Render-in verdiyi sayt ünvanına `/callback-requests` əlavə edin. E-poçt və yeni parolunuzla daxil olun. Bu giriş həmin Flask saytına məxsusdur.
5. Bir sınaq müraciəti doldurub nömrənin siyahıya düşdüyünü və Telegram düyməsinin hazır mesajı açdığını yoxlayın.

Blueprint pulsuz veb xidməti seçir. Ayrı PostgreSQL bazasını planınıza uyğun seçirsiniz. Render-in pulsuz PostgreSQL bazası 30 gündən sonra başa çatır. Daimi müştəri müraciətləri üçün müddəti bitməyən PostgreSQL bazası istifadə edin.

### Render-də əl ilə qurmaq

**New → Web Service** vasitəsilə repozitoriyanı qoşun. Python runtime seçin. Quraşdırma və başlatma əmrləri:

```sh
pip install -r requirements.txt
flask --app app init-db && gunicorn --bind 0.0.0.0:$PORT --workers 2 --threads 2 app:app
```

Environment bölməsində `APP_ENV=production`, `TRUST_PROXY=1`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `DATABASE_URL` və minimum 32 simvolluq təsadüfi `SECRET_KEY` əlavə edin. Health check ünvanı `/healthz`-dir. Başlatma əmri cədvəlin olmadığını aşkar etdikdə onu yaradır. Həssas dəyərləri repozitoriyaya yerləşdirməyin.

## Alternativ platforma

Railway-də eyni repozitoriyanı və PostgreSQL bazasını bir layihəyə əlavə edin. Tətbiqə PostgreSQL xidmətinin `DATABASE_URL` dəyişənini bağlayın. Yuxarıdakı production dəyişənlərini və başlatma əmrini tətbiq xidmətinə əlavə edin, sonra ona domen yaradın.

## Müraciətlər və Telegram

Müştəri xidmət seçib nömrəsini daxil edəndə müraciət verilənlər bazasında saxlanır. Sonra Telegram düyməsi **+994 10 715 75 13** nömrəsi üçün hazır mesaj açır. Müştəri **Göndər** əməliyyatını Telegram-da edir. Paketin yeni bazası boş başlayır və canlı Cloudflare saytında saxlanan əvvəlki müraciətlər bu ZIP-ə daxil edilməyib.

## Rəsmi sənədlər

- [Flask-ı Render-də yayımlamaq](https://render.com/docs/deploy-flask)
- [Render Blueprint](https://render.com/docs/infrastructure-as-code)
- [Render pulsuz planının şərtləri](https://render.com/docs/free)
- [Railway-də PostgreSQL](https://docs.railway.com/databases/postgresql)
