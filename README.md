# Mister X Estate · Flask v012

v010 saytının altı dildə ictimai səhifələri, doqquz xidmətin təsviri və qiymətləri, geri zəng forması və müştəri kabineti bir Flask tətbiqindədir.

## Kompüterdə açılış

Python 3.12 ilə layihənin qovluğunda işlədin.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Brauzerdə http://127.0.0.1:5000/account.html açın. Flask ilk açılışda çatışmayan cədvəlləri yaradır. Mövcud məlumatlar saxlanılır. Hesab səhifəsi Flask serveri üzərindən işləyir. Render-də xidmət növü Python Web Service olmalıdır. Windows PowerShell üçün aktivləşdirmə əmri `.venv\Scripts\Activate.ps1` olur. Lokal məlumatlar instance qovluğunda SQLite bazasına yazılır. Test üçün `python -m unittest discover -s tests -v` işlədin.

## Render

ZIP-i açın və daxilindəki app.py ilə render.yaml fayllarını eyni Git repozitoriyasının kökünə yerləşdirin. Render-də **New → Blueprint** vasitəsilə həmin repozitoriyanı seçin. DATABASE_URL üçün eyni regiondakı PostgreSQL bazasının daxili URL-ni, ADMIN_EMAIL və ADMIN_PASSWORD üçün iş hesabına aid ayrıca administrator girişini daxil edin. Administrator parolu minimum 16 simvoldur. Blueprint SECRET_KEY yaradır. İşləyən servisdə bu açarı sabit saxlayın.

Parol bərpası üçün PUBLIC_BASE_URL (saytın https ünvanı), SMTP_HOST, SMTP_PORT (STARTTLS, adətən 587), SMTP_FROM və provayder tələb edirsə SMTP_USER, SMTP_PASSWORD dəyişənlərini Render Environment bölməsinə yazın. Telegram bildirişləri üçün TELEGRAM_BOT_TOKEN və TELEGRAM_CHAT_ID daxil edin. Botla həmin çatda əvvəlcədən əlaqə qurulmalıdır. Müraciət öncə bazaya yazılır. Telegram çatdırılmasa belə, administrator onu paneldə görür. Çatda əvvəllər paylaşılmış giriş məlumatlarını yeniləyin və yeni dəyərləri yalnız serverdə saxlayın.

## İstifadə

- Müştəri xidmət səhifəsində “Şəxsi kabinetdən sifariş et” seçir. Qeydiyyatdan və ya girişdən sonra həmin xidmət sifariş formasında seçilmiş olur. Sifarişdə şəxsin adı, əlaqə e-poçtu və telefonu, ünvan, sahə və otaq sayı saxlanılır. Tarix server tərəfindən yazılır.
- /cabinet bütün şəxsi sifarişləri göstərir. /cabinet/orders/ID bir sifarişin məlumatlarını və iş tarixçəsini göstərir. Yeni sifarişin qiyməti razılaşdırılana qədər açıq qalır. Telefonla geri zəng müraciəti ayrıca saxlanılır.
- Sahibkar /callback-requests/login ünvanından daxil olub /staff/orders bölməsində sifarişi açır. Razılaşdırılmış AZN məbləğini, vəziyyəti və görülən işi yazır. Hər yeniləmə ayrıca tarixçə sətri yaradır. Məbləğ boş saxlanılarsa əvvəlki razılaşma qüvvədə qalır. Vaxtlar Bakı vaxtıdır.
- /account/recover vasitəsilə müştəri e-poçtuna 30 dəqiqəlik bərpa keçidi alır. Parol dəyişəndə əvvəlki sessiyalar və köhnə keçid etibarsız olur.
- Abunə seçimi istifadəçi hesabında saxlanır.

## Baza və əvvəlki məlumatlar

`flask --app app init-db` cədvəlləri yaradır. mx_members müştəri hesablarını, mx_orders sifariş anındakı müştəri və əmlak məlumatlarını, mx_order_history isə hər yeniləmədə vəziyyəti, məbləği və iş qeydini saxlayır. Sifariş müştəriyə, tarixçə sifarişə xarici açarla bağlıdır. callback_requests və mx_callback_details geri zəng formalarını saxlayır. Əvvəlki müstəqil giriş sistemindən hesabları və sifarişləri köçürmək üçün ayrıca məlumat ixracı və yoxlanmış hesab uyğunluğu lazımdır. Eyni telefon nömrəsinə görə köhnə müraciətlər avtomatik hesaba bağlanmır.

## v013
After order submission the customer returns directly to My Orders with a confirmation and the new order marked. Existing order detail links remain available. Run `python -m unittest discover -s tests -v` after installing requirements. Runtime tests could not be executed in the editing environment because Flask and SQLAlchemy were unavailable.
