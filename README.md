# Mister X Estate

Tam sayt və Python/Flask serveri. Saytın altı dili, xidmət kartları, şəkillər, portfel, əlaqə nömrəsi, geri zəng forması və Telegram düyməsi paketdədir.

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
5. Aşağıdakı sitemap və bildiriş yoxlamalarını öz domeninizdə tamamlayın. Yalnız öz sınaq nömrənizlə müraciət yaradın.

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

## Google üçün sitemap

- `/sitemap.xml` yalnız 11 açıq səhifənin tam URL-lərini göstərir; sahib girişi, müraciətlər və API daxil edilmir. `/robots.txt` sitemap ünvanını göstərir.
- Xüsusi domen bağladıqda **PUBLIC_BASE_URL** dəyərini həmin HTTPS domeninə (sonunda yol olmadan) təyin edin. Render-də təyin edilməzsə, tətbiq **RENDER_EXTERNAL_URL** ünvanından istifadə edir. Lokal sınaq üçün HTTP localhost təyin edə bilərsiniz.
- [Google Search Console](https://search.google.com/search-console/) üzərindən domen mülkiyyətini təsdiqləyin və **Sitemaps** bölməsinə `sitemap.xml` göndərin. Sitemap Google-a səhifələri tapmağa kömək edir, indekslənməyə zəmanət vermir.

## Müraciətlər və Telegram

- Nömrə əvvəlcə verilənlər bazasına yazılır. Telegram-da problem olsa belə müraciət itməməlidir. Eyni xidmət və eyni nömrə üçün qısa müddətdə təkrarlanan müraciət əlavə bildiriş yaratmır.
- Bot istəmirsinizsə, heç bir Telegram sirri daxil etməyin. Müraciətlər yenə saxlanır və ayrıca Telegram əlaqə düyməsi işləyir. Hazır mesajı şəxs özü göndərir.
- Avtomatik bildiriş istəyirsinizsə, köhnə paketdə açıq qalmış bot tokenini əvvəlcə BotFather-da ləğv edin. Yeni tokeni yalnız hostinqin məxfi **TELEGRAM_BOT_TOKEN** parametrinə yazın, təyinatı **TELEGRAM_CHAT_ID** ilə göstərin. Bota həmin çata mesaj göndərmək icazəsi verin. Bu iki dəyəri koda, ZIP-ə və ya Git repozitoriyasına yazmayın.
- Avtomatik bildiriş daxil edilmiş telefon nömrəsini yalnız təyin etdiyiniz çata göndərir. Bunun üçün ümumi kanal və ya qrupu deyil, yalnız səlahiyyətli şəxslərin daxil olduğu çatı seçin.
- Bu paket yeni Flask bazası ilə başlayır. Mövcud ChatGPT Sites versiyasının Cloudflare D1 müraciətləri ZIP-ə daxil deyil və Flask bazasına avtomatik köçürülmür.

## Test

Quraşdırmadan sonra `python -m unittest discover -s tests -v` əmri sitemap, səhifələr, geri zəng və Telegram xəta ssenarilərini yoxlayır. Testlər Telegram-a real mesaj göndərmir.

## Rəsmi sənədlər

- [Flask-ı Render-də yayımlamaq](https://render.com/docs/deploy-flask)
- [Render Blueprint](https://render.com/docs/infrastructure-as-code)
- [Render pulsuz planının şərtləri](https://render.com/docs/free)
- [Railway-də PostgreSQL](https://docs.railway.com/databases/postgresql)
- [Google sitemap təlimatı](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)
- [Telegram Bot API](https://core.telegram.org/bots/api#sendmessage)
