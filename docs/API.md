# API özeti

Tüm `/api/me`, `/api/notifications` ve `/api/admin` uçları `Authorization: Bearer <JWT>` başlığı ister. JWT yalnızca sunucu doğrulamalı Telegram Mini App girişinden üretilir.

| Uç | İşlev |
|---|---|
| `POST /api/auth/login` | E-posta ve parola ile oturum açar |
| `POST /api/auth/register` | E-posta doğrulaması için web kaydı başlatır |
| `POST /api/auth/verify-registration` | E-posta kodunu doğrular ve web oturumu oluşturur |
| `POST /api/auth/telegram` | Telegram Mini App `initData` bilgisini doğrular ve oturum üretir |
| `GET /api/me` | Oturum sahibinin profilini getirir |
| `PATCH /api/me/profile` | Ad soyad, oyun içi ID ve yaş bilgisini günceller |
| `GET /api/me/sessions` | Aktif/geçmiş oturumları listeler |
| `POST /api/me/sessions/revoke-all` | Tüm oturumları sonlandırır |
| `GET /api/notifications` | Kullanıcının bildirimlerini getirir |
| `GET /api/support/tickets` | Kendi destek taleplerini; destek yetkilileri için gelen talepleri listeler |
| `POST /api/support/tickets` | Konu ve ilk mesajla yeni destek talebi oluşturur |
| `GET /api/support/tickets/{id}` | Talebin mesaj geçmişini getirir; yalnızca sahibi veya destek yetkilisi erişebilir |
| `POST /api/support/tickets/{id}/messages` | Talebe mesaj ekler; yetkili yanıtında kullanıcıya Telegram bildirimi gönderir |
| `PATCH /api/support/tickets/{id}` | Destek yetkilisi talep durumunu açık/yanıtlandı/kapalı olarak günceller |
| `POST /api/support/tickets/{id}/rating` | Kapalı talep için 1–5 puan ve isteğe bağlı yorum |
| `POST /api/support/tickets/{id}/attachments` | En fazla 10 MB dosya eki yükler |
| `GET /api/support/dashboard` | Destek merkezi SLA, öncelik ve performans özetini getirir |
| `GET|POST /api/support/canned` | Destek hazır yanıtlarını listeler veya oluşturur |
| `GET|POST /api/support/knowledge` | Bilgi bankasını arar veya yeni makale oluşturur |
| `GET|POST /api/support/automations` | Anahtar kelimeye göre otomatik kategori/öncelik/atama kurallarını yönetir |
| `POST /api/support/privacy` | Veriyi dışa aktarma veya silme talebi oluşturur |
| `GET /api/admin/dashboard` | Yetkili kullanıcı için canlı yönetim istatistiklerini getirir |
| `GET /api/admin/users?q=` | Yetkiye bağlı kullanıcı araması |
| `PATCH /api/admin/users/{id}/status` | İkinci onayla durum değiştirir |
| `GET /api/admin/logs` | Denetim kayıtlarını getirir |

Geliştirme ortamında etkileşimli OpenAPI sayfası: `/api/docs`.

Yetkili yanıtı Telegram botundan iletilebilmesi için `BOT_TOKEN` ayarlı olmalı ve kullanıcının botu daha önce başlatmış olması gerekir. Bildirim gönderilemezse yanıt yine destek geçmişine kaydedilir ve site yanıtında başarısızlık açıkça bildirilir.
