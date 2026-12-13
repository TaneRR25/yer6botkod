# Kurulum ve canlıya alma

## Gerekli değerler

| Değişken | Ne için kullanılır |
|---|---|
| `FOUNDER_EMAIL` | İlk kurucu web hesabının e-posta adresi |
| `FOUNDER_PASSWORD` | İlk kurucu web hesabı parolası (en az 12 karakter; veritabanına hashlenerek yazılır) |
| `BOT_TOKEN` | BotFather'ın verdiği gizli bot tokeni |
| `FOUNDER_TELEGRAM_ID` | Kurucunun değişmeyen sayısal Telegram kimliği |
| `FOUNDER_EMAIL` | Yalnızca kurucu hesabına bağlanabilecek e-posta |
| `JWT_SECRET` | Mini App oturumlarını imzalamak için uzun rastgele anahtar |
| `WEB_APP_URL` | Telegram düğmelerinin açacağı HTTPS site adresi |
| SMTP değişkenleri | Hesap doğrulama e-postalarının gerçek gönderimi |

İlk açılışta API, `FOUNDER_EMAIL` ve geçerli `FOUNDER_PASSWORD` ayarlıysa kurucu hesabını otomatik oluşturur. `JWT_SECRET` de giriş öncesi mutlaka gerçek ve rastgele bir değer olmalıdır. Bu değerleri `.env` içine girin; `.env` dosyasını depoya eklemeyin veya paylaşmayın. Kayıt ekranındaki yeni hesaplar ancak SMTP ayarları çalışıyorsa e-posta doğrulama kodu alabilir.

## İlk kurucu hesabı

Kurucu için kullanıcı adı değil, `FOUNDER_TELEGRAM_ID` kontrol edilir. Kurucu Telegram'da `/start` ile kayıt akışını tamamladığında, sistem aynı sayısal kimliği ve `FOUNDER_EMAIL` değerini kontrol eder; koşullar sağlanırsa rolü otomatik `Kurucu` olur.

## Telegram Mini App ayarı

1. Sunucuyu alan adına HTTPS ile yayına al.
2. `.env` içindeki `WEB_APP_URL` ve `WEB_ORIGINS` değerlerini bu alan adıyla güncelle.
3. BotFather'da botun menü/uygulama URL'sini aynı adres olarak tanımla.
4. Botu yeniden başlat.

Web paneli yalnızca Telegram'ın imzaladığı `initData` bilgisini backendde doğrulayarak oturum açar. Bu kontrolü kapatacak test girişleri üretime eklemeyin.

## Veritabanı ve migration

Yerel ilk başlangıçta API eksik tabloları oluşturur. Canlı sistemde sürüm güncellemeleri Alembic ile yönetilmelidir:

```bash
export PYTHONPATH=backend
alembic -c alembic.ini revision --autogenerate -m "açıklama"
alembic -c alembic.ini upgrade head
```

SQLite geliştirme için uygundur. Canlı ortamda PostgreSQL kullanın. Günlük veritabanı yedeklerini şifreli ve erişimi sınırlı bir depoda tutun.
