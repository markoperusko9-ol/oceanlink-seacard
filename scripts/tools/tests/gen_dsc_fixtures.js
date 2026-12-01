// Builds fixtures_dsc.json for dsc.test.js from the ITU-R Study Group 3 HF software repository
// (github.com/ITU-R-Study-Group-3/ITU-R-HF), which holds the P.1239 maps, the P.372 coefficients and the output files
// of the reference program (ITURHFProp 14.2) for its own test inputs.
// Run: node scripts/tools/tests/gen_dsc_fixtures.js /path/to/ITU-R-HF
// What it stores:
//  - for each reference case, the inputs, the values the reference program printed (parsed from its .out files), and
//    every ionospheric-map value the model reads on the way, recorded from the full maps exactly as the reference
//    program reads them, so the test runs without the 130 MB of maps;
//  - 2,000 random ship-to-station paths worked on the full 1.5-degree maps, to compare with the page's 3-degree maps.
const fs = require('fs'), path = require('path'), zlib = require('zlib');
const ROOT = path.join(__dirname, '../../..');
const P = require(path.join(ROOT, 'tools/assets/dscprop.js'));
const SRC = process.argv[2];
const D2R = 0.0174532925, PI = Math.PI;

function loadMonth(m) {
  const b = fs.readFileSync(path.join(SRC, 'P533/Data/ionos' + String(m + 1).padStart(2, '0') + '.bin'));
  const n = 24 * 241 * 121 * 2;
  return { f: new Float32Array(b.buffer.slice(b.byteOffset + 5, b.byteOffset + 5 + 4 * n)), m: new Float32Array(b.buffer.slice(b.byteOffset + 15 + 4 * n, b.byteOffset + 15 + 8 * n)) };
}
const idx = (s, j, k, h) => ((s * 241 + j) * 121 + k) * 24 + h;
// The reference program's lookup (P533 CalculateCPParameters.c IonosphericParameters), including its choice of the
// four neighbours and of the interpolation weights.
function ituIon(M) {
  const inc = 1.5 * D2R, lng = 241, lat = 121, zl = 60, zg = 120, ti = x => x < 0 ? Math.ceil(x) : Math.floor(x);
  return function (la, lo, hour) {
    let UL = {}, UR = {}, LR = {}, LL = {};
    if (la >= 0) {
      if (lo >= 0) {
        LL.k = zl + ti(la / inc); LL.j = zg + ti(lo / inc); LR.k = LL.k; LR.j = LL.j + 1; UR.k = LL.k + 1; UR.j = LL.j + 1; UL.k = LL.k + 1; UL.j = LL.j;
        if (LL.j !== lng - 1) { if (LL.k === lat - 1) { UR.k = LL.k; UL.k = LL.k; } } else if (LL.k !== lat - 1) { LR.j = 0; UR.j = 0; } else { LR.k = LL.k; LR.j = 0; UR.k = LL.k; UR.j = 0; UL.k = LL.k; UL.j = LL.j; }
      } else {
        LR.k = zl + ti(la / inc); LR.j = zg + ti(lo / inc); LL.k = LR.k; LL.j = LR.j - 1; UL.k = LR.k + 1; UL.j = LR.j - 1; UR.k = LR.k + 1; UR.j = LR.j;
        if (LR.j !== 0) { if (LR.k === lat - 1) { UR.k = LR.k; UL.k = LR.k; } } else if (LR.k !== lat - 1) { LL.j = lng - 1; UL.j = lng - 1; } else { LL.k = LR.k; LL.j = lng - 1; UR.k = LR.k; UR.j = LR.j; UL.k = LR.k; UL.j = lng - 1; }
      }
    } else if (lo >= 0) {
      UL.k = zl + ti(la / inc); UL.j = zg + ti(lo / inc); UR.k = UL.k; UR.j = UL.j + 1; LL.k = UL.k - 1; LL.j = UL.j; LR.k = UL.k - 1; LR.j = UL.j + 1;
      if (UL.j !== lng - 1) { if (UL.k === 0) { LL.k = UL.k; LR.k = UL.k; } } else if (UL.k !== 0) { LR.j = 0; UR.j = 0; } else { LR.k = UL.k; LR.j = 0; UR.k = UL.k; UR.j = 0; LL.k = UL.k; LL.j = UL.j; }
    } else {
      UR.k = zl + ti(la / inc); UR.j = zg + ti(lo / inc); UL.k = UR.k; UL.j = UR.j - 1; LL.k = UR.k - 1; LL.j = UR.j - 1; LR.k = UR.k - 1; LR.j = UR.j;
      if (UR.j !== 0) { if (UR.k === 0) { LR.k = UR.k; LL.k = UR.k; } } else if (UR.k !== 0) { LL.j = lng - 1; UL.j = lng - 1; } else { LR.k = UR.k; LR.j = UR.j; LL.k = UR.k; LL.j = lng - 1; UL.k = UR.k; UL.j = lng - 1; }
    }
    const r = Math.abs(la / inc) - Math.floor(Math.abs(la / inc)), c = Math.abs(lo / inc) - Math.floor(Math.abs(lo / inc));
    const bil = (A, s) => A[idx(s, LL.j, LL.k, hour)] * (1 - r) * (1 - c) + A[idx(s, UL.j, UL.k, hour)] * r * (1 - c) + A[idx(s, LR.j, LR.k, hour)] * (1 - r) * c + A[idx(s, UR.j, UR.k, hour)] * r * c;
    return { f: [bil(M.f, 0), bil(M.f, 1)], m: [bil(M.m, 0), bil(M.m, 1)] };
  };
}
// Ordinary bilinear interpolation of the same 1.5-degree maps (as the page reads its 3-degree maps).
function plainIon(M) {
  const inc = 1.5 * D2R;
  return function (la, lo, hour) {
    let x = Math.min(Math.max((lo + PI) / inc, 0), 240 - 1e-9), y = Math.min(Math.max((la + PI / 2) / inc, 0), 120 - 1e-9);
    const j = Math.floor(x), k = Math.floor(y), fx = x - j, fy = y - k;
    const b = (A, s) => A[idx(s, j, k, hour)] * (1 - fx) * (1 - fy) + A[idx(s, j + 1, k, hour)] * fx * (1 - fy) + A[idx(s, j, k + 1, hour)] * (1 - fx) * fy + A[idx(s, j + 1, k + 1, hour)] * fx * fy;
    return { f: [b(M.f, 0), b(M.f, 1)], m: [b(M.m, 0), b(M.m, 1)] };
  };
}
const noise = m => JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/assets/dsc/noise-' + String(m + 1).padStart(2, '0') + '.json')));
const key = (la, lo, h) => la.toPrecision(15) + ',' + lo.toPrecision(15) + ',' + h;
function recorder(ion, store) { return (la, lo, h) => { const v = ion(la, lo, h); store[key(la, lo, h)] = v; return v; }; }
const outFile = f => fs.readFileSync(path.join(SRC, 'ITURHFProp/Bin', f), 'latin1');
const rows = f => outFile(f).split(/\r?\n/).filter(l => /^\d\d,/.test(l)).map(l => l.split(',').map(x => x.trim()));

