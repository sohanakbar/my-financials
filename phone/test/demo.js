/* Demo only, never packed in the phone app. Every name, amount and account here is invented, and the dates follow today's date.
   Build the page with: python phone/build.py --demo */
const DEMO = (() => {
 let s = 7, mood = 1; const rnd = () => (s = s * 16807 % 2147483647) / 2147483647, any = (a, b, step = 10) => Math.round((a + rnd() * (b - a)) * (step > 1 ? mood : 1) / step) * step;
 const now = new Date(), MN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], two = n => String(n).padStart(2, '0'), tk = n => n.toLocaleString('en-US', { minimumFractionDigits: 2 });
 const ev = [], cash = [], add = (m, d, h, k, a, n) => ev.push({ at: new Date(now.getFullYear(), now.getMonth() + m, d, h, any(0, 50, 1)), k, a, n });
 for (let m = -8; m <= 0; m++) {
  mood = [1, 1, 1.1, .8, 1.35, .95, 1.5, 1.15, .9][m + 8]; // some months cost more than others
  add(m, 27, 11, 'pay', 90000); add(m, 1, 10, 'save', 12000); add(m, 1, 12, 'load', 26000);
  add(m, 2, 10, 'bk', 18000, 'GREENVIEW HOUSE RENT'); add(m, 6, 20, 'bk', any(1500, 2400), 'CITY ELECTRIC BILL'); add(m, 8, 13, 'bk', 1000, 'HOMENET INTERNET'); add(m, 5, 9, 'ebl', 900, 'NETFLIX.COM'); add(m, 12, 9, 'ebl', 350, 'SPOTIFY');
  [3, 9, 15, 22].forEach(d => add(m, d, 18, 'scb', any(1400, 2600), 'GREEN BASKET GROCERY')); [4, 11, 16, 21, 25].forEach(d => add(m, d, 21, 'scb', any(350, 1300), ['RIVERSIDE RESTAURANT', 'FOOD CORNER', 'PIZZA PLACE'][any(0, 2, 1)]));
  [5, 10, 17, 23].forEach(d => add(m, d, 16, 'scb', any(220, 480), 'BLUECUP DOWNTOWN')); [4, 7, 13, 18, 20, 24].forEach(d => add(m, d, 9, 'scb', any(160, 420), 'UBER TRIP'));
  add(m, 14, 17, 'scb', any(400, 1500), 'CITY PHARMACY'); add(m, 19, 15, 'scb', any(1800, 4200), ['LOTUS FASHION', 'HOME KITCHENWARE', 'SKYLINE CINEPLEX'][(m + 9) % 3]); add(m, 3, 12, 'atm', 4000); add(m, 17, 12, 'atm', 4000);
  [['Rickshaw', 'trans', 60, 120], ['Tea', 'coffee', 20, 60], ['Vegetables', 'groc', 250, 600], ['Rickshaw', 'trans', 60, 120], ['Haircut', 'care', 300, 400], ['Fruit bazar', 'groc', 300, 700], ['Rickshaw', 'trans', 60, 120], ['Tea', 'coffee', 20, 60]].forEach(([n, k, a, b], i) => { const t = new Date(now.getFullYear(), now.getMonth() + m, 4 + i * 3, 19); if (t < now) cash.push({ id: 'c-demo' + (m + 9) + i, n, k, a: any(a, b), date: `${t.getFullYear()}-${two(t.getMonth() + 1)}-${two(t.getDate())}`, ts: t.getTime() }) });
 }
 const texts = [], say = (from, t, body, plus = 0) => texts.push({ from, ts: t.getTime() + plus, body }); let scb = 48000, sav = 95000, bk = 2400, id = 1000;
 ev.filter(e => e.at < now).sort((a, b) => a.at - b.at).forEach(({ at, k, a, n }) => {
  const D = `${two(at.getDate())}-${MN[at.getMonth()]}-${two(at.getFullYear() % 100)}`, ds = `${two(at.getDate())}/${two(at.getMonth() + 1)}/${at.getFullYear()} ${two(at.getHours())}:${two(at.getMinutes())}`, c = `${two(at.getHours())}:${two(at.getMinutes())}:00`;
  const ebl = (dir, why, plus) => say('ebl', at, ` AC 100***111 is ${dir} with BDT ${a} as ${why} on ${D.toUpperCase()} ${c} AM Balance is BDT ${sav} Thanks.`, plus);
  if (k === 'pay') { scb += a; say('stanchart', at, `Dear Client, BDT ${tk(a)} has been credited to your Acc. ending xxxxxxx0000 as SALARY on ${D}.`) }
  if (k === 'scb') { scb -= a; say('stanchart', at, `Dear Client, BDT ${tk(a)} have been paid at ${n} using VISA Debit Card No. 4000xxxxxxxx0000 on ${D}.`) }
  if (k === 'atm') { scb -= a; say('stanchart', at, `Dear Client, BDT ${tk(a)} was withdrawn from Acc. ending xxxxxxx0000 on ${D}. Your available balance is now BDT ${tk(scb)}`) }
  if (k === 'save') { scb -= a; sav += a; say('stanchart', at, `Dear Client, BDT ${tk(a)} has been transferred from Acc. ending xxxxxxx0000 on ${D}.`); ebl('credited', 'NPSB FUND TRANSFER', 20000) }
  if (k === 'load') { scb -= a; sav += a; say('stanchart', at, `Dear Client, BDT ${tk(a)} has been transferred from Acc. ending xxxxxxx0000 on ${D}.`); ebl('credited', 'NPSB FUND TRANSFER', 20000); sav -= a; bk += a; ebl('debited', 'EBL Skybanking MFS Transfer-bKash', 90000); say('bkash', at, `You have received deposit from iBanking of Tk ${tk(a)} from EBL. Fee Tk 0.00. Balance Tk ${tk(bk)}. TrxID DEMO${++id} at ${ds}`, 95000) }
  if (k === 'bk') { bk -= a; say('bkash', at, `Payment Tk ${tk(a)} to ${n} successful. Balance Tk ${tk(bk)}. TrxID DEMO${++id} at ${ds}`) }
  if (k === 'ebl') { sav -= a; say('ebl', at, `Purchase txn BDT ${a} from ${n}.Card 400000**0000 on ${D} ${c} AM BST.Your A/C 100**0111 Balance BDT ${sav}.`) }
 });
 const y = new Date(now - 864e5); say('stanchart', y, `Dear Client, BDT 640.00 have been paid at SUNRISE TRADERS using VISA Debit Card No. 4000xxxxxxxx0000 on ${two(y.getDate())}-${MN[y.getMonth()]}-${two(y.getFullYear() % 100)}.`);
 return { texts, cash };
})();
/* made-up receipts, laid out as the phone's reader reports them */
const RC = [
 ['GREEN BASKET GROCERY', 'Date: 01-01-2030', 'Item|Qty|Total', 'Rice 5kg|1|420.00', 'Cooking Oil 2L|1|380.00', 'Dish Soap|2|70.00', 'Milk 1L|2|190.00', 'Eggs 12pcs|1|150.00', 'Total|1210.00'],
 ['BLUE CUP COFFEE', '1 Cafe Latte|280.00', '1 Croissant|160.00', 'Total|440.00'], []];
