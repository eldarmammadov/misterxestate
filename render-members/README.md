# Render PostgreSQL üzvlük bağlantısı

Bu server Mister X Estate saytının təsdiqlənmiş girişindən sonra müştəri profilini və abunəliyi PostgreSQL-də saxlayır. E-poçt təsdiqi və parol bərpasını mövcud giriş provayderi həyata keçirir.

Render-də verilənlər bazası ilə eyni regionda Python Web Service yaradın. Root Directory olaraq `render-members`, Build Command olaraq `pip install -r requirements.txt`, Start Command olaraq `python app.py init && gunicorn --bind 0.0.0.0:$PORT app:app` təyin edin.

Render-in məxfi dəyişənlərində `DATABASE_URL` üçün bazanın daxili bağlantısını, `MEMBER_API_TOKEN` üçün ən azı 32 simvolluq təsadüfi gizli açarı daxil edin. PostgreSQL istifadəçisinə üzvlük cədvəlini yaratmaq və oxuyub yeniləmək səlahiyyəti lazımdır.

Mister X Estate Sites dəyişənlərində eyni açarı `MEMBER_API_TOKEN`, həmin Web Service-in HTTPS ünvanını isə `MEMBER_API_ORIGIN` kimi yazın və yeni konfiqurasiyanı yayımlayın. Sayt mövcud profilləri növbəti giriş zamanı köçürür. Müştəri yeni profilini saxladıqda PostgreSQL yazısını yoxlayın.
