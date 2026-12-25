/* Turns bank texts into entries. No network, no storage: text in, entries out. */
const ACC = { scb: 'SCB', sav: 'EBL savings', loan: 'EBL loan', bk: 'bKash', cash: 'Cash', oth: 'Account not known' };
const ENDS = {}; // last three digits of each EBL account; phone/build.py fills them in from private.json
const N = '(-?[\\d,]+(?:\\.\\d+)?)', toN = s => +String(s).replace(/,/g, ''), r2 = x => Math.round(x * 100) / 100;
const MON = { jan: '01', feb: '02', mar: '03', apr: '04', may: '05', jun: '06', jul: '07', aug: '08', sep: '09', oct: '10', nov: '11', dec: '12' };
const p2 = n => String(n).padStart(2, '0'), dayOf = ts => { const d = new Date(ts); return d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate()) };
const dateIn = (s, ts) => { let m = s.match(/(\d\d)-([a-z]{3})-(?:20)?(\d\d)\b/i); if (m && MON[m[2].toLowerCase()]) return `20${m[3]}-${MON[m[2].toLowerCase()]}-${m[1]}`; m = s.match(/(\d\d)\/(\d\d)\/(20\d\d)/); return m ? `${m[3]}-${m[2]}-${m[1]}` : dayOf(ts) };
const hash = s => { let a = 0xdeadbeef, b = 0x41c6ce57; for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); a = Math.imul(a ^ c, 2654435761); b = Math.imul(b ^ c, 1597334677) } a = Math.imul(a ^ a >>> 16, 2246822507) ^ Math.imul(b ^ b >>> 13, 3266489909); b = Math.imul(b ^ b >>> 16, 2246822507) ^ Math.imul(a ^ a >>> 13, 3266489909); return (4294967296 * (2097151 & b) + (a >>> 0)).toString(36) };
const shopN = s => { s = s.replace(/\s*\*\s*/g, ' ').replace(/\b(dhaka|bd|bangladesh|limited|ltd|li)\b\.?/gi, ' ').replace(/\s+/g, ' ').replace(/[ .,]+$/, '').trim(); const w = s.replace(/\bmsft\b/i, 'Microsoft').split(' ').filter((x, i) => !i || !/^(?=.*\d)[A-Z\d-]{6,}$/.test(x)); if (w[1] && w[0].toLowerCase() === w[1].toLowerCase()) w.shift(); return tidy(w.map(x => x === x.toUpperCase() && x.length > 2 && !/^(BRTA|KFC)$/.test(x) ? x[0] + x.slice(1).toLowerCase() : x).join(' ')) };
const moneyish = b => /debited|credited|purchase txn|cash wd|withdrawn|paid at|trxid|deposited|transferred/i.test(b);
const isCode = b => /\botp\b|\betac\b|verification code|one.?time (pass|pin|code)|security code/i.test(b) && !moneyish(b);
const isAd = b => !/(BDT|Tk\.?|USD)\s?[\d]/i.test(b);

