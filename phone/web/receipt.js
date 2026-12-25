'use strict';
/* ---- reading: words with their places on the photo become products ---- */
const R_PRICE = /^(?:\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d{1,7}(?:\.\d{1,3})?)$/;
const R_STOP = /\b(sub\s*-?total|grand|total|net\s*(amount|payable|total|bill)|payable|amount\s*due)\b/i;
const R_SKIP = /\b(vat|tax|sd|discount|disc|less|saved|savings?|rounding|round(ed)? off|cash|change|paid|tender(ed)?|visa|master\s*card|debit|credit|bkash|nagad|rocket|balance|due|invoice|bill\s*(no|date)|receipt|date|time|phone|tel|mobile|bin|mushak|customer|cashier|counter|terminal|points?|thank|service charge|order no|token|hotline|road|house|floor|www)\b/i;
const R_HEAD = /\b(items?|description|product|particulars|qty|quantity|price|rate|mrp|amount|amt|total|unit|sl)\b/gi;
const midOf = a => a.slice().sort((x, y) => x - y)[a.length >> 1], letters = s => (s.match(/[A-Za-z]/g) || []).length;

/* names and prices are often read as separate columns, so each printed row is rebuilt from where the words sit */
function rRows(words) {
  words = (words || []).filter(w => Array.isArray(w) && w[4] > 0); if (!words.length) return [];
  const L = {}, sl = []; words.forEach(w => (L[w[5]] ??= []).push(w));
  Object.values(L).forEach(l => { const a = l.reduce((x, w) => w[1] < x[1] ? w : x), b = l.reduce((x, w) => w[1] > x[1] ? w : x); if (b[1] - a[1] > 5 * a[4]) sl.push((b[2] + b[4] / 2 - a[2] - a[4] / 2) / (b[1] + b[3] / 2 - a[1] - a[3] / 2)) });
  const tilt = sl.length ? midOf(sl) : 0, high = midOf(words.map(w => w[4])), Y = w => w[2] + w[4] / 2 - tilt * (w[1] + w[3] / 2), out = [];
  words.slice().sort((a, b) => Y(a) - Y(b)).forEach(w => { const y = Y(w), o = out.at(-1); if (o && y - o.y < high * .6) { o.w.push(w); o.y += (y - o.y) / o.w.length } else out.push({ y, w: [w] }) });
  const X0 = Math.min(...words.map(w => w[1])), X1 = Math.max(...words.map(w => w[1] + w[3]));
  return out.map(o => {
    const l = o.w.sort((a, b) => a[1] - b[1]), nm = l.filter(w => letters(w[0]) > 1);
    /* the whole line, edge to edge, so words the reader couldn't see are in the picture too */
    const ys = [o.y + tilt * X0, o.y + tilt * X1], top = Math.min(...ys) - high * .7;
    return { t: l.map(w => w[0]).join(' '), b: [X0, top, X1 - X0, Math.max(...ys) + high * .7 - top], c: nm.length ? nm.reduce((t, w) => t + (w[6] ?? 100) * w[0].length, 0) / nm.reduce((t, w) => t + w[0].length, 0) : 100 };
  });
}
const R_SW = { O: 0, o: 0, I: 1, l: 1, '|': 1, S: 5, B: 8 };
const rFix = r => r.replace(/(\d\.\d?)[eoOQD]{1,2}(?=\s|$)/g, (m, a) => (a + '00').replace(/(\.\d\d).*/, '$1')).replace(/\b0(?=[a-z]{2})/gi, 'O').replace(/(\d)\s*\.\s*(?=\d{2}\b)/g, '$1.').replace(/(\d)\s*,\s*(?=\d{2,3}\b)/g, '$1,').split(/\s+/).map(t => /\d/.test(t) && /^[\dOoIl|SB.,]+$/.test(t) ? t.replace(/[OoIl|SB]/g, c => R_SW[c]) : t).join(' ');
const rValue = t => { t = t.replace(/[:;,.]+$/, '').replace(/^(৳|tk\.?|bdt|=)+|(\/-|\/=|=|tk\.?|৳)+$/gi, ''); return R_PRICE.test(t) ? [+t.replace(/,/g, ''), t.includes('.')] : null };
/* a row as its words and the numbers after them */
function rSplit(row) {
  const t = row.split(' '), nums = [];
  while (t.length) { const v = rValue(t.at(-1)); if (v) nums.unshift(v); else if (!/^([x×*@=:|\-–]+|tk\.?|bdt|৳|pcs?\.?|ea|nos?|\d+[x×*](\d[\d.,]*)?)$/i.test(t.at(-1))) break; t.pop() }
  return [t.join(' ').replace(/^(\W*\d{1,3}[.):]?\s+|\d{6,}\s*)+/, '').replace(/^[\s.:*|-]+|[\s.:*|-]+$/g, ''), nums];
}
function rDate(text) {
  for (const m of text.matchAll(/\b(\d{1,4})[:;,]?\s*[-/. ]\s*(\d{1,2}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*)\.?\s*[-/., ]\s*(\d{2,4})\b/gi)) {
    let mo = /^\d/.test(m[2]) ? +m[2] : 'janfebmaraprmayjunjulaugsepoctnovdec'.indexOf(m[2].slice(0, 3).toLowerCase()) / 3 + 1; if (mo < 1 || mo % 1) continue;
    let [y, d] = m[1].length === 4 ? [+m[1], +m[3]] : [+m[3], +m[1]]; if (y < 100) y += 2000; if (mo > 12) [mo, d] = [d, mo];
    const x = new Date(y, mo - 1, d, 12); if (x.getMonth() !== mo - 1 || x.getDate() !== d) continue;
    const age = (Date.now() - x) / 864e5; if (age > -1.5 && age < 400) return dayOf(Math.min(x, Date.now()));
  }
  return '';
}
const rTidy = n => { n = n.replace(/[^\w\s%&+./()'-]/g, ' ').replace(/\s+/g, ' ').replace(/^[\s.-]+|[\s.-]+$/g, '').slice(0, 80); return n && n === n.toUpperCase() ? n.toLowerCase().replace(/(^|[\s(/.-])[a-z]/g, c => c.toUpperCase()) : n };

/* q says what the owner has to help with: the name, the price or both */
function rParse(words) {
  const rows = rRows(words).map(r => ({ ...r, t: rFix(r.t) })); rows.forEach(r => [r.n, r.v] = rSplit(r.t));
  const shop = rows.find(r => letters(r.n) > 3 && r.c >= 50 && !R_SKIP.test(r.t))?.n || ''; let total = 0, best = 0, sub = 0;
  rows.forEach((r, i) => {
    if (!R_STOP.test(r.t) || /\b(items?|qty|quantity|saving|saved|discount|vat|tax)\b/i.test(r.t)) return;
    let v = r.v; if (!v.length && rows[i + 1] && letters(rows[i + 1].n) < 3) v = rows[i + 1].v; if (!v.length || !(v.at(-1)[0] > 0)) return;
    const k = /sub/i.test(r.t) ? 1 : /grand|net|payable|due/i.test(r.t) ? 3 : 2; if (k === 1) sub = v.at(-1)[0]; if (k >= best) { total = v.at(-1)[0]; best = k }
  });
  const h = rows.findIndex(r => !r.v.length && !/^\W*(sub\s*-?|grand\s*|net\s*)?total\b/i.test(r.t) && new Set((r.t.match(R_HEAD) || []).map(x => x.toLowerCase())).size >= 2), dt = rows.findIndex(r => rDate(r.t)), from = h + 1;
  const last = rows.slice(from).filter(r => r.v.length).map(r => r.v.at(-1)), cents = last.filter(x => x[1]).length * 2 > last.length; // prices printed with paisa, so a bare number isn't one
  const items = []; let hold = null; const late = () => { if (hold && (items.length || h >= 0)) items.push({ n: rTidy(hold.n), a: 0, q: 'price', b: hold.b }); hold = null };
  for (let i = from; i < rows.length; i++) {
    const r = rows[i]; if (R_STOP.test(r.t) && (items.length || r.v.length)) { if (items.length) { late(); break } continue }
    if (R_SKIP.test(r.t)) { late(); continue }
    const p = r.v.at(-1), ok = p && p[0] > 0 && (p[1] || !cents) && p[0] < 1e6 && (!total || p[0] <= total * 1.5), named = letters(r.n) >= 3, sharp = named && r.c >= 50;
    if (ok && sharp) { late(); items.push({ n: rTidy(r.n), a: r2(p[0]), b: r.b }) }
    else if (ok && hold) { items.push({ n: hold.c >= 50 ? rTidy(hold.n) : '', a: r2(p[0]), b: hold.b, ...(hold.c < 50 ? { q: 'name' } : {}) }); hold = null }
    else if (ok && (items.length || h >= 0 || dt >= 0 && i > dt)) items.push({ n: '', a: r2(p[0]), q: 'name', b: r.b });
    else if (sharp) { late(); hold = { n: r.v.length ? r.t : r.n, b: r.b, c: r.c } }
    else if (/[^\d\s.,:;|'"-]/.test(r.t) && r.t.replace(/[\s.,:;|'"-]/g, '').length > 1 && (items.length || h >= 0 || dt >= 0 && i > dt)) { late(); items.push({ n: '', a: 0, q: 'both', b: r.b }) }
  }
  /* when the clear products already add up, the doubtful rows were never products */
  const good = items.filter(x => !x.q), S = sum(good), hit = t => t > 0 && Math.abs(S - t) <= Math.max(1, t * .005), l = hit(sub) || hit(total) ? good : items;
  return { shop: rTidy(shop).slice(0, 60), date: rDate(rows.map(r => r.t).join(' \n ')), total: r2(total), items: l.slice(0, 100) };
}

/* ---- sorting products ---- */
const PK = [
  ['kit', /rice cooker|water filter|dish\s?wash|detergent|washing (powder|liquid)|\b(vim|harpic|lizol|trix|wheel|rin|surf|tissue|toilet|napkin|cleaner|mop|broom|bucket|paint|roller|hook|bulb|led|lamp|light|screw|drill|hammer|tool|tape|glue|adhesive|shelf|rack|curtain|storage|container|kitchen|knife|knives|cutting board|chopping board|peeler|grater|spoon|fork|ladle|spatula|tray|jar|bottle opener|pan|pot|plate|mug|bowl|towel|bed ?sheet|pillow|mat|socket|plug|multiplug|battery|batteries|aerosol|mosquito|odonil|air ?freshener|foil|garbage|hanger|lock|nail|sandpaper|brush set)\b/i],
  ['cig', /\b(cigarettes?|benson|marlboro|gold leaf|derby|lucky strike|camel|lighter)\b/i],
  ['bev', /\b(mountain dew|dew|coke|coca|cola|pepsi|sprite|7 ?up|fanta|mirinda|red bull|speed|tiger|mojo|clemon|juice|water|drinks?|lemonade|soda|beverage)\b/i],
  ['health', /\b(tablets?|tab|capsules?|cap|syrup|suspension|napa|paracetamol|ace|seclo|sergel|maxpro|antacid|losectil|omeprazole|esomeprazole|azithromycin|fexo|monas|vitamin|calcium|bandage|gauze|saline|orsaline|ointment|insulin|savlon|dettol antiseptic|thermometer|surgical|syringe|inhaler|eye drops?|\d+ ?mg)\b/i],
  ['fam', /\b(baby|diapers?|pampers|cerelac|lactogen|school|tuition)\b/i],
  ['care', /\b(soap|lux|shampoo|conditioner|tooth ?(paste|brush)|lotion|face ?wash|hand ?wash|shaving|razor|deodorant|sanitary|perfume|hair (oil|gel|cut)|beard|trimmer)\b/i],
  ['coffee', /\b(tea|nescafe|coffee|latte|cappuccino|cappucino|espresso|americano|mocha|macchiato|cold brew|flat white|frappe|cortado|iced coffee|affogato|cafe)\b/i],
  ['eat', /\b(burger|pizza|sandwich|pasta|fries|biryani|biriyani|kacchi|tehari|khichuri|kebab|kabab|naan|paratha|shawarma|wrap|platter|combo|meal|croissant|muffin|brownie|donut|doughnut|cheesecake|pastry|waffle|soup|salad|steak|wings|nuggets|lassi|shake|smoothie|mojito|chaap|fuchka|chotpoti|roll|momo|ramen)\b/i],
  ['cloth', /\b(t-?shirt|shirt|panjabi|trousers?|pants?|jeans|dress|saree|sari|kurti|kameez|fabric|cloth|socks?|shoes?|sandals?|belt|cap hat)\b/i],
  ['shop', /\b(bag|backpack|wallet|watch|toys?|doll|charger|cable|headphones?|earphones?|mouse|keyboard|pen|pencil|notebook|umbrella|sunglass(es)?)\b/i],
  ['gift', /\bgifts?\b/i],
  ['groc', /\b(rice|chal|miniket|nazirshail|chinigura|atta|maida|suji|flour|oil|soyabean|soybean|mustard|ghee|butter|milk|yogh?urt|curd|doi|cheese|cream|eggs?|dim|dal|daal|lentils?|sugar|salt|spices?|masala|turmeric|chill?i|cumin|onions?|potato(es)?|tomato(es)?|garlic|ginger|vegetables?|fruits?|apples?|bananas?|orange|mango|lemon|cucumber|carrot|spinach|fish|rui|hilsa|ilish|prawn|shrimp|chicken|beef|mutton|meat|bread|bun|biscuits?|cookies?|chips|chanachur|noodles|sauce|ketchup|mayonnaise|jam|jelly|honey|horlicks|ice ?cream|chocolate|candy|cereal|oats|corn|nuts?|badam|dates|pran|radhuni|aci|teer|rupchanda|fresh|aarong)\b/i]];
const pKey = n => n.toLowerCase().replace(/\d+(\.\d+)?\s*(kg|gm?|ml|l|ltr|litre|pcs?|pack|inch|mg|w)?\b/g, ' ').replace(/[^a-z]+/g, ' ').trim();
/* what the owner chose before comes first, then the word list; a cafe, restaurant or pharmacy decides the rest */
const pSort = (n, pay = '') => (mine.prod?.[pKey(n)] || {}).k || (letters(n) > 2 && PK.find(x => x[1].test(n))?.[0]) || (letters(n) > 2 && ['eat', 'coffee', 'health', 'trans', 'moto', 'care', 'cig', 'bev'].includes(pay) ? pay : '');
/* products made to add up to what was paid: tax and discounts are shared out, a bigger gap stays as "Other items" */
function share(a, items, k) {
  const S = r2(sum(items)); if (!(S > 0)) return null; const left = r2(a - S), l = items.map(x => ({ n: x.n, a: x.a, k: x.k }));
  if (left > a * .2) l.push({ n: 'Other items', a: left, k: k || '' }); else if (left) { l.forEach(x => x.a = r2(x.a * a / S)); l.reduce((x, y) => y.a > x.a ? y : x).a += r2(a - sum(l)) }
  l.forEach(x => x.a = r2(x.a)); return l;
}
const mainK = l => { const b = {}; l.forEach(x => b[x.k] = (b[x.k] || 0) + x.a); return Object.entries(b).sort((x, y) => y[1] - x[1])[0][0] };

/* ---- the screens ---- */
let line = [], rGot = null; const pile = () => PH.receipt || [];
window.onRead = (f, s) => { if (rGot && rGot.f === f) { const g = rGot; rGot = null; g.then(s) } };
const AREAS = new RegExp(['dhaka', 'limited', ...(MINE.areas || [])].join('|')), shopNear = (a, b) => { const w = s => s.toLowerCase().split(/[^a-z]+/).filter(x => x.length > 3 && !AREAS.test(x)); return w(a).some(x => w(b).includes(x)) };
/* payments this receipt could belong to, likeliest first */
function payFor(D, f) {
  const day = d => new Date(d + 'T12:00') / 864e5, on = day(D.date || dayOf(pTime(f))), l = E.filter(e => e.t === 'out' && !e.of && !/^(Small bank charge|Bank transfer fee|bKash fee|Loan )/.test(e.n) && Math.abs(day(e.date) - on) <= (D.date ? 5 : 10));
  const hit = e => D.total > 0 && Math.abs(e.a - D.total) <= 1 && Math.abs(day(e.date) - on) <= (D.date ? 3 : 10), rank = e => (hit(e) ? 0 : 1000) + (mine.buy[e.id] ? 500 : 0) + (shopNear(D.shop, e.n) ? 0 : 20) + Math.abs(day(e.date) - on) + (D.total ? Math.min(50, Math.abs(e.a - D.total) / D.total * 50) : 0);
  const s = l.sort((a, b) => rank(a) - rank(b)), h = s.filter(e => hit(e) && !mine.buy[e.id]);
  return { list: s.slice(0, 12), best: h.length === 1 || h.length > 1 && rank(h[1]) - rank(h[0]) >= 1 ? h[0].id : '' };
}
function receipts() {
  const l = pile(), d = sheet(`<h2>Receipts</h2><p class="s">Add one or several. Your phone reads the products, and asks you about anything it isn't sure of.</p><div class="ps"><div><button type="button" class="ap" data-cam="1">${ic('cam')}Take photo</button><button type="button" class="ap" data-cam="">${ic('pic')}From gallery</button></div></div>${l.length ? `<label>Waiting for you</label>${l.map(rcRow).join('')}` : ''}<p class="s" style="margin-top:12px">Lay the receipt flat in good light and fill the photo with it.</p><button class="btn q" data-x>Close</button>`);
  onPhotos = null; d.querySelectorAll('[data-cam]').forEach(b => b.onclick = () => Phone.addPhoto('receipt', !!b.dataset.cam)); d.querySelectorAll('[data-rf]').forEach(b => b.onclick = () => { line = pile().filter(f => f !== b.dataset.rf); review(b.dataset.rf) }); d.querySelector('[data-x]').onclick = () => { shut(); draw() };
}
const rcRow = f => { const D = mine.rd[f]; return `<button class="rw" type="button" data-rf="${f}"><img class="th" alt="" src="${Phone.photo(f, 120)}"><span class="x"><b>${esc(D ? D.shop || 'Receipt' : 'Not read yet')}</b><small>${D ? [D.date && dl(D.date), D.total && '৳' + num(D.total, 2), D.items.length + ' product' + (D.items.length === 1 ? '' : 's')].filter(Boolean).join(', ') : 'Added ' + dl(dayOf(pTime(f)))}</small></span></button>` };
const unasked = x => !x.k || !(x.a > 0) || !x.n;
/* f is the photo; own is the payment it is already on, if any */
function review(f, own = '') {
  let D = own && mine.buy[own] ? { shop: '', date: '', total: 0, items: mine.buy[own].items.map(x => ({ ...x })) } : mine.rd[f]; const pay0 = E.find(e => e.id === own);
  if (D) return show();
  const w = sheet(`<h2>Reading your receipt</h2><img class="rd" alt="" src="${Phone.photo(f, 900)}"><p class="s" style="margin-top:10px">This takes a few seconds and happens on your phone.</p>`);
  rGot = { f, then: s => {
    let r = null; try { r = JSON.parse(s) } catch (e) { /* couldn't be read */ }
    D = rParse(r?.words); D.none = !D.items.length; if (!own) D.pay = payFor(D, f).best; const pk = (pay0 || E.find(e => e.id === D.pay))?.k;
    D.items.forEach(x => { const m = mine.prod[pKey(x.n)]; if (m && x.n) x.n = x.n.replace(/^.*$/, m.n || x.n); x.k = x.n ? pSort(x.n, pk) : '' });
    if (!own) { mine.rd[f] = D; store() } if (w.isConnected) show();
  } }; Phone.read(f);

  function show() {
    const C = own ? null : payFor(D, f), P = () => own ? pay0.a : D.pay === 'cash' ? D.total : E.find(e => e.id === D.pay)?.a || D.total;
    if (!own && D.pay && D.pay !== 'cash' && !C.list.some(e => e.id === D.pay)) { const e = E.find(x => x.id === D.pay); if (e) C.list.unshift(e); else D.pay = '' }
    const ask = D.items.filter(unasked), ok = D.items.filter(x => !unasked(x)), opt = k => `<option value="">Choose category</option>` + KS().map(([v, t]) => `<option value="${v}" ${v === k ? 'selected' : ''}>${t}</option>`).join('');
    const card = x => `<div class="pr${unasked(x) ? ' ask' : ''}" data-i="${D.items.indexOf(x)}">${unasked(x) && x.b && f ? `<img alt="This line on the receipt" src="${Phone.crop(f, ...x.b.map(Math.round))}">` : ''}<input data-n maxlength="80" autocomplete="off" aria-label="Product" placeholder="What is this?" value="${esc(x.n)}"><div><input data-a inputmode="decimal" aria-label="Amount" placeholder="Price" value="${x.a || ''}"><select data-c aria-label="Category">${opt(x.k)}</select><button type="button" data-rmv aria-label="Remove this line">×</button></div></div>`;
    const d = sheet(`<div class="rh">${f ? `<button type="button" data-big aria-label="Open photo"><img alt="" src="${Phone.photo(f, 200)}"></button>` : ''}<div><h2>${esc(own ? pay0.n : D.shop || 'Your receipt')}</h2><p class="s">${own ? `${dl(pay0.date)}, ৳${num(pay0.a, 2)}` : [D.date && dl(D.date), D.total && 'Total ৳' + num(D.total, 2)].filter(Boolean).join(', ') || 'No date or total found'}${line.length ? `. ${line.length} more to go` : ''}</p></div></div>
      ${own ? '' : `<label>Which payment is this?<select name="pay"><option value="">Choose the payment</option>${C.list.map(e => `<option value="${e.id}" ${e.id === D.pay ? 'selected' : ''}>${esc(e.n)}, ৳${num(e.a, 2)}, ${dl(e.date)}${mine.buy[e.id] ? ' (replace its products)' : ''}</option>`).join('')}<option value="cash" ${D.pay === 'cash' ? 'selected' : ''}>I paid in cash</option></select></label><p class="s" id="pn" style="margin-top:6px"></p><div class="ca" id="ca"><label>Cash paid<input data-t inputmode="decimal" value="${D.total || ''}"></label><label>Date<input data-d type="date" max="${today()}" value="${D.date || dayOf(pTime(f))}"></label></div>`}
      ${D.none && !D.items.length ? `<p class="s" style="margin-top:12px">No products could be read here. Add them yourself, or try a clearer photo.</p>` : ''}
      ${ask.length ? `<h2 class="hq">Please help with ${ask.length === 1 ? 'this one' : 'these ' + ask.length}</h2>${ask.filter(x => !x.k).length > 2 ? `<label>Put every one without a category under<select name="rest">${opt('')}</select></label>` : ''}${ask.map(card).join('')}` : ''}${ok.length ? `<h2 class="hq">${ask.length ? 'These look right' : 'Products'}</h2>${ok.map(card).join('')}` : ''}
      <button type="button" class="ap ad1" data-plus>${ic('plus')}Add a product</button><p class="s" id="sm" role="status" style="margin-top:10px"></p><p class="er" role="alert"></p><button class="btn" data-ok>Save</button><button class="btn q" data-x>${own ? 'Cancel' : 'Later'}</button>${own ? mine.buy[own] ? '<button class="btn q" data-wipe>Remove these products</button>' : '' : '<button class="btn q" data-wipe>Delete this receipt</button>'}`);
    const q = s => d.querySelector(s), er = t => { q('.er').textContent = t; q('.er').scrollIntoView({ block: 'center' }) }, save = () => { if (!own) { mine.rd[f] = D; store() } };
    const note = () => {
      const S = r2(sum(D.items)), a = P(), g = r2(a - S), sm = q('#sm');
      sm.textContent = !S ? '' : !a ? `Products add up to ৳${num(S, 2)}.` : Math.abs(g) < .01 ? `Products add up to the ৳${num(a, 2)} paid.` : g > a * .2 ? `৳${num(g, 2)} of the ৳${num(a, 2)} paid isn't listed. Add what's missing, or it will be kept as "Other items".` : -g > a * .2 ? `Products add up to ৳${num(S, 2)}, but ৳${num(a, 2)} was paid. Check the prices.` : `Products add up to ৳${num(S, 2)} and ৳${num(a, 2)} was paid. The difference, such as tax or a discount, is shared between them.`;
      if (!own) { q('#ca').hidden = D.pay !== 'cash'; q('#pn').textContent = D.pay ? '' : D.total ? `No single payment of ৳${num(D.total, 2)} near this date. Choose one, or tap Later if the bank's text hasn't come yet.` : 'Choose the payment this receipt belongs to.'; q('#pn').hidden = !!D.pay }
    };
    d.querySelectorAll('[data-i]').forEach(c => { const x = D.items[c.dataset.i], s = c.querySelector('[data-c]'), mark = () => { c.classList.toggle('ask', unasked(x)); note() };
      c.querySelector('[data-n]').oninput = e => { x.n = e.target.value.trim(); if (!x.own) { const k = pSort(x.n, (own ? pay0 : E.find(z => z.id === D.pay))?.k); if (k) { x.k = k; s.value = k } } mark() };
      c.querySelector('[data-a]').oninput = e => { const v = money(e.target.value); x.a = v > 0 ? v : 0; mark() }; s.onchange = () => { x.k = s.value; x.own = 1; mark(); save() }; c.querySelector('[data-rmv]').onclick = () => { D.items = D.items.filter(z => z !== x); again() } });
    const again = () => { save(); const y = d.firstChild.scrollTop; show(); $('.sh>div').scrollTop = y };
    if (q('[name=rest]')) q('[name=rest]').onchange = e => { D.items.forEach(x => { if (!x.k) x.k = e.target.value }); again() };
    if (!own) { q('[name=pay]').onchange = e => { D.pay = e.target.value; const k = E.find(z => z.id === D.pay)?.k; D.items.forEach(x => { if (!x.k && x.n) x.k = pSort(x.n, k) }); again() }; q('[data-t]').oninput = e => { const v = money(e.target.value); D.total = v > 0 ? v : 0; note() }; q('[data-d]').onchange = e => { D.date = e.target.value } }
    if (q('[data-big]')) q('[data-big]').onclick = () => viewer(f, () => { delete mine.rd[f]; store(); shut(); draw() });
    q('[data-plus]').onclick = () => { D.items.push({ n: '', a: 0, k: '' }); save(); show(); const l = $$('.sh .pr'); const c = l.find(z => +z.dataset.i === D.items.length - 1); c.scrollIntoView({ block: 'center' }); c.querySelector('[data-n]').focus() };
    q('[data-x]').onclick = () => { save(); next() };
    if (q('[data-wipe]')) q('[data-wipe]').onclick = e => { if (!e.target.dataset.sure) { e.target.dataset.sure = 1; return e.target.textContent = own ? 'Tap again to remove them' : 'Tap again to delete it' } if (own) delete mine.buy[own]; else { Phone.dropPhoto(f); delete mine.rd[f]; photoList() } keep(own ? 'Products removed' : 'Receipt deleted'); if (!own) next() };
    q('[data-ok]').onclick = () => {
      const l = D.items.filter(x => x.n || x.a || x.k || x.q), a = P();
      if (!own && !D.pay) return er('Choose which payment this receipt belongs to.');
      if (!l.length) return er('Add at least one product.');
      if (l.some(x => !(x.a > 0))) return er('Type a price for each product, or remove the line with ×.');
      if (l.some(x => !x.k)) return er('Choose a category for each highlighted product.');
      const date = own ? '' : q('[data-d]').value; if (D.pay === 'cash' && !(D.total > 0)) return er('Type how much cash you paid.'); if (D.pay === 'cash' && (!date || date > today())) return er('Choose a date up to today.');
      if (sum(l) > a * 1.2 + 1) return er(`The products add up to ৳${num(sum(l), 2)}, more than the ৳${num(a, 2)} paid. Check the prices.`);
      const items = l.map(x => ({ n: x.n || kN(x.k), a: x.a, k: x.k })); let id = own || D.pay;
      if (id === 'cash') { id = 'cash' + hash(Date.now() + f); mine.cash.push({ id, a: D.total, n: D.shop || 'Cash payment', k: mainK(items), date, ts: date === today() ? Date.now() : new Date(date + 'T12:00').getTime() }) }
      l.forEach(x => { const k = pKey(x.n); if (k.length > 2) mine.prod[k] = { k: x.k } });
      mine.buy[id] = { items }; delete mine.rd[f]; store(); if (!own) { if (!Phone.movePhoto(f, id)) Phone.dropPhoto(f); photoList() }
      keep(`Saved ${items.length} product${items.length > 1 ? 's' : ''}`); next();
    };
    note();
  }
}
/* after one receipt, straight on to the next that was added with it */
function next() { line = line.filter(f => pile().includes(f)); const f = line.shift(); if (f) review(f); else { shut(); const y = $('main').scrollTop; draw(); $('main').scrollTop = y } }