const cases = [];
// 1. Kranji to Beijing, January, 02 UTC, SSN 140, 6.2 MHz: the full parameter dump (itu_old.out).
{
  const t = outFile('itu_old.out'), g = re => +re.exec(t)[1], store = {};
  const inp = { tx: [1.42, 103.73], rx: [40.0, 116.4], month: 0, hour: 1, SSN: 140, f: 6.2, txpower: 0, BW: 1000, SNRr: 10, manmade: 'RURAL' };
  const modes = [...t.matchAll(/F2 Mode (\d)[\s\S]*?basic MUF\s*=\s*([\d.]+)[\s\S]*?Basic Loss \(< 7000 km\)\s*=\s*([\d.\-]+)[\s\S]*?Median Field Strength\s*=\s*([\d.\-]+)/g)]
    .filter(m => +m[2] > 0).map(m => ({ n: +m[1], BMUF: +m[2], Lb: +m[3], Ew: +m[4] }));
  const want = { distance: g(/distance =\s*([\d.]+)/), BMUF: g(/basic MUF\s*=\s*([\d.]+)/), Es: g(/Field Strength \(7000 km > D\)\s*=\s*([\d.\-]+)/), Pr: g(/Median Rx power =\s*([\d.\-]+)/),
    FaA: g(/Atmospheric noise\s+=\s*([\d.\-]+)/), FaM: g(/Man made noise\s+=\s*([\d.\-]+)/), FaG: g(/Galactic noise\s+=\s*([\d.\-]+)/),
    DuA: g(/Atmospheric noise upper decile =\s*([\d.\-]+)/), DlA: g(/Atmospheric noise lower decile =\s*([\d.\-]+)/),
    SNR: g(/Monthly median resultant signal-to-noise ratio =\s*([\d.\-]+)/), BCR: g(/Basic Circuit Reliability\s+=\s*([\d.\-]+)/), modes };
  run(inp, ituIon(loadMonth(0)), store);
  cases.push({ name: 'Kranji to Beijing (4,477 km), January, 02 UTC, 6.2 MHz: itu_old.out', inputs: [inp], want: [want], ion: store });
}
// 2. Luxembourg to Bockhacken (175 km), August, SSN 37, 6.1 MHz, every hour: field strength, received power, noise (1-8-84.out).
{
  const store = {}, M = ituIon(loadMonth(7)), inputs = [], want = [];
  for (const r of rows('1-8-84.out')) {
    const inp = { tx: [49.6666666667, 6.31666666667], rx: [51.1166666667, 7.26666666667], month: 7, hour: +r[1] - 1, SSN: 37, f: 6.1, txpower: 0, BW: 1000, SNRr: 10, manmade: 'RURAL' };
    run(inp, M, store); inputs.push(inp);
    want.push({ Es: +r[6], Pr: +r[7], FaA: +r[8], FaM: +r[9], FaG: +r[10], DuA: +r[11], DlA: +r[12] });
  }
  cases.push({ name: 'Luxembourg to Bockhacken (175 km), August, 24 hours, 6.1 MHz: 1-8-84.out', inputs, want, ion: store });
}
// 3. Moscow to Birmingham, May, SSN 10, 14 MHz, every second hour: dominant mode, its basic MUF, loss and elevation.
{
  const store = {}, M = ituIon(loadMonth(4)), inputs = [], want = [];
  for (const r of rows('moscow_201805_10_31_B4.out')) {
    const inp = { tx: [55.75, 37.58], rx: [52.4862, -1.8904], month: 4, hour: +r[1] - 1, SSN: 10, f: 14, txpower: -10, BW: 1, SNRr: 31, manmade: 'RESIDENTIAL' };
    run(inp, M, store); inputs.push(inp);
    want.push({ dominant: r[8].trim(), domLb: +r[11], domBMUF: +r[17], domEle: +r[9] });
  }
  cases.push({ name: 'Moscow to Birmingham, May, 12 hours, 14 MHz: moscow_201805_10_31_B4.out', inputs, want, ion: store });
}
// 4. Caracas to Birmingham (7,405 km), May, SSN 10, 14 MHz: basic MUF and loss of every F2 mode (caracas dump).
{
  const store = {}, M = ituIon(loadMonth(4)), inputs = [], want = [];
  for (const b of outFile('caracas_201805_10_31_B4.out').split('DumpPathData').slice(1)) {
    const hm = /Hour\s*=\s*(\d+)/.exec(b); if (!hm) continue;
    const hr = +hm[1];
    const modes = [...b.matchAll(/F2 Mode (\d)[\s\S]*?basic MUF\s*=\s*([\d.]+)[\s\S]*?Basic Loss \(< 7000 km\)\s*=\s*([\d.\-]+)/g)].filter(m => +m[2] > 0).map(m => ({ n: +m[1], BMUF: +m[2], Lb: +m[3] }));
    const inp = { tx: [10.48, -66.9], rx: [52.4862, -1.8904], month: 4, hour: hr - 1, SSN: 10, f: 14, txpower: -10, BW: 1, SNRr: 31, manmade: 'RESIDENTIAL', maxShort: 9000 };
    run(inp, M, store); inputs.push(inp); want.push({ modes });
  }
  cases.push({ name: 'Caracas to Birmingham (7,405 km), May, 14 MHz: caracas_201805_10_31_B4.out', inputs, want, ion: store });
}
// 5. Noise only: 1-5-85.out (Bockhacken, May, 20 UTC, 6.1 MHz, rural) and 164-1-78.out (40N 10E, February, 08 UTC, 10 MHz, residential).
const noiseCases = [['1-5-85.out', 51.1166666667, 7.26666666667, 4, 20, 6.1, 'RURAL'], ['164-1-78.out', 40, 10, 1, 8, 10, 'RESIDENTIAL']].map(([f, la, lo, mo, hr, fr, mm]) => {
  const r = rows(f)[0];
  return { name: f, lat: la, lon: lo, month: mo, hour: hr - 1, f: fr, manmade: mm, want: { FaA: +r[3], FaM: +r[4], FaG: +r[5], DuA: +r[6], DlA: +r[7] } };
});

