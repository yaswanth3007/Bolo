(() => {
  'use strict';

  const B = window.BoloBill;
  const $ = (sel, el = document) => el.querySelector(sel);
  const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const money = (n) => `₹${B.fmtMoney(n)}`;
  const PAY_LABEL = { cash: 'Cash', upi: 'UPI', card: 'Card', khata: 'Khata' };
  const UNIT_WORD = { kg: 'kilo', litre: 'litre', packet: 'packet', piece: 'piece', bunch: 'bunch', bottle: 'bottle', box: 'box' };
  const EXAMPLES = {
    'te-IN': ['రెండు కిలోల చక్కెర, ఒక లీటర్ నూనె', 'అర కిలో పప్పు', 'ఒక డజను గుడ్లు', 'నూనె తీసేయి', '250 ఫైనల్', 'అంతే', 'UPI'],
    'hi-IN': ['दो किलो चीनी, एक लीटर तेल', 'आधा किलो मटर', '20 रुपये का धनिया', 'तेल हटाओ', '150 फाइनल', 'बस', 'कैश'],
    'en-IN': ['2 kilo sugar, 1 litre oil', 'half kilo dal', 'a dozen eggs', 'remove the oil', '250 final', 'done', 'paid by UPI'],
  };
  const TOTAL_PHRASE = {
    'te-IN': (a) => `మొత్తం ${a} రూపాయలు`,
    'hi-IN': (a) => `कुल ${a} रुपये`,
    'en-IN': (a) => `Total ${a} rupees`,
  };

  const state = B.newState();
  let lang = 'te-IN';
  let config = { shop_name: $('#shopName').textContent, ai_parsing: 'key not set' };
  let receiptBill = null;
  let chain = Promise.resolve();
  let misses = 0;                       // failed tries in a row, for the top-three guesses
  const params = new URLSearchParams(location.search);
  // A bill with nothing added for 5 minutes finishes itself. ?autofinish=20 shortens it to 20 seconds for a demo.
  const AUTO_FINISH_MS = (Number(params.get('autofinish')) || 300) * 1000;
  let autoTimer = null;
  let autoSig = '';

  // ------------------------------------------------------------ helpers --

  let toastTimer;
  function toast(text, tone = '') {
    const el = $('#toast');
    el.textContent = text;
    el.className = `toast is-on${tone ? ` is-${tone}` : ''}`;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.className = 'toast'; }, 3600);
  }
  const showError = (err) => toast(err && err.message ? err.message : 'Something went wrong. Try again.', 'warn');

  async function api(path, { method = 'GET', body } = {}) {
    const res = await fetch(path, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) {
      let detail = `The server said ${res.status}.`;
      try { const j = await res.json(); if (typeof j.detail === 'string') detail = j.detail; } catch (_) { /* keep default */ }
      throw new Error(detail);
    }
    return res.json();
  }

  let audioCtx = null;
  function chime() {
    try {
      audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
      const t = audioCtx.currentTime;
      const o = audioCtx.createOscillator();
      const g = audioCtx.createGain();
      o.type = 'sine';
      o.frequency.setValueAtTime(880, t);
      o.frequency.exponentialRampToValueAtTime(1320, t + 0.09);
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(0.16, t + 0.015);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.16);
      o.connect(g).connect(audioCtx.destination);
      o.start(t);
      o.stop(t + 0.17);
    } catch (_) { /* sound is optional */ }
  }

  const titleCase = (s) => s.replace(/(^|\s)(\p{L})/gu, (m, sp, ch) => sp + ch.toUpperCase());
  const fmtDateTime = (iso) => new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' });

  // --------------------------------------------------------- utterances --

  function handleUtterance(text, source) {
    const clean = (text || '').trim();
    if (!clean) return;
    chain = chain.then(() => processUtterance(clean, source)).catch(showError);
  }

  async function processUtterance(text, source) {
    logHeard(text, source);
    const res = await api('/api/parse', { method: 'POST', body: { text, lang } });
    const missed = res.actions.every((a) => a.type === 'not_understood');
    if (missed) {
      misses += 1;
      if (misses >= 2) { await showGuesses(text); render(); return; }
    } else {
      misses = 0;
      hideGuesses();
    }
    for (const action of res.actions) await runEvents(B.apply(state, action));
    render();
  }

  // ------------------------------------------------- top-three guesses --

  async function showGuesses(text) {
    const res = await api('/api/suggest', { method: 'POST', body: { text, lang } });
    const box = $('#guesses');
    if (!res.suggestions.length) {
      hideGuesses();
      toast('Still didn’t catch that. Type it below, or add it on the Price list tab.', 'warn');
      return;
    }
    box.innerHTML = `<p class="guesses-title">Did you mean one of these?</p>${res.suggestions.map((g) =>
      `<button type="button" class="guess" data-id="${g.item_id}">${esc(g.name)}${g.local_name ? ` <span class="local">${esc(g.local_name)}</span>` : ''}</button>`).join('')}
      <button type="button" class="guess quiet" data-id="">None of these</button>`;
    box.dataset.items = JSON.stringify(res.suggestions);
    box.hidden = false;
    toast('Didn’t catch that twice. Tap the right item, or type it below.', 'warn');
  }

  function hideGuesses() {
    const box = $('#guesses');
    box.hidden = true;
    box.innerHTML = '';
  }

  // -------------------------------------------------------- auto-finish --

  function armAutoFinish() {
    const b = state.bill;
    const sig = JSON.stringify([b.status, b.lines.map((l) => [l.key, l.qty, l.status]), b.agreedFinal, b.discount,
      state.priceQueue.length]);
    if (sig === autoSig) return;
    autoSig = sig;
    clearTimeout(autoTimer);
    if (b.status !== 'open' || !b.lines.length) return;
    autoTimer = setTimeout(() => {
      chain = chain.then(async () => {
        if (state.bill.status !== 'open' || !state.bill.lines.length) return;
        if (B.canFinalise(state)) {
          await finalise(true);
        } else {
          const p = B.pendingLine(state.bill);
          toast(p ? `Bill still open: check ${p.name} to finish it` : 'Bill still open: say the price of the new item', 'warn');
        }
        render();
      }).catch(showError);
    }, AUTO_FINISH_MS);
  }

  function dispatch(action) {
    chain = chain.then(async () => { await runEvents(B.apply(state, action)); render(); }).catch(showError);
  }

  async function runEvents(events) {
    for (const ev of events) {
      switch (ev.type) {
        case 'toast': toast(ev.text, ev.tone); break;
        case 'chime': chime(); break;
        case 'ask_price': toast(`New item “${ev.name}”. Say its price per ${UNIT_WORD[ev.unit] || ev.unit}.`); break;
        case 'create_item': {
          const item = await api('/api/catalog', { method: 'POST', body: { name: titleCase(ev.name), unit: ev.unit, price: ev.price, aliases: [ev.name] } });
          B.apply(state, { type: 'add', item_id: item.id, name: item.name, local_name: '', qty: ev.qty, unit: item.unit, price: item.price, status: 'ok' });
          chime();
          toast(`Added ${item.name} to the price list at ${money(item.price)} per ${UNIT_WORD[item.unit] || item.unit}`);
          break;
        }
        case 'finalise': await finalise(); break;
        case 'payment': await tagPayment(ev.method); break;
        case 'speak_total': speakTotal(); break;
        // End-of-day report hook: see MERGE.md, step 4.
        case 'show_summary': toast('Today’s sales report isn’t added to this version yet.'); break;
        default: break;
      }
    }
  }

  async function finalise(auto = false) {
    const b = state.bill;
    const reopened = Boolean(b.id);
    const saved = await api(reopened ? `/api/bills/${b.id}` : '/api/bills', {
      method: reopened ? 'PUT' : 'POST',
      body: {
        lines: b.lines.map((l) => ({ item_id: l.itemId, name: l.name, local_name: l.localName, qty: l.qty, unit: l.unit, price: l.price })),
        agreed_final: b.agreedFinal,
        discount: b.discount || 0,
        payment: b.payment,
        language: lang,
      },
    });
    B.markFinal(state, saved);
    hideGuesses();
    toast(auto ? `Nothing added for ${Math.round(AUTO_FINISH_MS / 60000) || 1} min, so bill ${saved.bill_no} was finished and saved`
      : `Bill ${saved.bill_no} ${reopened ? 'updated' : 'finished'} and saved`);
    openReceipt(saved);
  }

  async function tagPayment(method) {
    const b = state.bill;
    if (b.status === 'final' && b.id) {
      const saved = await api(`/api/bills/${b.id}`, { method: 'PATCH', body: { payment: method } });
      if (receiptBill && receiptBill.id === saved.id) openReceipt(saved, false);
    }
    toast(`Paid by ${PAY_LABEL[method]}`);
  }

  function logHeard(text, source) {
    const li = document.createElement('li');
    li.innerHTML = `<span class="src">${source === 'voice' ? 'Said' : 'Typed'}</span> ${esc(text)}`;
    const list = $('#heard');
    list.prepend(li);
    while (list.children.length > 5) list.lastElementChild.remove();
  }

  // ------------------------------------------------------------- render --

  function promptText() {
    const b = state.bill;
    if (state.priceQueue.length) {
      const q = state.priceQueue[0];
      return `“${q.name}” isn’t on the price list yet. Say its price per ${UNIT_WORD[q.unit] || q.unit}, like “40 rupees”.`;
    }
    const p = B.pendingLine(b);
    if (p) return `Check ${p.name}${p.note ? ` (${p.note})` : ''}. Say “haan”, tap the right item, or say “no” to remove it.`;
    if (b.status === 'final') return `Bill ${b.billNo} is finished. Tag the payment, or start reading the next customer’s list.`;
    if (!b.lines.length) return listening ? 'Listening. Read out the customer’s list.' : 'Tap the mic and read out the customer’s list.';
    return 'Keep reading the list. Say “done” when it’s finished.';
  }

  function lineHTML(l, final) {
    const unit = esc(B.unitShort(l.unit));
    const alts = !final && l.status === 'check' && l.alternatives.length
      ? `<span class="alts">${l.alternatives.map((a) => `<button type="button" class="alt" data-act="swap" data-key="${l.key}" data-alt="${a.item_id}">It’s ${esc(a.name)}</button>`).join('')}</span>`
      : '';
    const qty = final
      ? `<span>${esc(B.fmtQty(l.qty, l.unit))}</span>`
      : `<input type="number" inputmode="decimal" min="0" step="any" value="${+l.qty.toFixed(3)}" data-key="${l.key}" aria-label="Quantity of ${esc(l.name)}"><span class="unit">${unit}</span>`;
    const ctl = final ? '' : `${l.status === 'check' ? `<button type="button" class="icon ok" data-act="confirm" data-key="${l.key}" aria-label="Confirm ${esc(l.name)}">✓</button>` : ''}<button type="button" class="icon" data-act="remove" data-key="${l.key}" aria-label="Remove ${esc(l.name)}">✕</button>`;
    return `<li class="line is-${l.status}">
      <div class="line-name"><span class="name">${esc(l.name)}</span>${l.localName ? ` <span class="local">${esc(l.localName)}</span>` : ''}${l.note ? `<span class="note">${esc(l.note)}</span>` : ''}${alts}</div>
      <div class="line-qty">${qty}</div>
      <div class="line-rate">${money(l.price)} / ${unit}</div>
      <div class="line-amt">${money(B.lineAmount(l))}</div>
      <div class="line-ctl">${ctl}</div>
    </li>`;
  }

  function render() {
    const b = state.bill;
    const t = B.totals(b);
    const final = b.status === 'final';
    $('#billTitle').textContent = final ? `Bill ${b.billNo}` : b.billNo ? `Bill ${b.billNo}, reopened` : 'New bill';
    const st = $('#billStatus');
    st.textContent = final ? 'Finished' : 'Open';
    st.classList.toggle('is-final', final);
    $('#lines').innerHTML = b.lines.map((l) => lineHTML(l, final)).join('');
    $('#emptyBill').hidden = b.lines.length > 0;
    $('#subtotal').textContent = money(t.subtotal);
    $('#discountRow').hidden = !(t.discount > 0);
    $('#discount').textContent = `−${money(t.discount)}`;
    $('#total').textContent = money(t.final);
    $$('.pay-btn').forEach((btn) => {
      const on = b.payment === btn.dataset.pay;
      btn.classList.toggle('is-on', on);
      btn.setAttribute('aria-pressed', String(on));
    });
    $('#doneBtn').disabled = !B.canFinalise(state);
    $('#receiptBtn').hidden = !final;
    $('#cancelBtn').disabled = final || !b.lines.length;
    $('#prompt').textContent = promptText();
    armAutoFinish();
  }

  function renderExamples() {
    $('#examples').innerHTML = EXAMPLES[lang].map((e) => `<button type="button" class="chip-btn">${esc(e)}</button>`).join('');
  }

  // ------------------------------------------------------------ receipt --

  function receiptHTML(b) {
    const lines = b.lines.map((l) => `
      <div class="r-line">
        <div class="r-name">${esc(l.name)}${l.local_name ? ` <span>${esc(l.local_name)}</span>` : ''}</div>
        <div class="r-calc"><span>${esc(B.fmtQty(l.qty, l.unit))} × ${money(l.price)}</span><span>${money(l.amount)}</span></div>
      </div>`).join('');
    return `<div class="receipt">
      <p class="r-shop">${esc(config.shop_name)}</p>
      <p class="r-meta">Bill ${esc(b.bill_no)}<br>${esc(fmtDateTime(b.created_at))}</p>
      <div class="r-rule"></div>${lines}<div class="r-rule"></div>
      <div class="r-row"><span>Subtotal</span><span>${money(b.subtotal)}</span></div>
      ${b.discount > 0 ? `<div class="r-row"><span>Discount</span><span>−${money(b.discount)}</span></div>` : ''}
      <div class="r-row r-total"><span>Total</span><span>${money(b.final_amount)}</span></div>
      <div class="r-row"><span>Paid by</span><span>${esc(PAY_LABEL[b.payment] || 'Not tagged yet')}</span></div>
      <div class="r-rule"></div>
      <p class="r-foot">Billed by voice with Bolo. Thank you, visit again.</p>
    </div>`;
  }

  function openReceipt(bill, show = true) {
    receiptBill = bill;
    $('#receiptBody').innerHTML = receiptHTML(bill);
    const d = $('#receiptDialog');
    if (show && !d.open) d.showModal();
  }

  async function openSavedReceipt(id) { if (id) openReceipt(await api(`/api/bills/${id}`)); }

  // -------------------------------------------------------------- voice --

  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  let rec = null;
  let listening = false;
  let paused = false;

  function setMicUI() {
    const m = $('#mic');
    m.classList.toggle('is-live', listening);
    m.setAttribute('aria-pressed', String(listening));
    $('#micLabel').textContent = listening ? 'Listening. Tap to stop' : 'Tap to speak';
    $('#prompt').textContent = promptText();
  }

  function startRec() {
    rec = new SR();
    rec.lang = lang;
    rec.continuous = true;
    rec.interimResults = true;
    rec.onresult = (e) => {
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const r = e.results[i];
        if (r.isFinal) handleUtterance(r[0].transcript, 'voice');
        else interim += r[0].transcript;
      }
      $('#interim').textContent = interim;
    };
    rec.onerror = (e) => {
      const stop = (msg) => { listening = false; setMicUI(); toast(msg, 'warn'); };
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed') stop('The microphone is blocked. Allow it from the icon in the address bar, or type instead.');
      else if (e.error === 'network') stop('Speech recognition needs an internet connection. You can type instead.');
      else if (e.error === 'language-not-supported') stop('This browser can’t recognise that language. Pick another, or type instead.');
    };
    rec.onend = () => {
      $('#interim').textContent = '';
      if (listening && !paused) setTimeout(() => { if (listening && !paused) { try { rec.start(); } catch (_) { /* already running */ } } }, 250);
    };
    try { rec.start(); } catch (_) { /* already running */ }
  }

  function startListening() {
    if (!SR) { toast('Speaking works in Chrome or Edge. You can type the list instead.', 'warn'); return; }
    listening = true;
    paused = false;
    setMicUI();
    startRec();
  }

  function stopListening() {
    listening = false;
    setMicUI();
    try { if (rec) rec.stop(); } catch (_) { /* already stopped */ }
  }

  function pauseListening() { if (listening && rec) { paused = true; try { rec.stop(); } catch (_) { /* fine */ } } }
  function resumeListening() { if (paused) { paused = false; if (listening) startRec(); } }

  function speakTotal() {
    const amount = B.fmtMoney(B.totals(state.bill).final);
    toast(`Total ${money(B.totals(state.bill).final)}`);
    if (!('speechSynthesis' in window)) return;
    const voices = speechSynthesis.getVoices();
    let useLang = lang;
    let voice = voices.find((v) => v.lang === lang) || voices.find((v) => v.lang && v.lang.startsWith(lang.slice(0, 2)));
    if (!voice && lang !== 'en-IN') {
      useLang = 'en-IN';
      voice = voices.find((v) => v.lang === 'en-IN') || voices.find((v) => v.lang && v.lang.startsWith('en'));
    }
    const u = new SpeechSynthesisUtterance(TOTAL_PHRASE[useLang](amount));
    u.lang = useLang;
    if (voice) u.voice = voice;
    pauseListening();
    u.onend = resumeListening;
    u.onerror = resumeListening;
    speechSynthesis.cancel();
    speechSynthesis.speak(u);
  }

  // --------------------------------------------------------------- tabs --

  function showTab(name) {
    $$('.tab').forEach((t) => {
      const on = t.dataset.tab === name;
      t.classList.toggle('is-active', on);
      t.setAttribute('aria-selected', String(on));
    });
    $$('.view').forEach((v) => { v.hidden = v.id !== `view-${name}`; });
    if (name === 'prices') loadCatalog().catch(showError);
  }

  async function loadCatalog() {
    const items = await api('/api/catalog');
    $('#priceRows').innerHTML = items.map((it) => {
      const local = [it.te_name, it.hi_name].filter(Boolean).map((n) => ` <span class="local">${esc(n)}</span>`).join('');
      const more = it.aliases.length > 6 ? ` and ${it.aliases.length - 6} more` : '';
      return `<tr><td><strong>${esc(it.name)}</strong>${local}</td><td class="aliases">${esc(it.aliases.slice(0, 6).join(', '))}${more}</td>
        <td>${esc(UNIT_WORD[it.unit] || it.unit)}</td>
        <td class="num"><input type="number" min="0.5" step="0.5" value="${it.price}" data-id="${it.id}" aria-label="Price of ${esc(it.name)}"></td></tr>`;
    }).join('');
  }

  // ------------------------------------------------------------- events --

  $('#mic').addEventListener('click', () => { chime(); if (listening) stopListening(); else startListening(); });

  $('#lang').addEventListener('change', (e) => {
    lang = e.target.value;
    renderExamples();
    if (listening) { pauseListening(); setTimeout(resumeListening, 300); }
  });

  $('#typeForm').addEventListener('submit', (e) => {
    e.preventDefault();
    const input = $('#typed');
    handleUtterance(input.value, 'typed');
    input.value = '';
  });

  $('#examples').addEventListener('click', (e) => {
    const chip = e.target.closest('.chip-btn');
    if (chip) handleUtterance(chip.textContent, 'typed');
  });

  $('#lines').addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-act]');
    if (!btn) return;
    const k = Number(btn.dataset.key);
    if (btn.dataset.act === 'confirm') B.confirmLine(state, k);
    if (btn.dataset.act === 'remove') B.removeByKey(state, k);
    if (btn.dataset.act === 'swap') B.swapLine(state, k, Number(btn.dataset.alt));
    render();
  });

  $('#lines').addEventListener('change', (e) => {
    const input = e.target.closest('input[data-key]');
    if (!input) return;
    const v = parseFloat(input.value);
    if (v > 0) B.setQty(state, Number(input.dataset.key), v);
    render();
  });

  $('#guesses').addEventListener('click', (e) => {
    const btn = e.target.closest('.guess');
    if (!btn) return;
    const pick = JSON.parse($('#guesses').dataset.items || '[]').find((g) => String(g.item_id) === btn.dataset.id);
    hideGuesses();
    misses = 0;
    if (pick) dispatch({ type: 'add', ...pick, qty: 1, status: 'ok' });
  });

  $('#doneBtn').addEventListener('click', () => dispatch({ type: 'done' }));
  $('#cancelBtn').addEventListener('click', () => dispatch({ type: 'cancel' }));
  $('#newBtn').addEventListener('click', () => dispatch({ type: 'new_bill' }));
  $('#receiptBtn').addEventListener('click', () => openSavedReceipt(state.bill.id).catch(showError));
  $$('.pay-btn').forEach((btn) => btn.addEventListener('click', () => dispatch({ type: 'payment', method: btn.dataset.pay })));

  $('#closeReceipt').addEventListener('click', () => $('#receiptDialog').close());
  $('#printBtn').addEventListener('click', () => {
    $('#printArea').innerHTML = receiptHTML(receiptBill);
    $('#receiptDialog').close();
    document.body.classList.add('printing');
    window.print();
  });
  window.addEventListener('afterprint', () => document.body.classList.remove('printing'));

  $$('.tab').forEach((t) => t.addEventListener('click', () => showTab(t.dataset.tab)));

  $('#priceRows').addEventListener('change', async (e) => {
    const input = e.target.closest('input[data-id]');
    const v = input ? parseFloat(input.value) : NaN;
    if (!(v > 0)) return;
    try {
      const it = await api(`/api/catalog/${input.dataset.id}`, { method: 'PUT', body: { price: v } });
      toast(`${it.name} is now ${money(it.price)} per ${UNIT_WORD[it.unit] || it.unit}`);
    } catch (err) { showError(err); }
  });

  $('#addItemForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    try {
      const it = await api('/api/catalog', {
        method: 'POST',
        body: { name: f.get('name'), unit: f.get('unit'), price: Number(f.get('price')), aliases: String(f.get('aliases') || '').split(',').map((s) => s.trim()).filter(Boolean) },
      });
      e.target.reset();
      await loadCatalog();
      toast(`Added ${it.name} to the price list`);
    } catch (err) { showError(err); }
  });

  // --------------------------------------------------------------- start --

  async function init() {
    renderExamples();
    render();
    $('#voiceStatus').textContent = SR ? 'Voice ready' : 'Voice needs Chrome or Edge';
    try {
      config = await api('/api/config');
      $('#shopName').textContent = config.shop_name;
      document.title = `${config.shop_name} – Bolo`;
      $('#aiStatus').textContent = config.ai_parsing === 'on' ? 'AI parsing on' : 'AI parsing: key not set';
    } catch (err) { showError(err); }
  }

  init();
})();