const guessK = n => sortBy(n); // the words live in the laptop's app.js, shared by both apps
/* a shop, a seller or an office saying it got a payment. It proves what a payment was for, but never which account paid */
const GATE = /^(bKash payment|Bank transfer|Sent to |Nagad|Rocket)|ssl ?commerz|aamar ?pay|shurjo ?pay|portwallet|ekpay|\ba2i\b|surecash/i;
function proof(b, e, who) {
  const m = b.match(new RegExp(`(?:BDT|Tk\\.?|Taka|৳)\\s?${N}`, 'i')) || b.match(new RegExp(`${N}\\s?(?:BDT|Tk|Taka|৳)`, 'i')), a = m ? toN(m[1]) : 0; if (!(a > 0)) return null;
  const q = b.match(/\b(?:payment|paid|bill|purchase|order|recharge|transaction)\b(?: of (?:BDT|Tk\.?|৳)?\s?[\d,.]+)?(?: (?:for|to|at|from|of|with))? (?:the )?([A-Za-z][A-Za-z0-9&.' -]{2,40}?)(?=\s*(?:\b(?:service|transaction|trans|trx|txn|invoice|order|bill|ref|no|number|id|and|amount|amounting|of|for|is|was|has|tk|bdt|on|at|via|by|using|successful|success)\b|[.,:;(#]|\d|$))/i);
  let n = q ? q[1].trim() : ''; if (/^(is|was|has|been|your|you|successful|received|amount|of|for)\b/i.test(n)) n = ''; if (/\bbrta\b/i.test(b)) n = /tax ?token/i.test(b) ? 'BRTA tax token' : 'BRTA'; if (!n && /recharge/i.test(b)) n = 'Mobile recharge'; n = shopN(n || who || '') || 'Payment';
  return { ...e, t: 'out', a, n, k: sortBy(n) || sortBy(b.replace(/https?:\S+/g, ' ')), ac: 'oth', ask: 1, guess: 1 };
}

function readOne(m) {
  const b = m.body.replace(/\s+/g, ' ').trim(), f = m.from.toLowerCase(), e = { id: hash(f + m.ts + b), ts: m.ts, date: dateIn(b, m.ts), raw: b };
  let q; const M = re => (q = b.match(new RegExp(re, 'i')));
  if (isCode(b)) return null;
  if (f === 'other') return proof(b, e, m.who);
  /* bKash also sends plain confirmations, with no TrxID and sometimes BDT for Tk. They say what a payment was for, and count by themselves when no other text shows it */
  if (/^(bkash|16247)/.test(f) && !/trxid/i.test(b) && /payment|\bpaid\b|\bbill\b/i.test(b) && /success|\bpaid\b/i.test(b) && !/unsuccess|not success|fail|declin|cancel|refund|unpaid|cash ?back|offer/i.test(b)) { const p = proof(b, e, 'bKash payment'); if (p) return { ...p, ac: 'bk', own: 1 } }
  if (f.startsWith('ebl')) {
    if (M(`AC \\d+\\*+(\\d+) is (debited|credited) with (BDT|USD) ?${N} as (.+?) on \\d\\d-.*?Balance is BDT ${N}`)) {
      const ac = ENDS[q[1].slice(-3)], inn = /cr/i.test(q[2]), why = q[5]; if (!ac) return { ...e, unread: 1 };
      Object.assign(e, { ac, bal: toN(q[6]), a: toN(q[4]) }); if (/USD/i.test(q[3])) { e.usd = e.a; e.a = 0 }
      if (inn) return /salary|payroll/i.test(why) ? { ...e, t: 'in', n: 'Salary', k: 'salary' } : /fund transfer|npsb|beftn|rtgs|eft/i.test(why) ? { ...e, t: 'move', from: 'scb', to: ac, n: 'Transfer', got: 1, guess: 1 } : { ...e, t: 'in', n: /interest|profit/i.test(why) ? 'Bank interest' : shopN(why), k: 'oth' };
      if (/bkash/i.test(why)) return { ...e, t: 'move', from: ac, to: 'bk', n: 'To bKash' };
      if (/retail principal|loan/i.test(why)) return { ...e, t: 'out', k: 'loan', n: /interest/i.test(why) ? 'Loan interest' : 'Loan principal' };
      if (/fund transfer|npsb|beftn|rtgs/i.test(why)) return { ...e, t: 'out', n: 'Bank transfer', k: '', xfer: 1, guess: 1 };
      return { ...e, t: 'out', n: shopN(why), k: guessK(why) };
    }
    if (M(`(Purchase txn|Cash WD) ?(BDT|USD) ?${N} from (.+?) ?\\.? ?Card \\d+\\*+\\d+ on .*?A/C \\d+\\*+(\\d+) Balance BDT ${N}`)) {
      const ac = ENDS[q[5].slice(-3)]; if (!ac) return { ...e, unread: 1 };
      Object.assign(e, { ac, a: toN(q[3]), bal: toN(q[6]) }); if (/USD/i.test(q[2])) { e.usd = e.a; e.a = 0 }
      if (/cash/i.test(q[1])) return { ...e, t: 'move', from: ac, to: 'cash', n: 'Cash withdrawn' };
      const n = shopN(q[4]); return { ...e, t: 'out', n, k: guessK(q[4]) };
    }
  } else if (f.startsWith('stan')) {
    e.ac = 'scb'; const bal = b.match(new RegExp(`balance is(?: now)? BDT ${N}`, 'i')); if (bal) e.bal = toN(bal[1]);
    if (M(`(BDT|USD) ?${N} have been paid at (.+?) using`)) { const usd = /USD/i.test(q[1]); return { ...e, t: 'out', a: usd ? 0 : toN(q[2]), ...(usd ? { usd: toN(q[2]) } : {}), n: shopN(q[3]), k: guessK(q[3]) } }
    if (M(`BDT ?${N} was withdrawn`)) return { ...e, t: 'move', a: toN(q[1]), from: 'scb', to: 'cash', n: 'Cash withdrawn' };
    if (/credited|deposited|received/i.test(b) && M(`BDT ?${N}`)) { const a = toN(q[1]), sal = /salary|payroll/i.test(b) || a >= 20000 && +e.date.slice(8) >= 24; return { ...e, t: 'in', a, n: sal ? 'Salary' : 'Money in', k: sal ? 'salary' : 'oth', got: 1, guess: 1 } }
    if (/transferred|debited|transfer of|sent/i.test(b) && M(`BDT ?${N}`)) return { ...e, t: 'out', a: toN(q[1]), n: 'Bank transfer', k: '', xfer: 1, guess: 1 };
  } else {
    const T = 'Tk\\.? ?', g = k => (b.match(new RegExp(`${k}:? ${T}${N}`, 'i')) || [])[1], fee = toN(g('Fee') || 0), bal = g('Balance');
    e.ac = 'bk'; if (bal !== undefined) e.bal = toN(bal); e.fee = fee;
    if (M(T + N)) {
      const a = toN(q[1]), say = b.replace(/\b(fee|charge|balance):? ?tk\.? ?[\d,.]+/gi, ' ').replace(/\btrxid.*/i, ' '), to = (b.match(/\bto (.+?)(?: is)? successful/i) || say.match(/\b(?:biller|merchant):? ?([A-Za-z][A-Za-z0-9&' -]{1,40}?)(?=\s*(?:[.,;]|\b(?:successful|account|a\/c|ref|of|tk|for|on|at)\b|$))/i) || say.match(/\b(?:bill|payment)(?: payment)? (?:of tk\.? ?[\d,.]+ )?(?:for|to) ([A-Za-z][A-Za-z0-9&' -]{1,40}?)(?=\s*(?:[.,;]|\b(?:is|was|has|successful|of|tk|account|ref|on|at)\b|$))/i) || [])[1] || '';
      if (/^cash out/i.test(b)) return { ...e, t: 'move', a, from: 'bk', to: 'cash', n: 'Cash out' };
      if (/^cash in\b/i.test(b)) return { ...e, t: 'move', a, from: 'cash', to: 'bk', n: 'Cash in' };
      if (/received deposit|add money|ibanking|from (visa|master|card|bank)/i.test(b)) return { ...e, t: 'move', a, from: '', to: 'bk', n: 'Added to bKash', dep: 1 };
      if (/received/i.test(b)) return { ...e, t: 'in', a, n: 'Received on bKash', k: 'oth' };
      if (/send money|sent/i.test(b)) return { ...e, t: 'out', a, n: 'Sent to ' + (to || 'someone'), k: '' };
      if (/payment|bill|recharge|paid|purchase/i.test(b)) { const n = to ? shopN(to) : /recharge/i.test(b) ? 'Mobile recharge' : 'bKash payment'; return { ...e, t: 'out', a, n, k: guessK(n) || guessK(say.replace(/\bbkash\b/gi, ' ')) } }
    }
  }
  return isAd(b) ? null : { ...e, unread: 1 };
}

/* Every text together: pair the two sides of a transfer, then walk each account's balance to find the true cost and anything missing. */
function readAll(texts, said = {}) {
  const seen = new Set(), got = [], unread = [], proofs = [];
  texts.slice().sort((a, b) => a.ts - b.ts).forEach(m => { const e = readOne(m); if (!e || seen.has(e.id)) return; seen.add(e.id); (e.unread ? unread : e.ask ? proofs : got).push(e) });
  const fx = { scb: [], sav: [], loan: [], bk: [] }, put = (ac, d, e, bal, usd) => { if (fx[ac]) fx[ac].push({ ts: e.ts, d, e, bal, usd }) }, gone = new Set(), near = (a, b) => Math.abs(a.ts - b.ts) < 2 * 864e5;
  /* the same amount leaving one of the owner's accounts and arriving in another is their own transfer; the bank may keep a small fee */
  const T2 = [], other_ = (e, t) => said[e.id] && (said[e.id].held || said[e.id].t !== t && said[e.id].t !== 'move');
  got.filter(d => d.xfer && !other_(d, 'move')).forEach(d => got.forEach(c => { const f = r2(d.a - c.a); if (c.got && c.ac !== d.ac && f >= 0 && f <= 25 && f < c.a * .05 && near(d, c) && !other_(c, 'move')) T2.push({ d, c, f }) }));
  T2.sort((x, y) => !!x.f - !!y.f || Math.abs(x.d.ts - x.c.ts) - Math.abs(y.d.ts - y.c.ts)).forEach(({ d, c, f }) => { if (gone.has(d) || c.pair) return; gone.add(d); Object.assign(c, { t: 'move', from: d.ac, to: c.ac, n: 'Transfer', k: '', pair: d, xp: 1, cut: f }); delete c.guess });
  for (const e of got) {
    if (e.xp || e.t !== 'move' || e.ac === 'bk' || !['scb', 'sav', 'loan'].includes(e.ac)) continue;
    const other = e.to === 'bk' ? got.find(x => !gone.has(x) && x.dep && x.a === e.a && near(x, e)) : null;
    if (other) { gone.add(other); e.pair = other; delete e.guess }
  }
  for (const e of got) {
    const v = e.a + (e.fee || 0);
    if (gone.has(e)) { put(e.ac, e.xfer ? -e.a : e.a, e, e.bal); continue }
    if (e.t === 'in') put(e.ac, e.a, e, e.bal, e.usd); else if (e.t === 'out') put(e.ac, -v, e, e.bal, e.usd);
    else { if (e.from && !e.xp) put(e.from, -(e.a + (e.from === e.ac ? e.fee || 0 : 0)), e, e.from === e.ac ? e.bal : undefined); if (e.to && !(e.pair && e.to === 'bk')) { if (e.to !== 'cash') put(e.to, e.a, e, e.to === e.ac ? e.bal : undefined) } }
  }
  const gaps = [], extra = [], now = {}; let rate = 0;
  for (const ac in fx) {
    const L = fx[ac].sort((a, b) => a.ts - b.ts); let bal = null, on = '', at = 0, wait = [];
    for (let i = 0; i < L.length; i++) {
      const x = L[i]; wait.push(x); if (x.bal === undefined) continue;
      while (L[i + 1] && L[i + 1].bal === x.bal && L[i + 1].ts - x.ts < 3e5) wait.push(L[++i]); // e.g. loan principal and interest, texted with one final balance
      if (bal !== null) {
        const usd = wait.filter(w => w.usd); let left = r2(x.bal - bal - wait.reduce((t, w) => t + w.d, 0));
        if (usd.length === 1) { const u = usd[0], rt = -left / u.usd; if (rt > 80 && rt < 220) { u.e.a = r2(-left); u.e.sure = 1; rate = rt; left = 0 } }
        const one = wait.length === 1 && wait[0];
        if (one && left < 0 && -left <= Math.max(2, one.e.a * .05)) { if (one.e.t === 'out') { one.e.said = one.e.a; one.e.a = r2(one.e.a - left) } else extra.push({ id: one.e.id + 'c', ts: one.ts, date: one.e.date, ac, t: 'out', a: r2(-left), n: 'Small bank charge', k: 'fee', raw: one.e.raw }) }
        else if (Math.abs(left) >= 1) gaps.push({ ac, a: left, from: on, to: x.e.date, usd: usd.length });
      }
      bal = x.bal; on = x.e.date; at = wait.at(-1).ts; wait = [];
    }
    now[ac] = bal === null ? null : { bal, ts: at, a: r2(bal + wait.reduce((t, w) => t + w.d, 0)), on, est: wait.length > 0 };
  }
  got.forEach(e => { if (e.usd && !e.a) { e.a = r2(e.usd * (rate || 123)); e.about = 1 } });
  got.forEach(e => { if (e.cut) extra.push({ id: e.pair.id + 'f', ts: e.pair.ts, date: e.pair.date, ac: e.pair.ac, t: 'out', a: e.cut, n: 'Bank transfer fee', k: 'fee', raw: e.pair.raw }) });
  got.forEach(e => { if (e.fee && e.t === 'move' && !gone.has(e)) extra.push({ id: e.id + 'f', ts: e.ts, date: e.date, ac: 'bk', t: 'out', a: e.fee, n: 'bKash fee', k: 'fee', raw: e.raw }); else if (e.fee && e.t === 'out') e.a = r2(e.a + e.fee) });
  /* a confirmation belongs to the payment of the same amount around the same time. It names that payment only when the bank's own text didn't. A balance that fell by the same amount shows which account paid. With neither, the owner is asked first */
  const asks = [], live = got.filter(e => !gone.has(e) && e.t === 'out'), same = (x, y, pct = 0) => Math.abs(x - y) <= Math.max(1, y * pct); // a payment service may add up to 2% on top
  proofs.sort((x, y) => !!y.own - !!x.own || x.ts - y.ts).forEach(p => {
    const c = live.filter(e => same(e.said || e.a, p.a, GATE.test(e.n) ? .02 : 0) && Math.abs(e.ts - p.ts) < 36 * 36e5).sort((x, y) => !!x.pf - !!y.pf || Math.abs(x.ts - p.ts) - Math.abs(y.ts - p.ts))[0];
    if (c) { if (!c.pf) { c.pf = p.raw; if (GATE.test(c.n) || !c.k || c.k === 'subs' && p.k) { c.n = p.n; c.k = p.k || c.k; delete c.guess; delete c.xfer } } return }
    const g = gaps.findIndex(g => same(-g.a, p.a, .02) && -g.a >= p.a - 1 && g.from <= dayOf(p.ts + 864e5) && g.to >= dayOf(p.ts - 864e5));
    if (g >= 0) { const { ask, guess, ...x } = p; extra.push({ ...x, a: r2(-gaps[g].a), ac: gaps[g].ac }); gaps.splice(g, 1); return }
    if (p.own) { const { ask, guess, own, ...x } = p; if (!extra.some(y => y.a === x.a && y.n === x.n && Math.abs(y.ts - x.ts) < 36e5)) { extra.push(x); live.push(x) } return }
    if (!asks.some(x => x.a === p.a && Math.abs(x.ts - p.ts) < 36e5 * 2)) asks.push(p);
  });
  /* what an account held at a moment: from the nearest balance text, adding or taking away what moved in between */
  const val = x => x.usd && !x.d ? (x.e.t === 'in' ? x.e.a : -x.e.a) : x.d;
  const at_ = (ac, T) => {
    const L = fx[ac]; let i = -1, j = -1; L.forEach((x, n) => { if (x.bal === undefined) return; if (x.ts < T) i = n; else if (j < 0) j = n });
    if (i >= 0) return r2(L.reduce((t, x, n) => n > i && x.ts < T ? t + val(x) : t, L[i].bal));
    if (j < 0) return null; while (L[j + 1] && L[j + 1].bal === L[j].bal && L[j + 1].ts - L[j].ts < 3e5) j++;
    return r2(L.reduce((t, x, n) => n <= j && x.ts >= T ? t - val(x) : t, L[j].bal));
  }, moved = (ac, a, b) => r2(fx[ac].reduce((t, x) => x.ts >= a && x.ts < b ? t + val(x) : t, 0));
  return { at: at_, moved, asks, list: got.filter(e => !gone.has(e)).concat(extra).sort((a, b) => b.ts - a.ts), unread, gaps, now, first: texts.length ? dayOf(Math.min(...texts.map(t => t.ts))) : '' };
}
/* a text with every digit hidden, safe to show someone who needs only its wording */
const hide = b => b.replace(/\d/g, 'X');
if (typeof module !== 'undefined') module.exports = { readAll, readOne, hide, ACC };