const laid = R => { const o = []; let n = 0; R.forEach((r, i) => r.split('|').forEach((c, j, a) => { let x = j === 0 ? 60 : (j === a.length - 1 ? 900 : 640) - c.length * 14; c.split(' ').forEach(t => { o.push([t, x, 80 + i * 46, t.length * 14, 26, n, 92]); x += t.length * 14 + 14 }); n++ })); return o };
let nth = 0; const which = {};
window.Phone = { m: JSON.stringify({ cash: DEMO.cash }), f: {}, texts: () => JSON.stringify(DEMO.texts), load() { return this.m }, save(s) { this.m = s; return true }, copy() {}, send() { return 'My Financials demo.mfp' }, ask() {}, settings() {}, bars() {},
 photoNames() { return JSON.stringify(Object.keys(this.f)) }, photo(n) { return this.f[n] || '' }, dropPhoto(n) { return delete this.f[n] }, crop(f) { return this.f[f] || '' },
 movePhoto(f, id) { const t = id + f.slice(f.indexOf('-')); if (!this.f[f] || this.f[t]) return false; this.f[t] = this.f[f]; delete this.f[f]; return true },
 addPhoto(id) { const c = document.createElement('canvas'), g = c.getContext('2d'), n = Object.keys(this.f).length; c.width = 900; c.height = 1200; g.fillStyle = '#c9ced6'; g.fillRect(0, 0, 900, 1200); g.fillStyle = '#fff'; g.fillRect(170, 120, 560, 960); g.fillStyle = '#333'; g.font = '40px sans-serif'; ['SAMPLE RECEIPT', ...RC[n % 2].slice(1).map(x => x.split('|')[0])].forEach((t, i) => g.fillText(t, 220, 220 + i * 80)); this.f[id + '-' + (Date.now() + n) + '.jpg'] = c.toDataURL('image/jpeg', .8); setTimeout(() => photosIn(0), 30) },
 read(f) { which[f] ??= nth++ % 2; setTimeout(() => onRead(f, JSON.stringify({ w: 960, h: 1000, words: laid(RC[which[f]]) })), 40) } };
