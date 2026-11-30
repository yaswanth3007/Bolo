// Run with: node tests/bill.test.js
const assert = require('node:assert/strict');
const B = require('../app/static/bill.js');

const sugar = { type: 'add', item_id: 1, name: 'Sugar', qty: 2, unit: 'kg', price: 46, status: 'ok' };
const peas = {
  type: 'add', item_id: 12, name: 'Green peas', qty: 0.5, unit: 'kg', price: 80, status: 'check',
  note: 'Green peas or Tomato?', alternatives: [{ item_id: 11, name: 'Tomato', unit: 'kg', price: 40 }],
};
const types = (events) => events.map((e) => e.type);

let s = B.newState();
B.apply(s, sugar);
B.apply(s, { ...sugar, qty: 1 });
assert.equal(s.bill.lines.length, 1, 'same item merges into one line');
assert.equal(s.bill.lines[0].qty, 3);

B.apply(s, peas);
assert.deepEqual(types(B.apply(s, { type: 'done' })), ['toast'], 'done is blocked while an item is orange');
assert.equal(B.canFinalise(s), false);

B.apply(s, { type: 'confirm', item_id: 11 });
assert.equal(s.bill.lines[1].name, 'Tomato', '"haan tamatar" swaps to the alternative');
assert.equal(s.bill.lines[1].status, 'ok');
assert.equal(B.totals(s.bill).subtotal, 158);

assert.equal(B.apply(s, { type: 'set_final', amount: 200 })[0].tone, 'warn', 'a final price above the total is refused');
assert.equal(s.bill.agreedFinal, null);
B.apply(s, { type: 'set_final', amount: 150 });
assert.deepEqual(B.totals(s.bill), { subtotal: 158, discount: 8, final: 150 });

B.apply(s, { type: 'payment', method: 'upi' });
assert.deepEqual(types(B.apply(s, { type: 'done' })), ['finalise']);
B.markFinal(s, { id: 7, bill_no: 'B0007' });

B.apply(s, sugar);
assert.equal(s.bill.status, 'open', 'speaking a new item after a finished bill starts a new one');
assert.equal(s.bill.lines.length, 1);
assert.equal(s.bill.payment, null);

s = B.newState();
B.apply(s, { type: 'unknown_item', name: 'jeera', qty: 0.1, unit: 'kg' });
assert.equal(B.canFinalise(s), false, 'waits for the price of a new item');
const ev = B.apply(s, { type: 'number', value: 400 });
assert.deepEqual(ev[0], { type: 'create_item', name: 'jeera', unit: 'kg', qty: 0.1, price: 400 });

s = B.newState();
B.apply(s, peas);
B.apply(s, { type: 'reject' });
assert.equal(s.bill.lines.length, 0, '"no" removes the item waiting for a check');

s = B.newState();
B.apply(s, sugar);
B.markFinal(s, { id: 9, bill_no: 'B0009' });
B.apply(s, { type: 'reopen' });
assert.equal(s.bill.status, 'open', '"add to the same list" reopens a finished bill');
assert.equal(s.bill.id, 9, 'the reopened bill keeps its number, so saving it replaces the old version');
B.apply(s, { ...sugar, item_id: 8, name: 'Salt', price: 28, qty: 1 });
assert.equal(s.bill.lines.length, 2, 'new items join the reopened bill');

assert.equal(B.fmtQty(0.5, 'kg'), '½ kg');
assert.equal(B.fmtQty(0.2, 'kg'), '200 g');
assert.equal(B.fmtQty(2.5, 'litre'), '2½ L');
assert.equal(B.fmtQty(12, 'piece'), '12 pc');
assert.equal(B.fmtMoney(1234.5), '1,234.50');
assert.equal(B.fmtMoney(150), '150');

console.log('bill logic: all checks passed');
