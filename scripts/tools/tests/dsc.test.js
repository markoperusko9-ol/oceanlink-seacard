// DSC test stations: the reach model against the ITU-R reference program, the page's maps against the full maps,
// and the station data. Run: node --test scripts/tools/tests/dsc.test.js
// Fixtures: fixtures_dsc.json, built by gen_dsc_fixtures.js from the ITU-R Study Group 3 repository.
const test = require('node:test');
const assert = require('node:assert');
const path = require('path'), fs = require('fs'), zlib = require('zlib');
const ROOT = path.join(__dirname, '../../..');
const P = require(path.join(ROOT, 'tools/assets/dscprop.js'));
const FX = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures_dsc.json')));
const D2R = 0.0174532925;
// The reference program prints three decimals (two in its column reports); allow half a unit in the last place.
const near = (got, want, tol, msg) => assert.ok(Math.abs(got - want) <= tol, `${msg}: got ${got}, reference program printed ${want} (allowed ±${tol})`);
const noise = m => JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/assets/dsc/noise-' + String(m + 1).padStart(2, '0') + '.json')));
const key = (la, lo, h) => la.toPrecision(15) + ',' + lo.toPrecision(15) + ',' + h;
function replay(store) { return (la, lo, h) => { const v = store[key(la, lo, h)]; assert.ok(v, 'map read not in the fixture: ' + key(la, lo, h)); return v; }; }
function runCase(c, i) {
  const inp = c.inputs[i];
  return P.predict({ tx: { lat: inp.tx[0] * D2R, lng: inp.tx[1] * D2R }, rx: { lat: inp.rx[0] * D2R, lng: inp.rx[1] * D2R }, month: inp.month, hour: inp.hour, SSN: inp.SSN, f: inp.f,
    txpower: inp.txpower, Gt: 0, Gr: 0, BW: inp.BW, SNRr: inp.SNRr, ion: replay(c.ion), noise: noise(inp.month), manmade: inp.manmade, maxShort: inp.maxShort });
}
const mode = (p, n) => p.F2[n - 1];

test('P.533 port: Kranji to Beijing, every value of the reference program\'s parameter dump', () => {
  const c = FX.cases[0], w = c.want[0], p = runCase(c, 0);
  near(p.distance, w.distance, 0.0005, 'distance km'); near(p.BMUF, w.BMUF, 0.0005, 'basic MUF');
  for (const m of w.modes) { near(mode(p, m.n).BMUF, m.BMUF, 0.0005, m.n + 'F2 basic MUF'); near(mode(p, m.n).Lb, m.Lb, 0.0005, m.n + 'F2 basic loss'); near(mode(p, m.n).Ew, m.Ew, 0.0005, m.n + 'F2 field strength'); }
  near(p.Es, w.Es, 0.0005, 'field strength'); near(p.Pr, w.Pr, 0.0005, 'received power');
  for (const k of ['FaA', 'FaM', 'FaG', 'DuA', 'DlA']) near(p.noiseP[k], w[k], 0.0005, k);
  near(p.SNR, w.SNR, 0.0005, 'S/N'); near(p.BCR, w.BCR, 0.0005, 'basic circuit reliability');
});

test('P.533 port: 175 km path, all 24 hours, field strength, received power and noise', () => {
  const c = FX.cases[1];
  c.inputs.forEach((inp, i) => {
    const p = runCase(c, i), w = c.want[i], h = 'hour ' + (inp.hour + 1);
    near(p.Es, w.Es, 0.005, h + ' field strength'); near(p.Pr, w.Pr, 0.005, h + ' received power');
    for (const k of ['FaA', 'FaM', 'FaG', 'DuA', 'DlA']) near(p.noiseP[k], w[k], 0.005, h + ' ' + k);
  });
});

test('P.533 port: Moscow to Birmingham, 12 hours, dominant mode, its MUF, loss and elevation', () => {
  const c = FX.cases[2];
  c.inputs.forEach((inp, i) => {
    const p = runCase(c, i), w = c.want[i], h = 'hour ' + (inp.hour + 1), m = p.modes.find(x => x.mode === w.dominant);
    assert.ok(m, h + ': mode ' + w.dominant + ' missing');
    near(m.BMUF, w.domBMUF, 0.005, h + ' MUF'); near(m.Lb, w.domLb, 0.005, h + ' loss'); near(m.ele, w.domEle, 0.005, h + ' elevation');
  });
});

test('P.533 port: Caracas to Birmingham (7,405 km, five control points), 12 hours, MUF and loss of every mode', () => {
  const c = FX.cases[3];
  c.inputs.forEach((inp, i) => {
    const p = runCase(c, i);
    for (const m of c.want[i].modes) {
      near(mode(p, m.n).BMUF, m.BMUF, 0.0005, 'hour ' + (inp.hour + 1) + ' ' + m.n + 'F2 MUF');
      if (m.Lb < 300) near(mode(p, m.n).Lb, m.Lb, 0.0005, 'hour ' + (inp.hour + 1) + ' ' + m.n + 'F2 loss');
    }
  });
});

