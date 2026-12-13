# Yer6Bot — Telegram Botu ve Yönetim Platformu

## ZIP olarak indir

**[Yer6Bot-TAM.zip dosyasını indir](https://github.com/TaneRR25/yer6botkod/raw/refs/heads/main/frontend/Yer6Bot-TAM.zip)**

Yer6Bot; Telegram botu, Telegram Mini App kullanıcı paneli ve rol tabanlı yönetim merkezini aynı veritabanında birleştiren çalışır bir başlangıç sürümüdür. Arayüz tamamen Türkçedir ve istatistikler yalnızca gerçek veritabanı kayıtlarından üretilir.

Siteye normal tarayıcıdan e-posta/parola ile giriş yapılabilir. Yeni kayıtlar e-posta doğrulaması gerektirir; ilk kurucu hesabı `.env` içindeki `FOUNDER_EMAIL` ve `FOUNDER_PASSWORD` ayarlarından oluşturulur. Parola veritabanında PBKDF2 hash olarak saklanır; gerçek parolayı `.env` dosyasına yazın ve bu dosyayı paylaşmayın.

## Bu sürümde çalışanlar

- `/start`: Yeni kullanıcıyı kayda yönlendirir, kayıtlı kullanıcıyı Telegram ID ile tanır.
- Ad soyad, oyun içi ID, yaş ve e-posta için adım adım kayıt akışı.
- Altı haneli, hashlenmiş, süreli; deneme ve yeniden-gönderim limitli e-posta doğrulama.
- Kullanıcı numarası (`YB-000001` biçimi), tekil e-posta kontrolü ve kalıcı hesaplar.
- Telegram Mini App `initData` imzasının sunucu tarafında doğrulanması ve JWT oturumu.
- Profil, bildirim ve oturum yönetimi için kullanıcı paneli.
- Kullanıcıların destek talebi açabildiği, talep geçmişini görebildiği destek merkezi; yetkili yanıtları bilet numarası ve mesajla Telegram botundan kullanıcıya bildirilir.
- Kategori, öncelik, SLA süresi, atama, bekleme/kapama durumları, dosya ekleri, puanlama, bilgi bankası, hazır yanıtlar, otomasyon kuralları, dış webhook bildirimleri ve KVKK veri taleplerini içeren operasyonel destek merkezi.
- Rol/izin kontrolü, canlı kullanıcı istatistikleri, kullanıcı arama ve denetim kayıtları için yönetim API'si.
- `/aadmin` erişim kontrolü. Kullanıcı adı tek başına yetki vermez; sayısal Telegram ID ve veritabanındaki rol gerekir.
- Kurucu hesabının (sayısal ID ile) korunması; diğer yöneticiler bu hesabı engelleyemez veya düşüremez.

## Önce ayarlanacaklar

1. Telegram'da [@BotFather](https://t.me/BotFather) ile bot oluştur ve tokeni al.
2. Telegram sayısal ID'ni öğren (örneğin [@userinfobot](https://t.me/userinfobot) ile) ve `FOUNDER_TELEGRAM_ID` alanına yaz. Kullanıcı adı güvenlik kontrolü için kullanılmaz.
3. SMTP sağlayıcından gönderim bilgilerini al. E-posta doğrulama özelliğinin gerçekten çalışması için bunlar zorunludur.
4. Alan adına HTTPS kur. Telegram Mini App için HTTPS adresi gerekir.

## Visual Studio Code ile çalıştırma — en kolay yol

1. ZIP dosyasını çıkar ve içindeki `yer6bot` klasörünü Visual Studio Code ile aç: **File → Open Folder**.
2. Sol tarafta görünen `KURULUM.bat` dosyasına çift tıkla. İlk seferde Python paketlerini yükler ve `.env` ayar dosyasını açar.
3. Açılan `.env` dosyasında kurucu site girişi için `FOUNDER_EMAIL` ve `FOUNDER_PASSWORD`, oturum imzalama için `JWT_SECRET` alanlarını ayarlayıp kaydet. Telegram botu için `BOT_TOKEN`; Telegram kurucu hesabını bağlamak için `FOUNDER_TELEGRAM_ID`; web kayıtlarını e-postayla doğrulamak için SMTP alanlarını gir.
4. Visual Studio Code'da sol menüden **Run and Debug** bölümünü aç. Üstteki seçimden **Yer6Bot: Site + Bot** seçeneğini seçip `F5` tuşuna bas.

Sadece site görünümünü açmak için `BASLAT-SITE.bat` dosyasına çift tıkla. Botu da çalıştırmak için `BASLAT-TUMU.bat` dosyasına çift tıkla. Bu dosyalar gerekli kurulum veya eksik ayar varsa anlaşılır hata mesajı gösterir.

## Windows'ta terminal ile başlatma

PowerShell'i bu proje klasöründe açıp sırayla çalıştır:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

`.env` içinde `FOUNDER_EMAIL`, `FOUNDER_PASSWORD` ve `JWT_SECRET` değerlerini ayarla. Telegram botu için `BOT_TOKEN`; Telegram kurucu hesabını bağlamak için `FOUNDER_TELEGRAM_ID`; e-posta doğrulaması için SMTP değerlerini gir. Güçlü bir JWT anahtarı üretmek için:

```powershell
py -c "import secrets; print(secrets.token_urlsafe(48))"
```

İki ayrı PowerShell penceresinde çalıştır:

```powershell
$env:PYTHONPATH="backend"; uvicorn app.main:app --reload --port 8000
```

```powershell
$env:PYTHONPATH="backend"; py -m bot.main
```

Site yerelde `http://localhost:8000`, API kontrolü `http://localhost:8000/health` adresindedir. Telegram Mini App canlıda HTTPS ister; yerel testte geçici bir HTTPS tüneli kullanıp `WEB_APP_URL` değerini tünel adresiyle güncelle.

## Docker ile çalıştırma

`.env` dosyasını doldurup aşağıdaki komutu çalıştır:

```bash
docker compose up --build -d
```

Canlıya çıkmadan önce `DATABASE_URL` değerini PostgreSQL bağlantısına, `WEB_APP_URL` ve `WEB_ORIGINS` değerlerini HTTPS alan adına değiştir. Docker yapılandırmasındaki PostgreSQL yalnızca başlangıç altyapısıdır; düzenli, şifreli ve harici yedekleme ayrıca yapılmalıdır.

Sistemi sunucuda sürekli açık tutmak için Docker Compose servislerini `docker compose up --build -d` ile başlatın. API sitesi ve Telegram botu ayrı servis olarak çalışır; kapatılmadığı sürece otomatik yeniden başlatma etkindir. Destek yanıtlarının Telegram'dan iletilmesi için kullanıcının botta `/start` komutunu daha önce çalıştırmış olması gerekir.

## Güvenlik notu

- `.env` dosyasını GitHub'a veya Telegram'a gönderme.
- Bot tokeni, SMTP parolası, doğrulama kodu ve JWT anahtarı denetim kayıtlarına yazılmaz.
- Yönetim API'sinin arkasında sadece HTTPS çalıştır; reverse proxy üzerinden istek sınırı ve yedekleme politikası uygula.
- BotFather'da Mini App alan adını canlı HTTPS adresinle eşleştir.

Detaylı kurulum: [`docs/INSTALLATION.md`](docs/INSTALLATION.md). API özeti: [`docs/API.md`](docs/API.md).
