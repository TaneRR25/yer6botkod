(() => {
  const app = document.querySelector('#app');
  const nav = document.querySelector('#main-nav');
  let token = sessionStorage.getItem('yer6_access_token') || '';
  let currentUser = null;
  let currentView = location.hash.slice(1) || 'home';

  const esc = (value = '') => String(value).replace(/[&<>'"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
  const date = (value) => value ? new Intl.DateTimeFormat('tr-TR', {dateStyle:'medium', timeStyle:'short'}).format(new Date(value)) : '—';
  const roleName = (role) => ({founder:'Kurucu',super_admin:'Süper Yönetici',admin:'Yönetici',moderator:'Moderatör',support:'Destek Yetkilisi',email_manager:'E-posta Yetkilisi',analyst:'Analiz Yetkilisi',user:'Kullanıcı'})[role] || role;
  const stateName = (state) => ({active:'Aktif',suspended:'Askıda',blocked:'Engelli'})[state] || state;
  const isAdmin = () => ['founder','super_admin','admin','moderator','analyst'].includes(currentUser?.role);
  const canViewSupport = () => ['founder','super_admin','admin','moderator','support'].includes(currentUser?.role);
  const canReplySupport = () => ['founder','super_admin','admin','support'].includes(currentUser?.role);

  async function api(path, options = {}) {
    const headers = options.body instanceof FormData ? {...(options.headers || {})} : {'Content-Type':'application/json', ...(options.headers || {})};
    if (token) headers.Authorization = `Bearer ${token}`;
    const response = await fetch(`/api${path}`, {...options, headers});
    const content = response.headers.get('content-type') || '';
    const body = content.includes('application/json') ? await response.json() : null;
    if (!response.ok) throw new Error(body?.detail || 'İşlem tamamlanamadı.');
    return body;
  }

  function setTopProfile() {
    document.querySelector('#top-name').textContent = currentUser?.full_name || 'Yer6Bot';
    document.querySelector('#top-role').textContent = currentUser ? roleName(currentUser.role) : 'Güvenli platform';
    document.querySelector('#top-avatar').textContent = currentUser ? currentUser.full_name.split(/\s+/).slice(0,2).map(x => x[0]).join('').toUpperCase() : 'Y6';
    document.querySelector('.admin-only').classList.toggle('hidden', !isAdmin());
    document.querySelector('#auth-action').textContent = currentUser ? 'Çıkış yap' : 'Giriş yap';
  }

  function selectNav(view) {
    nav.querySelectorAll('.nav-link').forEach(node => node.classList.toggle('active', node.dataset.view === view));
    document.querySelector('.sidebar').classList.remove('open');
    const name = nav.querySelector(`[data-view="${view}"]`)?.textContent.trim().replace(/^[⌂◉◌⌘?▦]\s*/,'') || 'Ana Sayfa';
    document.querySelector('#breadcrumb').innerHTML = `Kullanıcı Paneli <span>/</span> ${esc(name)}`;
  }

  function showGuest() {
    app.replaceChildren(document.querySelector('#guest-template').content.cloneNode(true));
  }

  function showAuth(mode = 'login', message = '') {
    const registering = mode === 'register';
    const verifying = mode === 'verify';
    app.innerHTML = `<section class="auth-panel"><div class="eyebrow">YER6BOT HESAP GİRİŞİ</div><h1>${verifying?'E-posta doğrulama':registering?'Yeni hesap oluştur':'Tekrar hoş geldin'}</h1>
      <p class="muted">${verifying?'E-posta adresine gönderilen 6 haneli kodu gir.':registering?'Kayıt için e-posta doğrulaması gerekir.':'Menüleri kullanmak için hesabına giriş yap.'}</p>
      ${message?`<div class="notice ${mode==='error'?'error':''}" id="auth-message">${esc(message)}</div>`:''}
      ${verifying?`<form id="verify-form" class="auth-form"><label class="field">E-posta<input type="email" name="email" value="${esc(pendingEmail)}" readonly></label><label class="field">6 haneli kod<input required inputmode="numeric" pattern="[0-9]{6}" maxlength="6" name="code" autocomplete="one-time-code"></label><button class="button">E-postayı doğrula ve giriş yap</button></form>`:
      `<div class="auth-tabs"><button type="button" class="auth-tab ${registering?'':'active'}" data-auth-mode="login">Giriş yap</button><button type="button" class="auth-tab ${registering?'active':''}" data-auth-mode="register">Kayıt ol</button></div>
      <form id="auth-form" class="auth-form">${registering?`<label class="field">Ad soyad<input required minlength="3" maxlength="150" name="full_name" autocomplete="name"></label>`:''}
        <label class="field">E-posta<input required type="email" name="email" maxlength="254" autocomplete="email" value="${esc(registering?'':founderEmail)}"></label>
        ${registering?'<label class="field">Yaş<input type="number" min="13" max="120" name="age" value="18"></label><label class="field">Oyun içi ID<input required minlength="2" maxlength="100" name="game_identifier" value="web-user"></label>':''}
        <label class="field">Parola<input required type="password" minlength="${registering?12:1}" maxlength="128" name="password" autocomplete="${registering?'new-password':'current-password'}" placeholder="${registering?'En az 12 karakter':''}"></label>
        <button class="button" type="submit">${registering?'Doğrulama kodu gönder':'Giriş yap'}</button></form>`}
      <div id="auth-result"></div></section>`;
    app.querySelectorAll('[data-auth-mode]').forEach(button => button.onclick = () => showAuth(button.dataset.authMode));
    const form = app.querySelector('#auth-form');
    if (form) form.onsubmit = async event => {
      event.preventDefault();
      const submit = form.querySelector('button[type="submit"]'); submit.disabled = true;
      const data = new FormData(form);
      try {
        if (registering) {
          const result = await api('/auth/register',{method:'POST',body:JSON.stringify({
            full_name:data.get('full_name'),email:data.get('email'),password:data.get('password'),
            age:Number(data.get('age')),game_identifier:data.get('game_identifier'),
          })});
          pendingEmail = result.email;
          showAuth('verify',result.message);
        } else {
          const result = await api('/auth/login',{method:'POST',body:JSON.stringify({email:data.get('email'),password:data.get('password')})});
          completeLogin(result);
        }
      } catch (error) { notice('#auth-result',error.message,true); submit.disabled=false; }
    };
    const verifyForm = app.querySelector('#verify-form');
    if (verifyForm) verifyForm.onsubmit = async event => {
      event.preventDefault();
      const submit = verifyForm.querySelector('button'); submit.disabled = true;
      const data = new FormData(verifyForm);
      try {
        const result = await api('/auth/verify-registration',{method:'POST',body:JSON.stringify({email:data.get('email'),code:data.get('code')})});
        completeLogin(result);
      } catch (error) { notice('#auth-result',error.message,true); submit.disabled=false; }
    };
  }
  let pendingEmail = '';
  const founderEmail = 'tanerclk253@icloud.com';
  function completeLogin(result) {
    token=result.access_token;sessionStorage.setItem('yer6_access_token',token);
    currentUser=result.user;setTopProfile();navigate(currentView);
  }

  function home() {
    app.innerHTML = `
      <div class="section-head"><div><h1>Hoş geldin, ${esc(currentUser.full_name.split(' ')[0])}</h1><p>Yer6Bot hesabın ve son güvenlik durumun burada.</p></div><span class="role-chip">${esc(roleName(currentUser.role))}</span></div>
      <div class="stat-grid">
        <article class="stat-card accent"><span class="stat-label">Kullanıcı numarası</span><strong class="stat-value">${esc(currentUser.user_number || '—')}</strong></article>
        <article class="stat-card success"><span class="stat-label">E-posta durumu</span><strong class="stat-value">${currentUser.email_verified_at ? 'Doğrulandı' : 'Bekliyor'}</strong></article>
        <article class="stat-card"><span class="stat-label">Hesap durumu</span><strong class="stat-value">${esc(stateName(currentUser.status))}</strong></article>
        <article class="stat-card"><span class="stat-label">Son giriş</span><strong class="stat-value" style="font-size:14px;line-height:1.5">${esc(date(currentUser.last_login_at))}</strong></article>
      </div>
      <div class="content-grid"><article class="card"><h2>Hesap özeti</h2><div class="profile-list">
        ${row('Ad soyad',currentUser.full_name)}${row('Telegram',currentUser.telegram_username ? '@'+currentUser.telegram_username : 'Kullanıcı adı yok')}${row('Oyun içi ID',currentUser.game_identifier)}${row('E-posta',currentUser.email)}${row('Kayıt tarihi',date(currentUser.created_at))}
      </div></article><article class="card"><h2>Hızlı işlemler</h2><button class="quick-action" data-go="profile">✎ Profil bilgilerini düzenle</button><button class="quick-action" data-go="security">⌘ Aktif oturumları yönet</button><button class="quick-action" data-go="notifications">◌ Bildirimlerini görüntüle</button></article></div>`;
    app.querySelectorAll('[data-go]').forEach(button => button.onclick = () => navigate(button.dataset.go));
  }
  const row = (label, value) => `<div class="profile-row"><span>${esc(label)}</span><b>${esc(value)}</b></div>`;

  function profile() {
    app.innerHTML = `    <div class="section-head"><div><h1>Profilim</h1><p>Hesap bilgilerini düzenleyebilirsin.</p></div></div>
    <article class="card"><form id="profile-form"><div class="form-grid"><label class="field">Ad soyad<input required minlength="3" name="full_name" value="${esc(currentUser.full_name)}"></label><label class="field">Oyun içi kullanıcı ID<input required minlength="2" name="game_identifier" value="${esc(currentUser.game_identifier)}"></label><label class="field">Yaş<input required min="13" max="120" type="number" name="age" value="${esc(currentUser.age)}"></label><label class="field">Hesap e-postası<input disabled value="${esc(currentUser.email)}"></label></div><button class="button">Değişiklikleri kaydet</button><div id="form-result"></div></form></article>`;
    app.querySelector('#profile-form').onsubmit = async event => {
      event.preventDefault(); const form = new FormData(event.currentTarget);
      try { currentUser = await api('/me/profile',{method:'PATCH',body:JSON.stringify({full_name:form.get('full_name'),game_identifier:form.get('game_identifier'),age:Number(form.get('age'))})}); setTopProfile(); notice('#form-result','Profil bilgilerin kaydedildi.'); }
      catch (error) { notice('#form-result',error.message,true); }
    };
  }

  async function notifications() {
    app.innerHTML = `<div class="section-head"><div><h1>Bildirimler</h1><p>Hesabın ve sistem ile ilgili duyurular.</p></div></div><article class="card"><div class="loading"><span class="loader"></span></div></article>`;
    try { const items = await api('/notifications'); if(currentView!=='notifications')return; document.querySelector('#notification-count').classList.toggle('hidden', !items.some(n => !n.read_at)); app.querySelector('.card').innerHTML = items.length ? items.map(n => `<div class="notification"><b>${esc(n.title)}</b><p>${esc(n.body)}</p><time>${esc(date(n.created_at))}${n.read_at ? ' · okundu' : ''}</time></div>`).join('') : '<div class="empty">Henüz bildirim yok.</div>'; }
    catch (error) { if(currentView==='notifications')app.querySelector('.card').innerHTML = `<div class="notice error">${esc(error.message)}</div>`; }
  }

  async function security() {
    app.innerHTML = `<div class="section-head"><div><h1>Güvenlik ve oturumlar</h1><p>Açık oturumlarını inceleyebilir ve gerektiğinde kapatabilirsin.</p></div></div><article class="card" id="sessions"><div class="loading"><span class="loader"></span></div></article>`;
    try { const sessions = await api('/me/sessions'); if(currentView!=='security')return; document.querySelector('#sessions').innerHTML = `${sessions.map(s => `<div class="session"><div class="session-icon">⌘</div><div><b>${esc(s.device_label || 'Bilinmeyen cihaz')}</b><br><small>${esc(s.ip_address || 'IP kaydedilmedi')} · ${esc(date(s.created_at))}${s.revoked ? ' · kapatıldı' : ''}</small></div></div>`).join('') || '<div class="empty">Kayıtlı oturum bulunamadı.</div>'}<button class="button danger" id="revoke">Tüm oturumları kapat</button><div id="session-result"></div>`; document.querySelector('#revoke').onclick = async () => { if (!confirm('Tüm oturumlar kapatılacak. Devam edilsin mi?')) return; try { const result = await api('/me/sessions/revoke-all',{method:'POST',body:'{}'}); token='';sessionStorage.removeItem('yer6_access_token');notice('#session-result',result.message); } catch(error){notice('#session-result',error.message,true);} }; }
    catch (error) { if(currentView==='security')document.querySelector('#sessions').innerHTML = `<div class="notice error">${esc(error.message)}</div>`; }
  }

  async function support() {
    const agent = canViewSupport();
    app.innerHTML = `<div class="section-head"><div><h1>${agent?'Destek Operasyon Merkezi':'Destek Merkezi'}</h1><p>${agent?'SLA, atama, kategori, otomasyon ve performans işlemlerini yönetin.':'Bilgi bankasından çözüm arayın veya talep açın.'}</p></div></div>
      ${agent?'<div id="support-dashboard" class="support-dashboard"></div>':''}
      ${agent?'':`<article class="card support-create"><h2>Yeni destek talebi</h2><form id="ticket-create">
        <div class="form-grid"><label class="field">Konu<input required minlength="4" maxlength="160" name="subject"></label><label class="field">Kategori<select name="category"><option value="account">Hesap</option><option value="payment">Ödeme</option><option value="game">Oyun içi</option><option value="technical">Teknik</option><option value="security">Güvenlik</option><option value="other">Diğer</option></select></label></div>
        <label class="field">Öncelik<select name="priority"><option value="normal">Normal</option><option value="low">Düşük</option><option value="high">Yüksek</option><option value="urgent">Acil</option></select></label>
        <label class="field">Açıklama<textarea required minlength="5" maxlength="3000" name="message" rows="4"></textarea></label>
        <button class="button">Destek talebi oluştur</button><div id="ticket-create-result"></div></form></article>
        <article class="card"><h2>Bilgi bankası</h2><div class="search-row"><input class="search-input" id="kb-search" placeholder="Sorunuzu veya anahtar kelimeyi yazın"><button class="button" id="kb-search-button" style="margin:0">Ara</button></div><div id="kb-results" class="kb-results"></div></article>`}
      <div class="support-layout"><article class="card support-list-card"><div class="support-list-head"><h2>${agent?'Gelen talepler':'Taleplerim'}</h2><label class="field compact"><select id="ticket-filter"><option value="">Tüm durumlar</option><option value="open">Açık</option><option value="answered">Yanıtlandı</option><option value="waiting">Beklemede</option><option value="closed">Kapalı</option></select></label></div><div id="ticket-list"><div class="loading"><span class="loader"></span></div></div></article><article class="card support-thread-card" id="ticket-thread"><div class="empty">Görüntülemek için bir destek talebi seçin.</div></article></div>
      <article class="card privacy-card"><h2>KVKK / Veri hakları</h2><p class="muted">Verilerinizin dışa aktarılmasını veya hesabınızdaki destek verilerinin silinmesini talep edin.</p><button class="button secondary" data-privacy="export">Verilerimi dışa aktar</button> <button class="button danger" data-privacy="delete">Silme talebi oluştur</button><div id="privacy-result"></div></article>`;

    let activeTicketId = null;
    const listTarget = document.querySelector('#ticket-list');
    const threadTarget = document.querySelector('#ticket-thread');
    async function loadDashboard() {
      if (!agent) return;
      try {
        const d = await api('/support/dashboard');
        if(currentView!=='support')return;
        document.querySelector('#support-dashboard').innerHTML =
          [['Toplam',d.total],['Açık',d.open],['Yanıtlandı',d.answered],['Kapalı',d.closed],['Acil',d.urgent],['SLA ihlali',d.sla_breached],['Atanmamış',d.unassigned],['Ort. puan',d.average_rating]]
          .map(([label,value]) => `<article class="stat-card"><span class="stat-label">${esc(label)}</span><strong class="stat-value">${esc(value)}</strong></article>`).join('');
      } catch (_) {}
    }
    async function searchKnowledge() {
      const target = document.querySelector('#kb-results');
      if (!target || currentView!=='support') return;
      try { const articles = await api(`/support/knowledge?q=${encodeURIComponent(document.querySelector('#kb-search').value)}`); if(currentView!=='support')return; target.innerHTML = articles.length ? articles.map(a => `<div class="kb-result"><b>${esc(a.title)}</b><p>${esc(a.body).replace(/\\n/g,'<br>')}</p></div>`).join('') : '<div class="empty">Eşleşen çözüm bulunamadı.</div>'; }
      catch (error) { if(currentView==='support' && target.isConnected)target.innerHTML = `<div class="notice error">${esc(error.message)}</div>`; }
    }
    if (agent) await loadDashboard();
    if (!agent) { searchKnowledge(); document.querySelector('#kb-search-button').onclick=searchKnowledge; }
    async function loadTickets(selectId = activeTicketId) {
      try {
        const filter = document.querySelector('#ticket-filter')?.value || '';
        const tickets = await api(`/support/tickets${filter?`?status=${encodeURIComponent(filter)}`:''}`);
        if(currentView!=='support'||!listTarget.isConnected)return;
        listTarget.innerHTML = tickets.length ? tickets.map(ticket => `<button class="ticket-item ${ticket.id===selectId?'selected':''}" data-ticket-id="${ticket.id}"><span class="ticket-item-top"><b>${esc(ticket.ticket_number)}</b><span class="priority ${esc(ticket.priority)}">${esc(ticket.priority)}</span></span><span class="ticket-item-top"><strong>${esc(ticket.subject)}</strong><span class="ticket-status ${esc(ticket.status)}">${esc(ticket.status==='open'?'Açık':ticket.status==='answered'?'Yanıtlandı':ticket.status==='waiting'?'Beklemede':'Kapalı')}</span></span><small>${agent?`${esc(ticket.user_name)} · `:''}${esc(ticket.category)} · ${esc(date(ticket.updated_at))}</small><span class="ticket-preview">${esc(ticket.last_message)}</span>${ticket.sla_breached?' <span class="sla-breach">SLA İHLALİ</span>':''}</button>`).join('') : '<div class="empty">Henüz destek talebi yok.</div>';
        listTarget.querySelectorAll('[data-ticket-id]').forEach(button => button.onclick = () => openTicket(Number(button.dataset.ticketId)));
        if (selectId && tickets.some(ticket => ticket.id===selectId)) await openTicket(selectId, false);
        else if (tickets.length) await openTicket(tickets[0].id, false);
        else { activeTicketId = null; threadTarget.innerHTML = '<div class="empty">Görüntülenecek destek talebi yok.</div>'; }
      } catch (error) {
        if(currentView==='support'&&listTarget.isConnected)listTarget.innerHTML = `<div class="notice error">${esc(error.message)}</div>`;
      }
    }
    async function openTicket(ticketId, refreshList = true) {
      activeTicketId = ticketId;
      try {
        const ticket = await api(`/support/tickets/${ticketId}`);
        if(currentView!=='support'||!threadTarget.isConnected)return;
        const mayReply = canReplySupport() || (!agent && ticket.user_id === currentUser.id);
        const controls = agent ? `<div class="ticket-controls"><label class="field compact">Durum<select id="ticket-status"><option value="open"${ticket.status==='open'?' selected':''}>Açık</option><option value="answered"${ticket.status==='answered'?' selected':''}>Yanıtlandı</option><option value="waiting"${ticket.status==='waiting'?' selected':''}>Beklemede</option><option value="closed"${ticket.status==='closed'?' selected':''}>Kapalı</option></select></label><label class="field compact">Kategori<select id="ticket-category"><option value="account"${ticket.category==='account'?' selected':''}>Hesap</option><option value="payment"${ticket.category==='payment'?' selected':''}>Ödeme</option><option value="game"${ticket.category==='game'?' selected':''}>Oyun içi</option><option value="technical"${ticket.category==='technical'?' selected':''}>Teknik</option><option value="security"${ticket.category==='security'?' selected':''}>Güvenlik</option><option value="other"${ticket.category==='other'?' selected':''}>Diğer</option></select></label><label class="field compact">Öncelik<select id="ticket-priority"><option value="low"${ticket.priority==='low'?' selected':''}>Düşük</option><option value="normal"${ticket.priority==='normal'?' selected':''}>Normal</option><option value="high"${ticket.priority==='high'?' selected':''}>Yüksek</option><option value="urgent"${ticket.priority==='urgent'?' selected':''}>Acil</option></select></label><label class="field compact">Atama<input id="ticket-assignee" type="number" min="1" value="${esc(ticket.assignee_id||'')}" placeholder="Kullanıcı ID"></label><button class="button" id="save-ticket">Kaydet</button></div>` : '';
        const attachments = ticket.attachments?.length ? `<div class="attachments"><b>Ekler</b>${ticket.attachments.map(a => `<a href="${esc(a.url)}" target="_blank">${esc(a.filename)} (${Math.ceil(a.size_bytes/1024)} KB)</a>`).join('')}</div>` : '';
        const rating = !agent && ticket.status==='closed' ? `<form id="ticket-rating" class="ticket-rating"><b>Talebi değerlendirin</b><div class="rating-buttons">${[1,2,3,4,5].map(n=>`<button type="button" data-score="${n}">${n} ★</button>`).join('')}</div><input type="hidden" name="score" required><textarea name="comment" maxlength="1000" placeholder="İsteğe bağlı yorum"></textarea><button class="button">Geri bildirim gönder</button></form>` : '';
        threadTarget.innerHTML = `<div class="ticket-thread-head"><div><span class="eyebrow">${esc(ticket.ticket_number)}</span><h2>${esc(ticket.subject)}</h2><small>${agent?`${esc(ticket.user_name)} · `:''}${esc(ticket.category)} · SLA: ${esc(date(ticket.sla_due_at))}</small></div><span class="ticket-status ${esc(ticket.status)}">${esc(ticket.status)}</span></div>${controls}${attachments}<div class="ticket-messages">${ticket.messages.map(message => `<div class="ticket-message ${message.sender_role==='user'?'from-user':'from-support'}"><div><b>${esc(message.sender_name)}</b><span>${esc(message.sender_role==='user'?'Kullanıcı':'Destek ekibi')}</span></div><p>${esc(message.body).replace(/\\n/g,'<br>')}</p><time>${esc(date(message.created_at))}</time></div>`).join('')}</div>
          ${mayReply && ticket.status!=='closed'?`<form id="ticket-reply" class="ticket-reply"><label class="field">Yanıtınız<textarea required maxlength="3000" rows="3" name="message" placeholder="Mesajınızı yazın"></textarea></label>${agent?'<button type="button" class="button secondary" id="canned-button">Hazır yanıtlar</button>':''}<button class="button">${agent?'Yanıtla':'Yanıt gönder'}</button><label class="field">Dosya ekle <input type="file" id="ticket-file"></label><button type="button" class="button secondary" id="upload-button">Dosya yükle</button><div id="ticket-reply-result"></div></form>`:ticket.status==='closed'?'<div class="notice">Bu talep kapatılmıştır.</div>':''}${rating}`;
        if (refreshList) await loadTickets(ticketId);
        const save = threadTarget.querySelector('#save-ticket');
        if (save) save.onclick = async () => {
          try {
            await api(`/support/tickets/${ticketId}`,{method:'PATCH',body:JSON.stringify({status:threadTarget.querySelector('#ticket-status').value,category:threadTarget.querySelector('#ticket-category').value,priority:threadTarget.querySelector('#ticket-priority').value,assignee_id:threadTarget.querySelector('#ticket-assignee').value?Number(threadTarget.querySelector('#ticket-assignee').value):null})});
            await loadTickets(ticketId); await loadDashboard();
          } catch (error) { notice('#ticket-reply-result',error.message,true); }
        };
        const upload = threadTarget.querySelector('#upload-button');
        if (upload) upload.onclick = async () => {
          const input = threadTarget.querySelector('#ticket-file');
          if (!input.files.length) return notice('#ticket-reply-result','Bir dosya seçin.',true);
          const data = new FormData(); data.append('file',input.files[0]);
          try { await api(`/support/tickets/${ticketId}/attachments`,{method:'POST',headers:{},body:data}); await openTicket(ticketId,false); }
          catch (error) { notice('#ticket-reply-result',error.message,true); }
        };
        const canned = threadTarget.querySelector('#canned-button');
        if (canned) canned.onclick = async () => {
          try { const list = await api('/support/canned'); const choice = list.length ? prompt('Başlık seçin:\n'+list.map(r=>r.title).join('\n')) : null; const found = list.find(r=>r.title===choice); if(found) threadTarget.querySelector('[name="message"]').value=found.body; }
          catch (error) { notice('#ticket-reply-result',error.message,true); }
        };
        const ratingForm = threadTarget.querySelector('#ticket-rating');
        if (ratingForm) {
          ratingForm.querySelectorAll('[data-score]').forEach(button=>button.onclick=()=>{ratingForm.querySelector('[name="score"]').value=button.dataset.score;ratingForm.querySelectorAll('[data-score]').forEach(b=>b.classList.toggle('active',b===button));});
          ratingForm.onsubmit=async event=>{event.preventDefault();const data=new FormData(ratingForm);if(!data.get('score'))return;try{await api(`/support/tickets/${ticketId}/rating`,{method:'POST',body:JSON.stringify({score:Number(data.get('score')),comment:data.get('comment')})});notice('#ticket-thread','Geri bildiriminiz kaydedildi.');}catch(error){notice('#ticket-thread',error.message,true);}};
        }
        const form = threadTarget.querySelector('#ticket-reply');
        if (form) form.onsubmit = async event => {
          event.preventDefault();
          const submit = form.querySelector('button'); submit.disabled = true;
          try {
            const result = await api(`/support/tickets/${ticketId}/messages`,{method:'POST',body:JSON.stringify({message:new FormData(form).get('message')})});
            await loadTickets(ticketId);
            if (result.telegram_notified === false) notice('#ticket-reply-result',result.telegram_notice || 'Telegram bildirimi gönderilemedi.',true);
          } catch (error) { notice('#ticket-reply-result',error.message,true); submit.disabled = false; }
        };
      } catch (error) { if(currentView==='support'&&threadTarget.isConnected)threadTarget.innerHTML = `<div class="notice error">${esc(error.message)}</div>`; }
    }
    const createForm = document.querySelector('#ticket-create');
    if (createForm) createForm.onsubmit = async event => {
      event.preventDefault();
      const submit = createForm.querySelector('button'); submit.disabled = true;
      try {
        const form = new FormData(createForm);
        const ticket = await api('/support/tickets',{method:'POST',body:JSON.stringify({subject:form.get('subject'),category:form.get('category'),priority:form.get('priority'),message:form.get('message')})});
        createForm.reset(); notice('#ticket-create-result',`${ticket.ticket_number} numaralı talebiniz oluşturuldu.`);
        await loadTickets(ticket.id);
      } catch (error) { notice('#ticket-create-result',error.message,true); }
      finally { submit.disabled = false; }
    };
    document.querySelector('#ticket-filter')?.addEventListener('change',()=>loadTickets(activeTicketId));
    document.querySelectorAll('[data-privacy]').forEach(button => button.onclick=async()=>{
      try { const result=await api('/support/privacy',{method:'POST',body:JSON.stringify({request_type:button.dataset.privacy,detail:'Kullanıcı paneli üzerinden talep edildi.'})}); notice('#privacy-result',result.message); }
      catch(error){notice('#privacy-result',error.message,true);}
    });
    await loadTickets();
    if (window.supportRefreshTimer) clearInterval(window.supportRefreshTimer);
    window.supportRefreshTimer = setInterval(() => {
      if (currentView === 'support') loadTickets(activeTicketId);
    }, 15000);
  }

  async function admin() {
    if (!isAdmin()) return navigate('home');
    app.innerHTML = `<div class="section-head"><div><h1>Yönetim Merkezi</h1><p>Bu ekran yalnızca rolü ve sunucu tarafındaki izni doğrulanan hesaplara açılır.</p></div><span class="role-chip">${esc(roleName(currentUser.role))}</span></div><div id="admin-content"><div class="loading"><span class="loader"></span>Canlı veriler yükleniyor…</div></div>`;
    try { const data = await api('/admin/dashboard'); if(currentView!=='admin')return; const target=document.querySelector('#admin-content');if(!target)return;target.innerHTML = adminMarkup(data); bindAdminSearch(); }
    catch (error) { if(currentView==='admin'){const target=document.querySelector('#admin-content');if(target)target.innerHTML = `<div class="notice error">${esc(error.message)}</div>`;} }
  }
  const adminMarkup = data => `<div class="admin-stat-grid">${adminCard('Toplam kullanıcı',data.total_users)}${adminCard('Aktif hesap',data.active_users)}${adminCard('Bugün kayıt',data.registered_today)}${adminCard('Doğrulanmış e-posta',data.verified_emails)}${adminCard('Yönetici',data.admin_count)}</div><article class="card"><h2>Kullanıcı Yönetimi</h2><div class="search-row"><input class="search-input" id="user-search" placeholder="Ad, kullanıcı no, Telegram veya e-posta ile ara"><button class="button" id="search-button" style="margin:0">Ara</button></div><div id="user-results">${userTable(data.recent_registrations)}</div></article>`;
  const adminCard = (label, value) => `<article class="stat-card"><span class="stat-label">${esc(label)}</span><strong class="stat-value">${Number(value)}</strong></article>`;
  const userTable = users => users.length ? `<div class="table-wrap"><table class="data-table"><thead><tr><th>No</th><th>Ad soyad</th><th>Telegram</th><th>E-posta</th><th>Rol</th><th>Durum</th></tr></thead><tbody>${users.map(u => `<tr><td>${esc(u.user_number || '—')}</td><td>${esc(u.full_name)}</td><td>${esc(u.telegram_username ? '@'+u.telegram_username : '—')}</td><td>${esc(u.email)}</td><td>${esc(roleName(u.role))}</td><td><span class="status ${u.status==='blocked'?'blocked':''}">${esc(stateName(u.status))}</span></td></tr>`).join('')}</tbody></table></div>` : '<div class="empty">Kayıtlı kullanıcı bulunamadı.</div>';
  function bindAdminSearch() { document.querySelector('#search-button').onclick = async () => { const target = document.querySelector('#user-results');target.innerHTML='<div class="loading"><span class="loader"></span></div>';try{const result=await api(`/admin/users?q=${encodeURIComponent(document.querySelector('#user-search').value)}`);target.innerHTML=userTable(result);}catch(error){target.innerHTML=`<div class="notice error">${esc(error.message)}</div>`;}}; }
  function notice(selector, text, error = false) { const node = document.querySelector(selector); if (node) node.innerHTML = `<div class="notice ${error?'error':''}">${esc(text)}</div>`; }

  async function navigate(view) {
    const knownViews = ['home','profile','notifications','security','support','admin'];
    currentView = knownViews.includes(view) ? view : 'home';
    history.replaceState(null,'',`#${currentView}`);
    selectNav(currentView);
    if (!currentUser) { showAuth('login'); return; }
    await ({home,profile,notifications,security,support,admin}[currentView] || home)();
  }
  async function authenticate() {
    const telegramData = new URLSearchParams(location.search).get('tgWebAppData') || '';
    if (telegramData && !window.Telegram?.WebApp) {
      await new Promise(resolve => {
        const script = document.createElement('script');
        script.src = 'https://telegram.org/js/telegram-web-app.js';
        script.onload = resolve;
        script.onerror = resolve;
        document.head.appendChild(script);
      });
    }
    const tg = window.Telegram?.WebApp;
    if (tg?.initData) {
      try {
        tg.ready(); tg.expand();
        const data = await api('/auth/telegram',{method:'POST',headers:{},body:JSON.stringify({init_data:tg.initData})});
        completeLogin(data);
      } catch(error) {
        app.innerHTML=`<section class="welcome-guest"><div class="eyebrow">ERİŞİM DURUMU</div><h1>Hesabın henüz hazır değil.</h1><p>${esc(error.message)}</p><p class="muted">Telegram botuna dönüp <code>/start</code> komutuyla kayıt işlemini tamamlayın.</p></section>`;
      }
      return;
    }
    if (token) {
      try {
        currentUser = await api('/me');
        setTopProfile();
        await navigate(currentView);
        return;
      } catch (_) {
        token='';sessionStorage.removeItem('yer6_access_token');currentUser=null;
        setTopProfile();
        showAuth('login','Oturum süresi dolmuş. Lütfen yeniden giriş yap.');
        return;
      }
    }
    setTopProfile();
    showAuth('login');
  }
  nav.addEventListener('click', event => { const button = event.target.closest('[data-view]');if(button)navigate(button.dataset.view); });
  document.querySelector('#menu-toggle').onclick=()=>document.querySelector('.sidebar').classList.toggle('open');
  document.querySelector('.brand').onclick=event=>{event.preventDefault();navigate('home');};
  document.querySelector('#auth-action').onclick=()=>{
    if (!currentUser) { showAuth('login'); return; }
    if (window.supportRefreshTimer) clearInterval(window.supportRefreshTimer);
    token='';currentUser=null;sessionStorage.removeItem('yer6_access_token');setTopProfile();showAuth('login','Güvenli şekilde çıkış yaptınız.');
  };
  window.addEventListener('popstate',()=>navigate(location.hash.slice(1)));
  window.addEventListener('hashchange',()=>{if(location.hash.slice(1)!==currentView)navigate(location.hash.slice(1));});
  setTopProfile();
  authenticate();
})();