function toPath(inp, ion) {
  return { tx: { lat: inp.tx[0] * D2R, lng: inp.tx[1] * D2R }, rx: { lat: inp.rx[0] * D2R, lng: inp.rx[1] * D2R }, month: inp.month, hour: inp.hour, SSN: inp.SSN, f: inp.f,
    txpower: inp.txpower, Gt: 0, Gr: 0, BW: inp.BW, SNRr: inp.SNRr, ion, noise: noise(inp.month), manmade: inp.manmade, maxShort: inp.maxShort };
}
function run(inp, ion, store) { return P.predict(toPath(inp, recorder(ion, store))); }

// 6. Random ship-to-station paths on the full maps, read the ordinary way.
const ST = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/assets/dsc/stations.json'))).stations;
const sites = []; ST.forEach(s => s.s.forEach(x => Object.keys(x[4]).forEach(b => sites.push({ lat: x[1], lon: x[2], b }))));
let seed = 12345; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
const L = P.LINK, full = {}, paths = [];
while (paths.length < 2000) {
  const st = sites[Math.floor(rnd() * sites.length)];
  if (st.b === 'MF' && rnd() < 0.5) continue;
  const dkm = 300 + rnd() * 4700, brg = rnd() * 2 * PI, d = dkm / 6371.009, la1 = st.lat * D2R, lo1 = st.lon * D2R;
  const la2 = Math.asin(Math.sin(la1) * Math.cos(d) + Math.cos(la1) * Math.sin(d) * Math.cos(brg));
  const lo2 = lo1 + Math.atan2(Math.sin(brg) * Math.sin(d) * Math.cos(la1), Math.cos(d) - Math.sin(la1) * Math.sin(la2));
  const m = Math.floor(rnd() * 12), hr = Math.floor(rnd() * 24), ssn = Math.round(20 + rnd() * 100);
  if (!full[m]) full[m] = plainIon(loadMonth(m));
  const tx = [+(la2 / D2R).toFixed(4), +(Math.atan2(Math.sin(lo2), Math.cos(lo2)) / D2R).toFixed(4)];
  const p = P.predict({ tx: { lat: tx[0] * D2R, lng: tx[1] * D2R }, rx: { lat: st.lat * D2R, lng: st.lon * D2R }, month: m, hour: hr, SSN: ssn, f: P.BANDS[st.b],
    txpower: 10 * Math.log10(L.watts / 1000), Gt: 10 * Math.log10(L.efficiency), Gr: 0, BW: L.BW, SNRr: L.SNRr, ion: full[m], noise: noise(m), manmade: L.manmade });
  paths.push({ tx, rx: [st.lat, st.lon], m, hr, ssn, b: st.b, bcr: +p.BCR.toFixed(3) });
}
fs.writeFileSync(path.join(__dirname, 'fixtures_dsc.json'), JSON.stringify({ source: 'ITU-R Study Group 3, ITURHFProp 14.2 test outputs and P.1239 maps', cases, noiseCases, paths }));
console.log('fixtures_dsc.json:', cases.map(c => c.inputs.length + ' runs, ' + Object.keys(c.ion).length + ' map reads').join('; '), '; paths', paths.length);