test('P.372 noise: two more reference cases', () => {
  for (const c of FX.noiseCases) {
    const nz = P.noise(noise(c.month), c.hour, c.lon * D2R, c.lat * D2R, c.f, c.manmade);
    for (const k of ['FaA', 'FaM', 'FaG', 'DuA', 'DlA']) near(nz[k], c.want[k], 0.005, c.name + ' ' + k);
  }
});

test('page maps (3-degree grid) against the full 1.5-degree maps: 2,000 random ship-to-station paths', () => {
  const grids = {};
  let agree = 0, n = 0; const d = [];
  for (const x of FX.paths) {
    if (!grids[x.m]) grids[x.m] = P.gridIon(P.decodeGrid(new Uint8Array(zlib.gunzipSync(fs.readFileSync(path.join(ROOT, 'tools/assets/dsc/iono-' + String(x.m + 1).padStart(2, '0') + '.bin.gz'))))));
    const L = P.LINK, p = P.predict({ tx: { lat: x.tx[0] * D2R, lng: x.tx[1] * D2R }, rx: { lat: x.rx[0] * D2R, lng: x.rx[1] * D2R }, month: x.m, hour: x.hr, SSN: x.ssn, f: P.BANDS[x.b],
      txpower: 10 * Math.log10(L.watts / 1000), Gt: 10 * Math.log10(L.efficiency), Gr: 0, BW: L.BW, SNRr: L.SNRr, ion: grids[x.m], noise: noise(x.m), manmade: L.manmade });
    assert.ok(isFinite(p.BCR), 'reliability is a number for ' + JSON.stringify(x));
    n++; if ((p.BCR >= 50) === (x.bcr >= 50)) agree++;
    d.push(Math.abs(p.BCR - x.bcr));
  }
  d.sort((a, b) => a - b);
  console.log(`   ${agree} of ${n} paths give the same faded / not faded answer; reliability differs by ${d[Math.floor(n * 0.95)].toFixed(2)} points or less on 95 % of paths`);
  assert.ok(agree / n >= 0.995, 'agreement ' + agree + '/' + n);
  assert.ok(d[Math.floor(n * 0.95)] <= 1, '95th percentile difference ' + d[Math.floor(n * 0.95)]);
});

test('reach: hours and the MF ground-wave rule', () => {
  assert.equal(P.hourIndex(Date.UTC(2026, 10, 27, 10, 20)), 9);   // 10:20 UTC is P.533 hour 10, index 9
  assert.equal(P.hourIndex(Date.UTC(2026, 10, 27, 23, 40)), 23);  // 23:40 rounds to hour 24
  assert.equal(P.hourIndex(Date.UTC(2026, 10, 27, 0, 10)), 23);   // 00:10 is hour 24 too
  const r = P.reach({ lat: 36.5, lon: 22 }, { lat: 37.6, lon: 21.5 }, 'MF', Date.UTC(2026, 10, 27, 12), null, 150);
  assert.equal(r.reason, 'ground'); assert.equal(r.ok, true);
  const far = P.reach({ lat: 0, lon: 0 }, { lat: 0, lon: 80 }, '8', Date.UTC(2026, 10, 27, 12), null, null);
  assert.equal(far.reason, 'far'); assert.equal(far.ok, null);
});

test('station data: ITU MARS list, well formed', () => {
  const d = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/assets/dsc/stations.json')));
  const BANDS = ['MF', '4', '6', '8', '12', '16'];
  assert.ok(d.stations.length >= 200, 'stations ' + d.stations.length);
  let hf = 0;
  for (const s of d.stations) {
    assert.ok(s.n && s.cn && s.s.length, 'station ' + s.id);
    for (const x of s.s) {
      assert.match(x[0], /^\d{9}$/, s.n + ' MMSI');
      assert.ok(Math.abs(x[1]) <= 90 && Math.abs(x[2]) <= 180, s.n + ' position');
      assert.ok(Object.keys(x[4]).length && Object.keys(x[4]).every(b => BANDS.includes(b)), s.n + ' bands');
      if (x[5] !== undefined) assert.ok(x[5] > 0 && x[5] <= 600, s.n + ' MF range');
    }
    if (s.s.some(x => Object.keys(x[4]).some(b => b !== 'MF'))) hf++;
  }
  assert.ok(hf >= 70, 'stations with HF ' + hf);
  const r12 = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/assets/dsc/r12.json')));
  assert.ok(Object.values(r12.r12).every(v => v >= 0 && v < 300));
});
