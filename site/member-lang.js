"use strict";
const languages = ["az", "en", "ru", "tr", "de", "es"];
const phrases = `
Xidmətlər|Services|Услуги|Hizmetler|Leistungen|Servicios
Şəxsi kabinet|My account|Личный кабинет|Hesabım|Mein Konto|Mi cuenta
Daxil ol|Sign in|Войти|Giriş yap|Anmelden|Iniciar sesión
E-poçt|Email|Электронная почта|E-posta|E-Mail|Correo electrónico
Parol|Password|Пароль|Şifre|Passwort|Contraseña
Parolu unutmusunuz?|Forgot your password?|Забыли пароль?|Şifrenizi mi unuttunuz?|Passwort vergessen?|¿Olvidó su contraseña?
Qeydiyyat|Registration|Регистрация|Kayıt|Registrierung|Registro
Ad və soyad|Full name|Имя и фамилия|Ad soyad|Vor- und Nachname|Nombre y apellidos
Parol ən azı 10 simvol olmalıdır.|Use at least 10 characters.|Минимум 10 символов.|En az 10 karakter kullanın.|Mindestens 10 Zeichen verwenden.|Utilice al menos 10 caracteres.
Yeniliklərə abunə ol|Subscribe to updates|Подписаться на новости|Haberlere abone ol|Neuigkeiten abonnieren|Suscribirme a las novedades
Hesab yarat|Create account|Создать аккаунт|Hesap oluştur|Konto erstellen|Crear cuenta
Parolun bərpası|Password recovery|Восстановление пароля|Şifre kurtarma|Passwort zurücksetzen|Recuperar contraseña
Parolu yenilə|Set new password|Сохранить новый пароль|Yeni şifreyi kaydet|Neues Passwort speichern|Guardar nueva contraseña
Bərpa keçidini göndər|Send reset link|Отправить ссылку|Sıfırlama bağlantısı gönder|Link senden|Enviar enlace
Sifarişlərim|My orders|Мои заказы|Siparişlerim|Meine Aufträge|Mis pedidos
Hələ sifarişiniz yoxdur.|You have no orders yet.|У вас пока нет заказов.|Henüz siparişiniz yok.|Sie haben noch keine Aufträge.|Aún no tiene pedidos.
Yeni sifariş|New order|Новый заказ|Yeni sipariş|Neuer Auftrag|Nuevo pedido
Xidmətin növü|Service|Вид услуги|Hizmet türü|Leistung|Servicio
Telefon|Phone|Телефон|Telefon|Telefon|Teléfono
İş görüləcək ünvan|Service address|Адрес объекта|Hizmet adresi|Objektadresse|Dirección del inmueble
Sahə (m²)|Area (m²)|Площадь (м²)|Alan (m²)|Fläche (m²)|Superficie (m²)
Otaq sayı|Rooms|Количество комнат|Oda sayısı|Zimmerzahl|Número de habitaciones
Sifarişi göndər|Submit order|Отправить заказ|Sipariş ver|Auftrag senden|Enviar pedido
Hesab|Account|Аккаунт|Hesap|Konto|Cuenta
Seçimi yadda saxla|Save preference|Сохранить выбор|Tercihi kaydet|Auswahl speichern|Guardar preferencia
Çıxış|Sign out|Выйти|Çıkış|Abmelden|Cerrar sesión
Qiymət razılaşdırılır|Price pending agreement|Цена на согласовании|Fiyat belirlenecek|Preis nach Vereinbarung|Precio por acordar
Sifariş|Order|Заказ|Sipariş|Auftrag|Pedido
Sifariş tarixi|Order date|Дата заказа|Sipariş tarihi|Auftragsdatum|Fecha del pedido
Məbləğ|Amount|Сумма|Tutar|Betrag|Importe
Vəziyyət|Status|Статус|Durum|Status|Estado
Görülən işlər|Work history|История работ|İş geçmişi|Arbeitsverlauf|Historial de trabajos
Qəbul edilib|Received|Принят|Alındı|Eingegangen|Recibido
İcra olunur|In progress|В работе|Devam ediyor|In Bearbeitung|En curso
Tamamlanıb|Completed|Завершён|Tamamlandı|Abgeschlossen|Completado
Ləğv edilib|Cancelled|Отменён|İptal edildi|Storniert|Cancelado
Sifariş qeydə alındı.|Order received.|Заказ принят.|Sipariş alındı.|Auftrag eingegangen.|Pedido recibido.
Villa konsyerji|Villa concierge|Консьерж для виллы|Villa konsiyerji|Villa-Concierge|Conserjería para villas
Əmlaka nəzarət|Home watch|Присмотр за домом|Ev gözetimi|Hausbetreuung|Supervisión de viviendas
Qonaq konsyerji|Guest concierge|Консьерж для гостей|Misafir konsiyerji|Gästeservice|Conserjería para huéspedes
Evin təqdimata hazırlanması və dekorasiyası|Home staging and decoration|Подготовка и декор интерьера|Ev düzenleme ve dekorasyon|Immobilienpräsentation und Dekoration|Preparación y decoración de viviendas
Mənzil konsyerji|Apartment concierge|Консьерж для квартиры|Daire konsiyerji|Wohnungs-Concierge|Conserjería para apartamentos
Evin satışa hazırlanması|Preparation for sale|Подготовка к продаже|Satışa hazırlık|Verkaufsvorbereitung|Preparación para la venta
Evin kirayəyə hazırlanması|Preparation for rental|Подготовка к аренде|Kiralama için hazırlık|Vermietungsvorbereitung|Preparación para el alquiler
Evə dönüş|Homecoming|Возвращение домой|Eve dönüş|Heimkehr|Regreso a casa
Köçə hazır ev|Move-in preparation|Подготовка к переезду|Taşınmaya hazırlık|Einzugsvorbereitung|Preparación para la mudanza
`.trim().split("\n").map(line => line.split("|"));
const menu = document.querySelector("#lang");
const entries = new Map(phrases.map(row => [row[0], row]));
const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
const labels = [];
while (walker.nextNode()) {
  const node = walker.currentNode;
  const key = node.textContent.trim();
  if (!node.parentElement.closest('[translate="no"]') && entries.has(key)) labels.push([node, node.textContent, key]);
}
function applyLanguage(code) {
  const index = languages.indexOf(code);
  if (index < 0) return;
  for (const [node, original, key] of labels) node.textContent = original.replace(key, entries.get(key)[index]);
  menu.value = code;
  document.documentElement.lang = code;
}
try {applyLanguage(localStorage.getItem("mister-x-language") || "az");} catch {}
menu.addEventListener("change", () => {
  applyLanguage(menu.value);
  try {localStorage.setItem("mister-x-language", menu.value);} catch {}
});
