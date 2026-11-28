/* Voice layer: browser text-to-speech, MediaRecorder capture, Groq transcription via Flask, and the dashboard assistant. */
(function () {
  'use strict';
  const VM = window.VM;
  const V = (VM.voice = {});

  /* ---------- speech output (SpeechSynthesis) ---------- */
  let voices = [];
  V.ttsSupported = 'speechSynthesis' in window && 'SpeechSynthesisUtterance' in window;
  const loadVoices = () => { if (V.ttsSupported) voices = speechSynthesis.getVoices(); };
  if (V.ttsSupported) { loadVoices(); speechSynthesis.onvoiceschanged = loadVoices; }

  V.findVoice = function () {
    const bcp = VM.LANGS[VM.lang].bcp.toLowerCase(), pre = bcp.split('-')[0];
    return voices.find((v) => v.lang.toLowerCase().replace('_', '-') === bcp) ||
      voices.find((v) => v.lang.toLowerCase().replace('_', '-').startsWith(pre));
  };
  const showNote = (on) => document.querySelectorAll('.tts-note').forEach((n) => { n.hidden = !on; n.textContent = VM.t('no_tts'); });

  // /* Resolves true if spoken, false if no suitable voice (the text is always visible on screen anyway). */
  // V.speak = async function (text) {
  //   if (!V.ttsSupported || !text) { showNote(true); return false; }
  //   if (!voices.length) { await new Promise((r) => setTimeout(r, 600)); loadVoices(); }
  //   const voice = V.findVoice();
  //   if (!voice) { showNote(true); return false; }
  //   showNote(false);
  //   return new Promise((resolve) => {
  //     speechSynthesis.cancel();
  //     const u = new SpeechSynthesisUtterance(text);
  //     u.voice = voice; u.lang = voice.lang; u.rate = 0.95;
  //     const guard = setTimeout(() => resolve(false), Math.max(5000, text.length * 150));
  //     u.onend = () => { clearTimeout(guard); resolve(true); };
  //     u.onerror = () => { clearTimeout(guard); resolve(false); };
  //     speechSynthesis.speak(u);
  //   });
  // };
  // V.stopSpeaking = () => { if (V.ttsSupported) speechSynthesis.cancel(); };
  /* Speech output order: 1) a voice installed in the browser, 2) server-generated audio (gTTS) so Telugu/Hindi work on any device. */
  let speakTok = 0, curAudio = null, voicesWaited = false, serverTtsDown = false;
  const ttsUrls = new Map();
  const stopAudio = () => { if (curAudio) { try { curAudio.pause(); } catch (e) { /* ignore */ } curAudio = null; } };

  function browserSpeak(text, voice) {
    return new Promise((resolve) => {
      speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.voice = voice; u.lang = voice.lang; u.rate = 0.95;
      const guard = setTimeout(() => resolve(false), Math.max(5000, text.length * 150));
      u.onend = () => { clearTimeout(guard); resolve(true); };
      u.onerror = () => { clearTimeout(guard); resolve(false); };
      speechSynthesis.speak(u);
    });
  }

  async function serverSpeak(text, my) {
    if (serverTtsDown) return false;
    const key = VM.lang + '|' + text;
    let url = ttsUrls.get(key);
    if (!url) {
      let res;
      try {
        res = await fetch('/api/speech/tts', { method: 'POST', credentials: 'same-origin',
          headers: { 'X-CSRF-Token': VM.csrf(), 'Content-Type': 'application/json' },
          body: JSON.stringify({ text: text, language: VM.lang }) });
      } catch (e) { return false; }
      if (!res.ok) { if (res.status === 503) serverTtsDown = true; return false; }
      url = URL.createObjectURL(await res.blob());
      if (ttsUrls.size > 40) { const first = ttsUrls.keys().next().value; URL.revokeObjectURL(ttsUrls.get(first)); ttsUrls.delete(first); }
      ttsUrls.set(key, url);
    }
    if (my !== speakTok) return false;
    return new Promise((resolve) => {
      stopAudio();
      const a = new Audio(url); curAudio = a;
      const done = (ok) => { if (curAudio === a) curAudio = null; resolve(ok); };
      a.onended = () => done(true); a.onerror = () => done(false);
      a.play().catch(() => done(false));
    });
  }

  V.speak = async function (text) {
    if (!text) return false;
    const my = ++speakTok;
    stopAudio();
    if (V.ttsSupported) {
      if (!voices.length && !voicesWaited) { voicesWaited = true; await new Promise((r) => setTimeout(r, 600)); loadVoices(); }
      const voice = V.findVoice();
      if (voice) { showNote(false); return browserSpeak(text, voice); }
    }
    const ok = await serverSpeak(String(text).slice(0, 300), my);
    if (my === speakTok) showNote(!ok);
    return ok;
  };
  V.stopSpeaking = () => { speakTok++; stopAudio(); if (V.ttsSupported) speechSynthesis.cancel(); };
  /* ---------- recording (MediaRecorder) with silence auto-stop ---------- */
  V.startRecording = function (opt) {
    opt = Object.assign({ maxMs: 15000, silenceMs: 1600, noSpeechMs: 7000, onLevel: null }, opt || {});
    const ctl = { _stop: null, _pre: null, stop() { this._stop ? this._stop(false) : (this._pre = 'stop'); },
      cancel() { this._stop ? this._stop(true) : (this._pre = 'cancel'); } };
    ctl.promise = (async () => {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.MediaRecorder) throw new VM.Error('mic_unsupported');
      let stream;
      try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
      catch (e) { throw new VM.Error(e && (e.name === 'NotAllowedError' || e.name === 'SecurityError') ? 'mic_denied' : 'mic_none'); }
      const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4']
        .find((m) => MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(m)) || '';
      const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      const chunks = [];
      rec.ondataavailable = (e) => { if (e.data && e.data.size) chunks.push(e.data); };
      let actx = null, analyser = null, data = null;
      try {
        actx = new (window.AudioContext || window.webkitAudioContext)();
        const src = actx.createMediaStreamSource(stream);
        analyser = actx.createAnalyser(); analyser.fftSize = 1024; src.connect(analyser);
        data = new Uint8Array(analyser.fftSize);
      } catch (e) { analyser = null; }
      return new Promise((resolve) => {
        let finished = false, discard = false, heard = false, quietSince = null;
        const t0 = Date.now();
        const timer = setInterval(() => {
          let rms = 0;
          if (analyser) {
            analyser.getByteTimeDomainData(data);
            let s = 0; for (let i = 0; i < data.length; i++) { const x = (data[i] - 128) / 128; s += x * x; }
            rms = Math.sqrt(s / data.length);
          }
          if (opt.onLevel) opt.onLevel(rms);
          const el = Date.now() - t0;
          if (rms > 0.03) { heard = true; quietSince = null; }
          else if (heard) { quietSince = quietSince || Date.now(); if (Date.now() - quietSince > opt.silenceMs) finish(false); }
          if (!heard && el > opt.noSpeechMs) finish(false);
          if (el > opt.maxMs) finish(false);
        }, 100);
        function finish(d) {
          if (finished) return; finished = true; discard = d; clearInterval(timer);
          if (rec.state !== 'inactive') rec.stop();
        }
        rec.onstop = () => {
          stream.getTracks().forEach((t) => t.stop());
          if (actx) actx.close().catch(() => {});
          resolve(discard ? null : new Blob(chunks, { type: rec.mimeType || mime || 'audio/webm' }));
        };
        ctl._stop = finish;
        rec.start(250);
        if (ctl._pre) finish(ctl._pre === 'cancel');
      });
    })();
    return ctl;
  };

  /* Send audio to Flask (-> Groq Whisper). Throws VM.Error with a code the UI translates. */
  V.transcribe = async function (blob, purpose) {
    if (!blob || blob.size < 1200) throw new VM.Error('stt_empty');
    const ext = blob.type.includes('ogg') ? 'ogg' : blob.type.includes('mp4') ? 'mp4' : 'webm';
    const fd = new FormData();
    fd.append('audio', blob, 'speech.' + ext); fd.append('purpose', purpose); fd.append('language', VM.lang);
    return VM.api('/api/speech/transcribe', { method: 'POST', form: fd });
  };

  V.setStatus = function (el, state, text) {
    if (!el) return;
    el.dataset.state = state;
    el.textContent = text || VM.t('st_' + state);
  };

  /* ================= Dashboard assistant ================= */
  VM.assistant = {};
  VM.assistant.init = function () {
    const $ = (id) => document.getElementById(id);
    const mic = $('aMic'), status = $('aStatus'), transcript = $('aTranscript'), reply = $('aReply'),
      card = $('aConfirm'), input = $('aText'), sendBtn = $('aSend');
    let ctx = null, rec = null, token = 0;

    const setS = (s, t) => V.setStatus(status, s, t);
    const hideCard = () => { card.hidden = true; card.innerHTML = ''; };
    function show(text, nodes) {
      reply.hidden = false; reply.textContent = text;
      if (nodes) reply.appendChild(nodes);
    }
    function listNode(items) {
      const ul = document.createElement('ul'); ul.className = 'mini';
      items.forEach((i) => { const li = document.createElement('li'); li.innerHTML = i; ul.appendChild(li); });
      return ul;
    }
    function fail(e) {
      const m = VM.errMsg(e);
      setS('error', m); show(m); V.speak(m);
    }

    async function listen(purpose, o) {
      if (rec) return null;
      V.stopSpeaking();
      setS('listening'); mic.classList.add('listening'); mic.setAttribute('aria-label', VM.t('tap_stop'));
      rec = await V.startRecording(Object.assign({ onLevel: (l) => mic.style.setProperty('--lvl', Math.min(1, l * 8)) }, o || {}));
      try {
        const blob = await rec.promise;
        rec = null;
        if (!blob) return null;
        setS('processing');
        return await V.transcribe(blob, purpose);
      } finally {
        rec = null; mic.classList.remove('listening'); mic.style.removeProperty('--lvl');
        mic.setAttribute('aria-label', VM.t('tap_speak'));
      }
    }

    async function micClick() {
      if (rec) { rec.stop(); return; }
      token++; hideCard();
      try {
        const r = await listen('assistant', { maxMs: 20000 });
        if (!r) { setS('idle'); return; }
        transcript.hidden = false;
        transcript.innerHTML = `<strong>${VM.esc(VM.t('a_you_said'))}:</strong> ${VM.esc(r.text)} <span class="muted">${VM.esc(VM.t('a_edit_send'))}</span>`;
        input.value = r.text;
        await submit(r.text);
      } catch (e) { fail(e); }
    }

    async function submit(text) {
      text = (text || '').trim();
      if (!text) return;
      token++; hideCard(); setS('processing');
      try {
        const r = await VM.api('/api/assistant/query', { method: 'POST', body: { text, context: ctx } });
        await handle(r);
      } catch (e) { fail(e); }
    }

    async function handle(r) {
      if (r.status === 'confirm') { ctx = null; return renderConfirm(r); }
      if (r.status === 'clarify') {
        ctx = r.context && Object.keys(r.context).length ? r.context : null;
        const q = r.question || VM.say(r.key, r.params);
        setS('idle'); show(q);
        const spoken = await V.speak(q);
        if (spoken && ctx) micClick();                    // ask, then listen for the answer
        return;
      }
      ctx = null;
      if (r.status === 'refused') { const m = VM.t('refused'); setS('idle'); show(m); return void V.speak(m); }
      if (r.status === 'receipt') {
        setS('saved'); show(VM.t('receipt_ready')); V.speak(VM.t('receipt_ready'));
        return VM.receipts.showPdf(r.url, r.receipt_id);
      }
      if (r.status === 'need_gst_details') {
        setS('idle'); show(VM.t('need_gst')); V.speak(VM.t('need_gst'));
        return VM.receipts.open(r.transaction_id, { gst: true });
      }
      const msg = r.text || VM.say(r.key, r.params);
      let nodes = null;
      if (r.items) nodes = listNode(r.items.map((i) => `${VM.esc(i.name)}: <strong>${VM.esc(i.amount)}</strong>`));
      if (r.transactions) nodes = listNode(r.transactions.map((t) => `${VM.esc(t.date_display)} · ${VM.esc(VM.t('tx_' + t.type))} · ${VM.esc(t.customer_name || t.description || '')} · <strong>${VM.esc(t.amount)}</strong>`));
      setS('idle'); show(msg, nodes); V.speak(msg);
    }

    function renderConfirm(r) {
      const d = r.draft, my = ++token;
      const text = VM.t('cf_' + d.type, { amount: d.amount, customer: d.customer || '', received: d.received, credit: d.credit || '' });
      setS('confirm');
      show(text + ' ' + VM.t('cf_save_q'));
      const warn = d.warnings.map((w) => `<li class="warn">${VM.esc(VM.t('w_' + w.code, w.params))}</li>`).join('') +
        (d.method_assumed ? `<li class="warn">${VM.esc(VM.t('w_assumed'))}</li>` : '');
      const methodSel = d.can_change_method
        ? `<label class="fld"><span>${VM.esc(VM.t('cf_method'))}</span><select id="cfMethod" class="in"><option value="cash"${d.method === 'cash' ? ' selected' : ''}>${VM.esc(VM.t('m_cash'))}</option><option value="upi"${d.method === 'upi' ? ' selected' : ''}>${VM.esc(VM.t('m_upi'))}</option></select></label>` : '';
      card.hidden = false;
      card.innerHTML = `<h3>${VM.esc(VM.t('tx_' + d.type))}: ${VM.esc(d.amount)}</h3>` +
        `<ul class="facts">${d.customer ? `<li>${VM.esc(d.customer)}</li>` : ''}${d.description ? `<li>${VM.esc(d.description)}</li>` : ''}<li>${VM.esc(d.date)}</li>${warn}</ul>` +
        methodSel +
        `<div class="row"><button class="btn primary lg" id="cfSave">${VM.esc(VM.t('cf_save'))}</button><button class="btn ghost lg" id="cfCancel">${VM.esc(VM.t('cancel'))}</button></div>`;
      const gone = () => my !== token;
      const save = async () => {
        if (gone()) return; token++;
        const btn = $('cfSave'); if (btn) btn.disabled = true;
        const sel = $('cfMethod');
        try {
          const out = await VM.api('/api/transactions/confirm', { method: 'POST', body: { draft_id: r.draft_id, payment_method: sel ? sel.value : null } });
          const t = out.transaction;
          let m = VM.t('saved_msg', { text: `${VM.t('tx_' + t.type)} ${t.amount}` });
          if (out.balance && t.customer_name) m += ' ' + VM.t('saved_bal', { name: t.customer_name, balance: out.balance });
          hideCard(); setS('saved'); show(m); V.speak(m);
          if (VM.dashboard) VM.dashboard.refresh();
        } catch (e) { if (btn) btn.disabled = false; if (e.code === 'draft') hideCard(); fail(e); }
      };
      const cancel = async () => {
        token++;
        try { await VM.api('/api/transactions/cancel', { method: 'POST', body: { draft_id: r.draft_id } }); } catch (e) { /* draft expires by itself */ }
        hideCard(); setS('idle'); const m = VM.t('cancelled'); show(m); V.speak(m);
      };
      $('cfSave').onclick = save; $('cfCancel').onclick = cancel;
      $('cfSave').focus();
      // Voice confirmation: after reading the question aloud, listen once for yes / no. Buttons always work too.
      (async () => {
        const spoken = await V.speak(text + ' ' + VM.t('cf_save_q'));
        if (!spoken || gone() || rec) return;
        try {
          const ans = await listen('confirm', { maxMs: 8000, noSpeechMs: 6000 });
          if (gone()) return;
          if (ans && ans.value === 'yes') save(); else if (ans && ans.value === 'no') cancel(); else setS('confirm');
        } catch (e) { if (!gone()) setS('confirm'); }
      })();
    }

    mic.addEventListener('click', micClick);
    sendBtn.addEventListener('click', () => submit(input.value));
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); submit(input.value); } });
    setS('idle');
    
  };
})();
