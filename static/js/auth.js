/* Welcome, voice-guided registration and login pages. */
(function () {
  'use strict';
  const VM = window.VM, V = VM.voice;
  const page = document.body.dataset.page;
  const $ = (id) => document.getElementById(id);
  const show = (el, on) => { if (el) el.hidden = !on; };

  /* Reusable "ask by voice, show what was heard, confirm or correct" component. */
  class VoiceField {
    constructor(root) {
      this.root = root; this.tok = 0; this.rec = null; this.D = null;
      const q = (r) => root.querySelector(`[data-role=${r}]`);
      this.el = Object.fromEntries(['question', 'status', 'mic', 'heard', 'heardText', 'yes', 'again', 'edit', 'editBox', 'editInput', 'editSave',
        'skip', 'back', 'choices', 'error'].map((r) => [r, q(r)]));
      this.el.mic.addEventListener('click', () => this._micClick());
      this.el.skip.addEventListener('click', () => this._resolve({ type: 'skip' }));
      this.el.back.addEventListener('click', () => this._resolve({ type: 'back' }));
      this.el.edit.addEventListener('click', () => this._openEdit());
      this.el.again.addEventListener('click', () => this._resolve({ type: 'again' }));
      this.el.yes.addEventListener('click', () => this._resolve({ type: 'yes' }));
      this.el.editSave.addEventListener('click', () => this._saveEdit());
      this.el.editInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); this._saveEdit(); } });
    }
    _resolve(v) { if (this.D) { const d = this.D; this.D = null; d(v); } }
    _wait() { return new Promise((r) => { this.D = r; }); }
    _status(s, t) { V.setStatus(this.el.status, s, t); }
    _err(msg) { this.el.error.textContent = msg || ''; show(this.el.error, !!msg); }

    async ask(o) {
      this.o = o; const my = ++this.tok; this.D = null;
      this._err(''); show(this.el.heard, false);
      this._setupTyping(o);                    // typing box is ALWAYS available, even before voice is tried
      this.el.question.textContent = o.questionText;
      show(this.el.skip, !!o.optional); show(this.el.back, !!o.canBack);
      show(this.el.mic, !o.initial);
      this.el.choices.innerHTML = '';
      show(this.el.choices, !!o.choices);
      (o.choices || []).forEach((c) => {
        const b = document.createElement('button'); b.type = 'button'; b.className = 'chip'; b.textContent = c.label;
        b.addEventListener('click', () => { V.stopSpeaking(); this._cancelRec(); this._resolve({ type: 'cand', cand: { value: c.value, display: c.label, text: c.label } }); });
        this.el.choices.appendChild(b);
      });
      this._status('idle');
      let cand = o.initial || null;
      V.speak(o.questionText).then(() => { if (my === this.tok && !cand && !o.noAuto && !this.rec) this._listen(my); });
      for (;;) {
        if (!cand) {                                    // phase 1: get something the vendor said / typed / tapped
          const r = await this._wait();
          if (r.type === 'skip' || r.type === 'back') { this._cancelRec(); V.stopSpeaking(); return { action: r.type }; }
          if (r.type !== 'cand') continue;
          cand = r.cand;
        }
        this.el.heardText.textContent = cand.display || cand.text;   // phase 2: read it back and ask to confirm
        show(this.el.heard, true); show(this.el.editBox, false); this._status('confirm');
        V.speak(VM.t('heard_confirm', { x: cand.display || cand.text }));
        const dec = await this._wait();
        V.stopSpeaking();
        if (dec.type === 'yes') { this._cancelRec(); return { action: 'ok', value: cand.value, text: cand.text }; }
        if (dec.type === 'skip' || dec.type === 'back') { this._cancelRec(); return { action: dec.type }; }
        if (dec.type === 'cand') { cand = dec.cand; continue; }       // corrected by typing or tapping: confirm the new value
        cand = null; show(this.el.heard, false); this._status('idle'); // "say again"
        this._setupTyping(this.o);
        show(this.el.mic, true); this._listen(this.tok);
      }
    }

    /* Show the manual-entry box for this question (numeric keypad for mobile numbers). */
    _setupTyping(o) {
      const isMobile = o.purpose === 'mobile';
      const inp = this.el.editInput;
      inp.type = isMobile ? 'tel' : 'text';
      inp.inputMode = isMobile ? 'numeric' : 'text';
      inp.maxLength = isMobile ? 14 : 150;
      inp.placeholder = isMobile ? VM.t('type_mobile') : VM.t('type_here');
      inp.value = '';
      show(this.el.editBox, !o.initial);       // hidden only for pre-filled confirm steps (e.g. language)
    }
    _cancelRec() { if (this.rec) { this.rec.cancel(); } }
    _micClick() { if (this.rec) this.rec.stop(); else { V.stopSpeaking(); this._listen(this.tok); } }

    async _listen(my) {
      if (this.rec) return;
      this._err(''); this._status('listening');
      this.el.mic.classList.add('listening');
      try {
        this.rec = await V.startRecording({ onLevel: (l) => this.el.mic.style.setProperty('--lvl', Math.min(1, l * 8)) });
        const blob = await this.rec.promise;
        this.rec = null;
        if (my !== this.tok || !blob) { this._status('idle'); return; }
        this._status('processing');
        const r = await V.transcribe(blob, this.o.purpose);
        if (my !== this.tok) return;
        if (!r.ok) { this._status('error'); const m = VM.errMsg({ code: r.code }) + (r.text ? `  (${VM.t('heard')}: ${r.text})` : ''); this._err(m); V.speak(VM.errMsg({ code: r.code })); show(this.el.editBox, true); this.el.editInput.focus(); return; }
        this._resolve({ type: 'cand', cand: { value: r.value, display: r.display, text: r.text } });
      } catch (e) {
        if (my !== this.tok) return;
        this._status('error'); const m = VM.errMsg(e); this._err(m); V.speak(m);
        show(this.el.editBox, true); this.el.editInput.focus();
      } finally {
        this.rec = null; this.el.mic.classList.remove('listening'); this.el.mic.style.removeProperty('--lvl');
      }
    }

    _openEdit() { this._cancelRec(); V.stopSpeaking(); show(this.el.editBox, true); this.el.editInput.value = ''; this.el.editInput.focus(); }
    async _saveEdit() {
      const text = this.el.editInput.value.trim(); if (!text) return;
      this._err('');
      try {
        const r = await VM.api('/api/speech/normalize', { method: 'POST', body: { purpose: this.o.purpose, text } });
        if (!r.ok) { this._err(VM.errMsg({ code: r.code })); return; }
        show(this.el.editBox, false);
        this._resolve({ type: 'cand', cand: { value: r.value, display: r.display, text } });
      } catch (e) { this._err(VM.errMsg(e)); }
    }
  }

  /* ---------------- welcome page ---------------- */
  function initIndex() {
    const langBox = $('langStep'), pathBox = $('pathStep');
    function showPath() {
      show(langBox, false); show(pathBox, true); VM.applyI18n();
      $('who').textContent = VM.t('who_are_you'); V.speak(VM.t('who_are_you'));
    }
    document.querySelectorAll('.lang-btn[data-lang]').forEach((b) => b.addEventListener('click', async () => {
      await VM.setLanguage(b.dataset.lang); VM.langChosen = true; showPath();
    }));
    $('changeLang').addEventListener('click', () => { show(pathBox, false); show(langBox, true); V.stopSpeaking(); });
    if (VM.langChosen) showPath(); else { show(langBox, true); show(pathBox, false); }
  }

  /* ---------------- registration ---------------- */
  function initRegister() {
    if (!VM.langChosen) { location.href = '/'; return; }
    const vf = new VoiceField($('vf'));
    const data = { language: VM.lang };
    const BIZ = ['kirana', 'vegetable', 'fruit', 'general', 'street', 'other'];
    const bizLabel = (k) => VM.t('biz_' + k);
    const steps = [
      { key: 'name', q: 'q_name', purpose: 'name' },
      { key: 'mobile', q: 'q_mobile', purpose: 'mobile', check: true },
      { key: 'shop_name', q: 'q_shop', purpose: 'shop' },
      { key: 'business_type', q: 'q_biztype', purpose: 'business_type', choices: true },
      { key: 'language', kind: 'language' },
      { key: 'address', q: 'q_address', purpose: 'address', optional: true },
      { key: 'upi_id', q: 'q_upi', purpose: 'upi', optional: true },
      { key: 'gstin', q: 'q_gstin', purpose: 'gstin', optional: true },
    ];
    const total = steps.length + 1;
    const setProgress = (n) => { $('progress').textContent = VM.t('step_of', { n, m: total }); $('bar').style.width = (n / total * 100) + '%'; };

    async function run() {
      let i = 0;
      while (i < steps.length) {
        const s = steps[i]; setProgress(i + 1);
        show($('vf'), true); show($('pinStep'), false); show($('review'), false);
        let res;
        if (s.kind === 'language') {
          res = await vf.ask({ questionText: VM.t('q_lang', { lang: VM.LANGS[VM.lang].label }), purpose: 'confirm', canBack: true, noAuto: true,
            initial: { value: VM.lang, display: VM.LANGS[VM.lang].label, text: VM.LANGS[VM.lang].label },
            choices: Object.keys(VM.LANGS).map((l) => ({ value: l, label: VM.LANGS[l].label })) });
          if (res.action === 'ok' && res.value !== VM.lang) { await VM.setLanguage(res.value); data.language = res.value; location.reload(); return; }
        } else {
          res = await vf.ask({ questionText: VM.t(s.q), purpose: s.purpose, optional: s.optional, canBack: i > 0,
            choices: s.choices ? BIZ.map((k) => ({ value: k, label: bizLabel(k) })) : null });
        }
        if (res.action === 'back') { i = Math.max(0, i - 1); continue; }
        if (res.action === 'skip') { data[s.key] = ''; i++; continue; }
        if (s.check) {  // stop early if the mobile number is already registered
          try {
            const c = await VM.api('/api/register/check', { method: 'POST', body: { mobile: res.value } });
            if (!c.available) { VM.toast(VM.t('e_dup_mobile'), 'error'); V.speak(VM.t('e_dup_mobile')); continue; }
          } catch (e) { VM.toast(VM.errMsg(e), 'error'); continue; }
        }
        data[s.key] = res.value; i++;
      }
      await pinStep();
    }

    function pinStep() {
      setProgress(total); show($('vf'), false); show($('pinStep'), true);
      $('qPin').textContent = VM.t('q_pin'); V.speak(VM.t('q_pin'));
      $('pin1').focus();
      return new Promise((resolve) => {
        $('pinNext').onclick = () => {
          const a = $('pin1').value, b = $('pin2').value, err = $('pinErr');
          if (!/^\d{4}$/.test(a)) { err.textContent = VM.t('e_pin'); return; }
          if (a !== b) { err.textContent = VM.t('pin_mismatch'); return; }
          err.textContent = ''; data.pin = a; resolve(reviewStep());
        };
        $('pinBack').onclick = () => { $('pin1').value = ''; $('pin2').value = ''; resolve(run()); };
      });
    }

    function reviewStep() {
      show($('pinStep'), false); show($('review'), true);
      const rows = [['f_name', data.name], ['f_mobile', data.mobile], ['f_shop', data.shop_name], ['f_biztype', bizLabel(data.business_type)],
        ['f_lang', VM.LANGS[data.language].label], ['f_address', data.address], ['f_upi', data.upi_id], ['f_gstin', data.gstin]];
      $('reviewList').innerHTML = rows.filter((r) => r[1]).map((r) => `<div class="kv"><span>${VM.esc(VM.t(r[0]))}</span><strong>${VM.esc(r[1])}</strong></div>`).join('');
      return new Promise((resolve) => {
        $('createBtn').onclick = async () => {
          const btn = $('createBtn'); btn.disabled = true; $('createMsg').textContent = VM.t('creating');
          try {
            await VM.api('/api/register', { method: 'POST', body: data });
            VM.setLangLocal(data.language); location.href = '/dashboard';
          } catch (e) { btn.disabled = false; $('createMsg').textContent = VM.errMsg(e); V.speak(VM.errMsg(e)); resolve(); }
        };
        $('reviewBack').onclick = () => { resolve(pinStep()); };
      });
    }
    run();
  }

  /* ---------------- login ---------------- */
  function initLogin() {
    if (!VM.langChosen) { location.href = '/'; return; }
    if (new URLSearchParams(location.search).get('expired')) VM.toast(VM.t('session_expired'), 'error');
    const vf = new VoiceField($('vf'));
    async function run() {
      show($('vf'), true); show($('acct'), false); show($('pinStep'), false);
      let askKey = 'q_login_id';
      for (;;) {
        const res = await vf.ask({ questionText: VM.t(askKey), purpose: 'login_id', canBack: false });
        if (res.action !== 'ok') continue;
        try {
          const r = await VM.api('/api/login/lookup', { method: 'POST', body: { identifier: res.value } });
          if (r.needs_mobile) { askKey = 'q_login_mobile'; continue; }
          if (await accountStep(r.account)) return pinStep();
          askKey = 'q_login_id';
        } catch (e) { const m = VM.errMsg(e); VM.toast(m, 'error'); V.speak(m); askKey = 'q_login_id'; }
      }
    }
    function accountStep(a) {
      show($('vf'), false); show($('acct'), true);
      $('acctCard').innerHTML = `<strong>${VM.esc(a.name)}</strong><br>${VM.esc(a.shop)}<br><span class="muted">${VM.esc(a.mobile)}</span>`;
      V.speak(`${VM.t('acct_ask')} ${a.name}, ${a.shop}`);
      return new Promise((resolve) => {
        $('acctYes').onclick = () => { show($('acct'), false); resolve(true); };
        $('acctNo').onclick = () => { show($('acct'), false); show($('vf'), true); resolve(false); };
      });
    }
    function pinStep() {
      show($('pinStep'), true); $('pin').focus(); V.speak(VM.t('enter_pin'));
      $('loginForm').onsubmit = async (ev) => {
        ev.preventDefault();
        const pin = $('pin').value, err = $('pinErr'); err.textContent = '';
        if (!/^\d{4}$/.test(pin)) { err.textContent = VM.t('e_pin'); return; }
        $('loginBtn').disabled = true;
        try {
          const r = await VM.api('/api/login', { method: 'POST', body: { pin } });
          VM.setLangLocal(r.language); location.href = '/dashboard';
        } catch (e) {
          $('loginBtn').disabled = false; $('pin').value = ''; err.textContent = VM.errMsg(e);
          if (e.code === 'auth') { location.reload(); }
        }
      };
    }
    $('forgot').addEventListener('click', async (ev) => {
      ev.preventDefault();
      try { await VM.api('/api/recovery', { method: 'POST', body: {} }); } catch (e) { /* ignore */ }
      $('recoveryMsg').textContent = VM.t('recovery_unavailable'); show($('recoveryMsg'), true);   // no OTP provider is bundled
    });
    run();
  }

  document.addEventListener('DOMContentLoaded', () => {
    VM.applyI18n();
    const sel = $('langSel');
    if (sel) { sel.value = VM.lang; sel.addEventListener('change', async () => { await VM.setLanguage(sel.value); location.reload(); }); }
    if (page === 'index') initIndex();
    else if (page === 'register') initRegister();
    else if (page === 'login') initLogin();
  });
})();
