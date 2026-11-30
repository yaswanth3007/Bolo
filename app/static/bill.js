/* Bill logic with no DOM access, so it can be tested in Node.
   apply(state, action) changes the bill and returns events for the screen. */
(function (root) {
  'use strict';

  const round2 = (n) => Math.round((Number(n) + Number.EPSILON) * 100) / 100;
  const UNIT_SHORT = { kg: 'kg', litre: 'L', packet: 'pkt', piece: 'pc', bunch: 'bunch', bottle: 'bottle', box: 'box' };
  const FRACTIONS = [[0.25, '¼'], [0.5, '½'], [0.75, '¾']];

  function newBill() {
    return { lines: [], status: 'open', agreedFinal: null, discount: 0, payment: null, id: null, billNo: null };
  }

  function newState() {
    return { bill: newBill(), priceQueue: [], seq: 0 };
  }

  function lineAmount(l) { return round2(l.qty * l.price); }

  function totals(bill) {
    const subtotal = round2(bill.lines.reduce((s, l) => s + lineAmount(l), 0));
    if (bill.agreedFinal != null) {
      return { subtotal, discount: round2(subtotal - bill.agreedFinal), final: round2(bill.agreedFinal) };
    }
    const discount = round2(Math.min(bill.discount || 0, subtotal));
    return { subtotal, discount, final: round2(subtotal - discount) };
  }

  function pendingLine(bill) { return bill.lines.find((l) => l.status === 'check') || null; }

  function canFinalise(state) {
    const b = state.bill;
    return b.status === 'open' && b.lines.length > 0 && !pendingLine(b) && state.priceQueue.length === 0;
  }

  function unitShort(unit) { return UNIT_SHORT[unit] || unit || ''; }

  function fmtMoney(n) {
    const v = round2(n || 0);
    const whole = Math.abs(v - Math.round(v)) < 0.005;
    return v.toLocaleString('en-IN', { minimumFractionDigits: whole ? 0 : 2, maximumFractionDigits: whole ? 0 : 2 });
  }

  function fmtQty(qty, unit) {
    const frac = (x) => FRACTIONS.find(([v]) => Math.abs(x - v) < 0.002);
    if ((unit === 'kg' || unit === 'litre') && qty < 1) {
      const f = frac(qty);
      if (f) return `${f[1]} ${unitShort(unit)}`;
      return `${Math.round(qty * 1000)} ${unit === 'kg' ? 'g' : 'ml'}`;
    }
    const whole = Math.floor(qty + 1e-9);
    const rest = qty - whole;
    const f = frac(rest);
    let num = String(+qty.toFixed(3));
    if (Math.abs(rest) < 0.002) num = String(whole);
    else if (f) num = `${whole}${f[1]}`;
    return `${num} ${unitShort(unit)}`;
  }

  function makeLine(state, a) {
    return {
      key: ++state.seq,
      itemId: a.item_id ?? null,
      name: a.name,
      localName: a.local_name || '',
      qty: Number(a.qty),
      unit: a.unit,
      price: Number(a.price),
      status: a.status || (a.confidence >= 0.85 ? 'ok' : 'check'),
      note: a.note || '',
      alternatives: a.alternatives || [],
      heard: a.heard || '',
    };
  }

  function findLine(bill, itemId) {
    for (let i = bill.lines.length - 1; i >= 0; i--) if (bill.lines[i].itemId === itemId) return bill.lines[i];
    return null;
  }

  function byKey(bill, key) { return bill.lines.find((l) => l.key === key) || null; }

  function removeLine(bill, line) { bill.lines = bill.lines.filter((l) => l !== line); }

  function swapTo(line, alt) {
    Object.assign(line, { itemId: alt.item_id, name: alt.name, localName: alt.local_name || '', price: Number(alt.price),
      unit: alt.unit, alternatives: [] });
  }

  function settle(line) { line.status = 'ok'; line.note = ''; line.alternatives = []; }

  function startNewIfFinal(state, events) {
    if (state.bill.status === 'final') {
      state.bill = newBill();
      state.priceQueue = [];
      events.push({ type: 'toast', text: 'Started a new bill' });
    }
  }

  function addLine(state, a, events) {
    startNewIfFinal(state, events);
    const bill = state.bill;
    const incoming = makeLine(state, a);
    const existing = incoming.itemId != null ? findLine(bill, incoming.itemId) : null;
    if (existing && existing.unit === incoming.unit) {
      existing.qty += incoming.qty;
      if (incoming.status === 'check') {
        Object.assign(existing, { status: 'check', note: incoming.note, alternatives: incoming.alternatives });
      }
    } else {
      bill.lines.push(incoming);
    }
    events.push({ type: 'chime' });
  }

  function editable(state, events) {
    if (state.bill.status === 'open') return true;
    events.push({ type: 'toast', text: 'This bill is finished. Start reading the next list for a new bill.' });
    return false;
  }

  function confirm(state, a, events) {
    const bill = state.bill;
    if (bill.status !== 'open') { events.push({ type: 'toast', text: 'Nothing to confirm' }); return; }
    let line = pendingLine(bill);
    if (a.item_id != null) {
      const direct = bill.lines.find((l) => l.status === 'check' && l.itemId === a.item_id);
      if (direct) line = direct;
      else if (line) {
        const alt = line.alternatives.find((x) => x.item_id === a.item_id);
        if (alt) swapTo(line, alt);
      }
    }
    if (!line) { events.push({ type: 'toast', text: 'Nothing to confirm' }); return; }
    settle(line);
    events.push({ type: 'chime' }, { type: 'toast', text: `Confirmed ${line.name}` });
  }

  function reject(state, a, events) {
    const bill = state.bill;
    if (!editable(state, events)) return;
    const line = pendingLine(bill);
    if (a.item_id != null) {
      const alt = line && line.alternatives.find((x) => x.item_id === a.item_id);
      if (alt) {
        swapTo(line, alt);
        settle(line);
        events.push({ type: 'chime' }, { type: 'toast', text: `Changed to ${alt.name}` });
        return;
      }
      const named = findLine(bill, a.item_id);
      if (named) { removeLine(bill, named); events.push({ type: 'toast', text: `Removed ${named.name}` }); return; }
      events.push({ type: 'toast', text: `${a.name} isn’t on this bill` });
      return;
    }
    if (!line) { events.push({ type: 'toast', text: 'Nothing waiting for a check' }); return; }
    removeLine(bill, line);
    events.push({ type: 'toast', text: `Removed ${line.name}` });
  }

  function apply(state, a) {
    const events = [];
    switch (a.type) {
      case 'add':
        addLine(state, a, events);
        break;
      case 'unknown_item':
        startNewIfFinal(state, events);
        state.priceQueue.push({ name: a.name, qty: Number(a.qty), unit: a.unit || 'piece' });
        events.push({ type: 'ask_price', name: a.name, unit: a.unit || 'piece' });
        break;
      case 'number':
        if (state.priceQueue.length) {
          const q = state.priceQueue.shift();
          events.push({ type: 'create_item', name: q.name, unit: q.unit, qty: q.qty, price: Number(a.value) });
        } else {
          events.push({ type: 'toast', text: `Heard ₹${fmtMoney(a.value)}. To set the bill amount, say “${fmtMoney(a.value)} final”.` });
        }
        break;
      case 'remove': {
        if (!editable(state, events)) break;
        const l = a.item_id != null ? findLine(state.bill, a.item_id) : null;
        if (l) { removeLine(state.bill, l); events.push({ type: 'toast', text: `Removed ${l.name}` }); }
        else events.push({ type: 'toast', text: `${a.name} isn’t on this bill` });
        break;
      }
      case 'remove_last': {
        if (!editable(state, events)) break;
        const l = state.bill.lines[state.bill.lines.length - 1];
        if (l) { removeLine(state.bill, l); events.push({ type: 'toast', text: `Removed ${l.name}` }); }
        else events.push({ type: 'toast', text: 'The bill is empty' });
        break;
      }
      case 'change': {
        const l = state.bill.status === 'open' && a.item_id != null ? findLine(state.bill, a.item_id) : null;
        if (l) {
          Object.assign(l, { qty: Number(a.qty), status: a.status === 'check' ? 'check' : 'ok', note: a.note || '' });
          events.push({ type: 'chime' }, { type: 'toast', text: `${l.name} is now ${fmtQty(l.qty, l.unit)}` });
        } else {
          addLine(state, a, events);
        }
        break;
      }
      case 'confirm':
        confirm(state, a, events);
        break;
      case 'reject':
        reject(state, a, events);
        break;
      case 'set_final': {
        if (state.bill.status !== 'open' || !state.bill.lines.length) {
          events.push({ type: 'toast', text: 'Add items before setting a final price' });
          break;
        }
        const { subtotal } = totals(state.bill);
        if (a.amount > subtotal) {
          events.push({ type: 'toast', text: `₹${fmtMoney(a.amount)} is more than the bill total of ₹${fmtMoney(subtotal)}. Say the final price again.`, tone: 'warn' });
          break;
        }
        state.bill.agreedFinal = round2(a.amount);
        state.bill.discount = 0;
        const off = round2(subtotal - a.amount);
        events.push({ type: 'toast', text: off > 0 ? `Final price ₹${fmtMoney(a.amount)}, discount ₹${fmtMoney(off)}` : `Final price ₹${fmtMoney(a.amount)}` });
        break;
      }
      case 'discount':
        if (!editable(state, events)) break;
        state.bill.discount = round2(a.amount);
        state.bill.agreedFinal = null;
        events.push({ type: 'toast', text: `Discount ₹${fmtMoney(a.amount)}` });
        break;
      case 'payment':
        state.bill.payment = a.method;
        events.push({ type: 'payment', method: a.method });
        break;
      case 'done': {
        const b = state.bill;
        const p = pendingLine(b);
        if (b.status === 'final') events.push({ type: 'toast', text: `Bill ${b.billNo} is already finished` });
        else if (!b.lines.length) events.push({ type: 'toast', text: 'The bill is empty' });
        else if (state.priceQueue.length) events.push({ type: 'toast', text: `Say the price of ${state.priceQueue[0].name} first`, tone: 'warn' });
        else if (p) events.push({ type: 'toast', text: `Check ${p.name} first: say “haan” or tap ✓`, tone: 'warn' });
        else events.push({ type: 'finalise' });
        break;
      }
      case 'cancel':
        if (state.bill.status === 'open' && (state.bill.lines.length || state.priceQueue.length)) {
          state.bill = newBill();
          state.priceQueue = [];
          events.push({ type: 'toast', text: 'Bill cancelled' });
        } else if (state.bill.status === 'final') {
          events.push({ type: 'toast', text: 'Finished bills stay in the records' });
        } else {
          events.push({ type: 'toast', text: 'Nothing to cancel' });
        }
        break;
      case 'reopen':
        if (state.bill.status === 'final') {
          state.bill.status = 'open';
          events.push({ type: 'toast', text: `Bill ${state.bill.billNo} reopened. Keep adding items, then say “done”.` });
        } else {
          events.push({ type: 'toast', text: 'This bill is already open' });
        }
        break;
      case 'new_bill':
        if (state.bill.status === 'open' && state.bill.lines.length) {
          events.push({ type: 'toast', text: 'Say “done” or “cancel bill” first' });
        } else {
          state.bill = newBill();
          state.priceQueue = [];
          events.push({ type: 'toast', text: 'New bill' });
        }
        break;
      case 'price_info':
        events.push({ type: 'toast', text: `${a.name}${a.local_name ? ` (${a.local_name})` : ''}: ₹${fmtMoney(a.price)} per ${unitShort(a.unit)}` });
        break;
      case 'how_much':
        events.push({ type: 'speak_total' });
        break;
      case 'summary':
        events.push({ type: 'show_summary' });
        break;
      default:
        events.push({ type: 'toast', text: 'Didn’t catch that. Try again, or type it below.', tone: 'warn' });
    }
    return events;
  }

  // Taps and edits on the bill itself.
  function confirmLine(state, key) { const l = byKey(state.bill, key); if (l && state.bill.status === 'open') settle(l); }
  function removeByKey(state, key) { const l = byKey(state.bill, key); if (l && state.bill.status === 'open') removeLine(state.bill, l); }
  function setQty(state, key, qty) { const l = byKey(state.bill, key); if (l && state.bill.status === 'open' && qty > 0) { l.qty = qty; settle(l); } }
  function swapLine(state, key, itemId) {
    const l = byKey(state.bill, key);
    const alt = l && l.alternatives.find((x) => x.item_id === itemId);
    if (alt && state.bill.status === 'open') { swapTo(l, alt); settle(l); }
  }

  function markFinal(state, saved) {
    Object.assign(state.bill, { status: 'final', id: saved.id, billNo: saved.bill_no });
  }

  const api = { newState, newBill, apply, totals, pendingLine, canFinalise, lineAmount, fmtMoney, fmtQty, unitShort,
    confirmLine, removeByKey, setQty, swapLine, markFinal };
  root.BoloBill = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
