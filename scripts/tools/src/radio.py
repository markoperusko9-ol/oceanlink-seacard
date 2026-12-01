"""Tool definitions: radio. DSC test stations (station data in tools/assets/dsc, reach model in tools/assets/dscprop.js)."""
from build import latlon, date

G = '/guides/'
TOOLS = []

TOOLS.append(dict(
    slug='dsc-test-call-stations', cat='Bridge watch', scripts=['dscprop.js'],
    name='DSC test stations',
    blurb='Which coast station to send the weekly MF/HF DSC test call to, and on which band right now.',
    icon='<path d="M4.9 16.1a10 10 0 0 1 0-14.2"/><path d="M7.8 13.2a6 6 0 0 1 0-8.4"/><path d="M19.1 1.9a10 10 0 0 1 0 14.2"/><path d="M16.2 4.8a6 6 0 0 1 0 8.4"/><circle cx="12" cy="9" r="2"/><path d="M12 11v11"/>',
    title='DSC Test Call Stations: MF/HF Coast Stations Near You | Ocean Link',
    h1='DSC test stations: where to send the weekly test call',
    desc='Free tool for the weekly MF/HF DSC test call. Enter your position to see the nearest coast stations that keep DSC watch, their MMSI, which bands reach them at this hour (ITU-R P.533) and whether ships report them answering.',
    lead='Enter your position. The coast stations that keep MF/HF DSC watch come up nearest first, with their MMSI. Each band is coloured by what ships have reported lately, and faded where it usually will not reach at this hour. Tested one? Report it: it helps the next ship.',
    form=(
        '<h2>Your position</h2><div class="fields">'
        + latlon('lat', 'Latitude', '', '', 'N', 'lat')
        + latlon('lon', 'Longitude', '', '', 'E', 'lon')
        + '<div class="f full"><button type="button" class="btn ghost" id="gps">Use the phone\'s GPS</button><small id="gpsmsg"></small></div>'
        + '</div><h2>Time of the test</h2><div class="fields">'
        + date('date', 'Date (UTC)')
        + '<div class="f"><span class="l">Time (UTC): h, min</span><div class="row">'
          '<input id="hh" type="text" inputmode="numeric" placeholder="hh" aria-label="Hours UTC" autocomplete="off">'
          '<input id="mm" type="text" inputmode="numeric" placeholder="mm" aria-label="Minutes UTC" autocomplete="off"></div></div>'
        + '</div>'),
    script=r'''
(function () {
  var U = OLUI, P = OLProp, $ = U.$;
  var API = 'https://oceanlinkai.com/api/1.1/wf/', A = '/tools/assets/dsc/';
  var BANDS = ['MF', '4', '6', '8', '12', '16'], BNAME = { MF: '2187.5 kHz', '4': '4207.5 kHz', '6': '6312 kHz', '8': '8414.5 kHz', '12': '12577 kHz', '16': '16804.5 kHz' };
  var ST = null, R12 = null, MONTHS = {}, REPORTS = null, REPERR = false, SHOWN = 8, OPEN = {}, LAST = null;
  var now = new Date();
  $('date').value = now.toISOString().slice(0, 10);
  $('hh').value = ('0' + now.getUTCHours()).slice(-2); $('mm').value = ('0' + now.getUTCMinutes()).slice(-2);
  try { var saved = JSON.parse(localStorage.getItem('olDscPos') || 'null'); if (saved) setPos(saved.lat, saved.lon); } catch (e) { /* storage blocked */ }

  function setPos(lat, lon) {
    function put(p, v, w) { var a = Math.abs(v), d = Math.floor(a), m = (a - d) * 60; if (+m.toFixed(1) >= 60) { d += 1; m = 0; }
      $(p + 'd').value = ('000' + d).slice(-w); $(p + 'm').value = (m < 10 ? '0' : '') + m.toFixed(1); }
    put('lat', lat, 2); $('lath').value = lat < 0 ? 'S' : 'N';
    put('lon', lon, 3); $('lonh').value = lon < 0 ? 'W' : 'E';
  }
  $('gps').addEventListener('click', function () {
    var m = $('gpsmsg');
    if (!navigator.geolocation) { m.textContent = 'This browser has no location service. Type the position.'; return; }
    m.textContent = 'Getting a fix…';
    navigator.geolocation.getCurrentPosition(function (p) {
      setPos(p.coords.latitude, p.coords.longitude); m.textContent = 'Position from the phone, ±' + Math.round(p.coords.accuracy) + ' m.'; run();
    }, function () { m.textContent = 'No fix from the phone here. Type the position.'; }, { enableHighAccuracy: true, timeout: 20000, maximumAge: 600000 });
  });

  function getJSON(u) { return fetch(u).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function gunzip(buf) {
    var b = new Uint8Array(buf);
    if (!(b[0] === 0x1f && b[1] === 0x8b)) return Promise.resolve(b); // already decoded by the server
    if (typeof DecompressionStream === 'undefined') return Promise.reject(new Error('no gzip'));
    return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer().then(function (x) { return new Uint8Array(x); });
  }
  function month(m) { // the P.1239 maps and P.372 noise for one month, fetched once
    if (!MONTHS[m]) {
      var mm = ('0' + (m + 1)).slice(-2);
      MONTHS[m] = Promise.all([fetch(A + 'iono-' + mm + '.bin.gz').then(function (r) { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then(gunzip),
        getJSON(A + 'noise-' + mm + '.json')]).then(function (x) { return { ion: P.gridIon(P.decodeGrid(x[0])), noise: x[1] }; });
      MONTHS[m].catch(function () { delete MONTHS[m]; });
    }
    return MONTHS[m];
  }
  function r12For(ms) {
    if (!R12) return null;
    var d = new Date(ms), k = d.getUTCFullYear() + '-' + ('0' + (d.getUTCMonth() + 1)).slice(-2), keys = Object.keys(R12.r12).sort();
    if (R12.r12[k] !== undefined) return R12.r12[k];
    return k < keys[0] ? R12.r12[keys[0]] : R12.r12[keys[keys.length - 1]];
  }
  function loadReports() {
    return fetch(API + 'dsc_test_reports').then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function (t) { REPORTS = JSON.parse(t); REPERR = false; }).catch(function () { REPORTS = []; REPERR = true; });
  }
  // Ship reports of the last 30 days for one station MMSI and band: counts, and the latest.
  function rep(mmsi, band) {
    var a = 0, n = 0, last = null;
    (REPORTS || []).forEach(function (r) {
      if (r.m !== mmsi || r.b !== band) return;
      if (r.a) a++; else n++;
      if (!last || r.t > last.t) last = r;
    });
    return { a: a, n: n, last: last };
  }
  function ago(iso) {
    var h = (Date.now() - Date.parse(iso)) / 3600000;
    if (h < 1) return 'less than an hour ago';
    if (h < 48) return Math.round(h) + ' h ago';
    return Math.round(h / 24) + ' days ago';
  }
  function hours(h) { return !h || h === 'H24' ? '' : h === 'HX' ? 'no fixed hours' : h; }
  function brgTo(a, b) {
    var p1 = a.lat * Math.PI / 180, p2 = b.lat * Math.PI / 180, dl = (b.lon - a.lon) * Math.PI / 180;
    return Math.atan2(Math.sin(dl) * Math.cos(p2), Math.cos(p1) * Math.sin(p2) - Math.sin(p1) * Math.cos(p2) * Math.cos(dl)) * 180 / Math.PI;
  }

  // For each station: per band, the site that keeps that band nearest the ship, and its reach now.
  function evaluate(ship, ms, data) {
    var list = ST.stations.map(function (s) {
      var best = {}, dmin = Infinity, site0 = null;
      s.s.forEach(function (x) {
        var km = P.gcDistance({ lat: ship.lat * Math.PI / 180, lng: ship.lon * Math.PI / 180 }, { lat: x[1] * Math.PI / 180, lng: x[2] * Math.PI / 180 });
        if (km < dmin) { dmin = km; site0 = x; }
        Object.keys(x[4]).forEach(function (b) { if (!best[b] || km < best[b].km) best[b] = { km: km, x: x }; });
      });
      return { s: s, km: dmin, site: site0, best: best };
    }).sort(function (a, b) { return a.km - b.km; }).slice(0, 40);
    list.forEach(function (e) {
      e.bands = {};
      BANDS.forEach(function (b) {
        var bb = e.best[b]; if (!bb) return;
        var r = data ? P.reach(ship, { lat: bb.x[1], lon: bb.x[2] }, b, ms, data, bb.x[5]) : null;
        e.bands[b] = { mmsi: bb.x[0], hours: bb.x[4][b], r: r, rep: rep(bb.x[0], b) };
      });
      e.any = BANDS.some(function (b) { return e.bands[b] && e.bands[b].r && e.bands[b].r.ok; });
    });
    list.sort(function (a, b) { return ((a.s.x ? 2 : 0) + (a.any ? 0 : 1)) - ((b.s.x ? 2 : 0) + (b.any ? 0 : 1)) || a.km - b.km; });
    return list;
  }
  function chipClass(c) {
    var cl = 'chip', last = c.rep.last;
    if (c.r && c.r.ok === false) cl += ' out';
    if (last) cl += last.a ? ' ans' : ' no';
    return cl;
  }
  function bandText(b, c) {
    var t = '<b>' + (b === 'MF' ? 'MF ' : b + ' MHz ') + '(' + BNAME[b] + ')</b>: ';
    if (!c.r) t += 'reach not worked out (no map data loaded). ';
    else if (c.r.reason === 'ground') t += 'within the station\'s ground-wave range, day and night. ';
    else if (c.r.reason === 'far') t += 'over 7,000 km away; this tool does not predict paths that long. ';
    else t += (c.r.ok ? 'usually gets through at this hour' : 'usually out of reach at this hour') + ': on about ' + Math.round(c.r.bcr) + '% of days this month (ITU-R P.533). ';
    if (c.rep.a + c.rep.n) t += 'Ship reports, last 30 days: ' + c.rep.a + ' answered, ' + c.rep.n + ' no answer. Last report ' + ago(c.rep.last.t) + ': ' + (c.rep.last.a ? 'answered.' : 'no answer.');
    else t += 'No ship reports in the last 30 days.';
    var h = hours(c.hours);
    if (h) t += ' Watch hours: ' + U.esc(h) + '.';
    return t;
  }
  function card(e, i, ship) {
    var s = e.s, id = 'st' + s.id, mmsis = [];
    BANDS.forEach(function (b) { if (e.bands[b] && mmsis.indexOf(e.bands[b].mmsi) < 0) mmsis.push(e.bands[b].mmsi); });
    var h = '<div class="st' + (s.x ? ' notest' : '') + '" id="' + id + '"><div class="sth"><div><b>' + U.esc(s.n) + '</b><small>' + U.esc(s.cn) +
      (e.site && e.site[3] ? ' · ' + U.esc(e.site[3]) : '') + '</small></div><div class="dist">' + U.big(e.km / 1.852, 0) + ' nm<small>' +
      U.brg(brgTo(ship, { lat: e.site[1], lon: e.site[2] }), 0) + 'T</small></div></div>';
    h += '<div class="mmsi">' + mmsis.map(function (m) { return '<button type="button" class="copy" data-m="' + m + '">MMSI <b>' + m + '</b></button>'; }).join('') + '</div>';
    h += '<div class="chips">' + BANDS.map(function (b) {
      var c = e.bands[b]; if (!c) return '';
      return '<button type="button" class="' + chipClass(c) + '" data-st="' + s.id + '" data-b="' + b + '">' + (b === 'MF' ? 'MF' : b) + '</button>';
    }).join('') + '</div>';
    var open = OPEN[s.id];
    if (open && e.bands[open]) h += '<p class="bandinfo">' + bandText(open, e.bands[open]) + '</p>';
    if (s.x) h += '<div class="msg crit">Its ITU entry says this station does not acknowledge test calls. Pick another station.</div>';
    if (s.nt && s.nt.length) h += '<ul class="nt">' + s.nt.map(function (n) { return '<li>' + U.esc(n) + '</li>'; }).join('') + '</ul>';
    h += '<div class="repwrap" id="rw' + s.id + '"><button type="button" class="btn ghost sm rep" data-st="' + s.id + '">Report a test</button></div></div>';
    return h;
  }
  function render(ship, ms, list, note) {
    var first = null;
    list.some(function (e) {
      if (e.s.x) return false;
      var bs = BANDS.filter(function (b) { var c = e.bands[b]; return c && c.r && c.r.ok; });
      if (!bs.length) return false;
      bs.sort(function (a, b) {
        var ca = e.bands[a], cb = e.bands[b], ra = ca.rep.last && ca.rep.last.a ? 1 : 0, rb = cb.rep.last && cb.rep.last.a ? 1 : 0;
        return rb - ra || ((cb.r.bcr || 101) - (ca.r.bcr || 101));
      });
      first = { e: e, b: bs[0] }; return true;
    });
    var h = '';
    if (first) {
      var c = first.e.bands[first.b];
      h += '<div class="label">Try first</div><div class="big" id="r_first">' + U.esc(first.e.s.n) + '</div><p class="sub" id="r_firstsub">' +
        (first.b === 'MF' ? 'MF, 2187.5 kHz' : first.b + ' MHz, ' + BNAME[first.b]) + ' · MMSI ' + c.mmsi + ' · ' + U.big(c.r.km / 1.852, 0) + '&nbsp;nm</p>';
    } else h += '<div class="label">Nearest stations</div><p class="sub">No band to the nearest stations is predicted to get through at this hour. The list is nearest first; try 8 MHz and the bands that are not faded.</p>';
    if (note) h += '<div class="msg">' + note + '</div>';
    h += '<div class="legend"><span><i class="chip ans">8</i>answered lately</span><span><i class="chip no">8</i>no answer lately</span>' +
      '<span><i class="chip">8</i>no reports</span><span><i class="chip out">8</i>usually out of reach now</span></div>';
    h += '<div class="stlist">' + list.slice(0, SHOWN).map(function (e, i) { return card(e, i, ship); }).join('') + '</div>';
    if (list.length > SHOWN) h += '<button type="button" class="btn ghost more" id="more">Show more stations</button>';
    h += '<p class="src">Stations: ITU MARS coast-station list, ' + U.esc(ST.retrieved) + '. Tap a band for its reach and reports.</p>';
    U.out('res', h);
  }
  function wire() {
    var res = $('res');
    res.addEventListener('click', function (ev) {
      var t = ev.target.closest('button'); if (!t) return;
      if (t.id === 'more') { SHOWN += 8; redraw(); return; }
      if (t.classList.contains('copy')) {
        var m = t.dataset.m;
        if (navigator.clipboard) navigator.clipboard.writeText(m).then(function () { t.classList.add('done'); setTimeout(function () { t.classList.remove('done'); }, 1200); }, function () {});
        return;
      }
      if (t.classList.contains('chip') && t.dataset.st) { var k = +t.dataset.st; OPEN[k] = OPEN[k] === t.dataset.b ? null : t.dataset.b; redraw(); return; }
      if (t.classList.contains('rep')) { openReport(+t.dataset.st); return; }
      if (t.classList.contains('rb')) { t.parentNode.querySelectorAll('.rb').forEach(function (x) { x.classList.toggle('on', x === t); }); return; }
      if (t.classList.contains('ra')) { t.parentNode.querySelectorAll('.ra').forEach(function (x) { x.classList.toggle('on', x === t); }); return; }
      if (t.classList.contains('send')) { send(+t.dataset.st, t); return; }
    });
  }
  function redraw() { if (LAST) render(LAST.ship, LAST.ms, LAST.list, LAST.note); }
  function findEntry(id) { var f = null; LAST.list.forEach(function (e) { if (e.s.id === id) f = e; }); return f; }
  function openReport(id) {
    var e = findEntry(id), w = $('rw' + id); if (!e || !w) return;
    var bs = BANDS.filter(function (b) { return e.bands[b]; });
    w.innerHTML = '<div class="repf"><div class="label">Band you tested</div><div class="seg">' + bs.map(function (b) {
      return '<button type="button" class="rb" data-b="' + b + '">' + (b === 'MF' ? 'MF' : b + ' MHz') + '</button>'; }).join('') +
      '</div><div class="label">Did the station acknowledge?</div><div class="seg"><button type="button" class="ra" data-a="1">Yes, it answered</button><button type="button" class="ra" data-a="0">No answer</button></div>' +
      '<p class="src">Saved with the date and time set above and your position rounded to 0.1°. No sign-in, no ship name.</p>' +
      '<button type="button" class="btn send" data-st="' + id + '">Send report</button><small class="repmsg"></small></div>';
  }
  function send(id, btn) {
    var e = findEntry(id), w = $('rw' + id), msg = w.querySelector('.repmsg');
    var b = w.querySelector('.rb.on'), a = w.querySelector('.ra.on');
    if (!b || !a) { msg.textContent = 'Pick the band and whether it answered.'; return; }
    var ms = LAST.ms, body = { mmsi: e.bands[b.dataset.b].mmsi, band: b.dataset.b, answered: a.dataset.a === '1', test_time: new Date(ms).toISOString(),
      lat: Math.round(LAST.ship.lat * 10) / 10, lon: Math.round(LAST.ship.lon * 10) / 10 };
    btn.disabled = true; msg.textContent = 'Sending…';
    fetch(API + 'dsc_test_report', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) {
        if (!j || j.status !== 'success') throw new Error('not saved');
        (REPORTS = REPORTS || []).push({ m: body.mmsi, b: body.band, a: body.answered, t: body.test_time, la: String(body.lat), lo: String(body.lon) });
        return run(true).then(function () {
          var w2 = $('rw' + id); if (w2) w2.innerHTML = '<p class="thanks">Report saved. Thank you: the next ship sees it now.</p>';
        });
      })
      .catch(function () { btn.disabled = false; msg.textContent = 'Could not send it just now. Check the connection and try again.'; });
  }

  function run(keepOpen) {
    var lat = U.latlon('lat', 90), lon = U.latlon('lon', 180), ms = U.dateMs(U.val('date'), U.num('hh'), U.num('mm'));
    if (isNaN(lat) || isNaN(lon)) { U.need('res', 'Enter your position, or use the phone\'s GPS.'); return Promise.resolve(); }
    if (isNaN(ms)) { U.need('res', 'Enter the date and the time in UTC, hours 0 to 23.'); return Promise.resolve(); }
    if (!ST) { U.need('res', 'Loading the station list…'); return Promise.resolve(); }
    try { localStorage.setItem('olDscPos', JSON.stringify({ lat: lat, lon: lon })); } catch (e) { /* storage blocked */ }
    if (keepOpen !== true) SHOWN = 8;
    var ship = { lat: lat, lon: lon }, m = new Date(ms).getUTCMonth(), r12 = r12For(ms);
    var note = REPERR ? 'Ship reports could not be loaded just now, so the bands are not coloured.' : '';
    return month(m).then(function (d) {
      d.r12 = r12;
      var list = evaluate(ship, ms, r12 === null ? null : d);
      LAST = { ship: ship, ms: ms, list: list, note: note };
      render(ship, ms, list, note);
    }, function () {
      var list = evaluate(ship, ms, null);
      LAST = { ship: ship, ms: ms, list: list, note: note + ' The reach maps could not be loaded, so no band is faded.' };
      render(ship, ms, list, LAST.note);
    });
  }
  wire();
  U.need('res', 'Loading the station list…');
  Promise.all([getJSON(A + 'stations.json'), getJSON(A + 'r12.json').catch(function () { return null; }), loadReports()]).then(function (x) {
    ST = x[0]; R12 = x[1]; U.live(run);
  }, function () { U.need('res', 'The station list could not be loaded. Check the connection and reload the page.'); });
})();''',
    how=(
        '<h2>How it works</h2>'
        '<p><strong>Which stations.</strong> The list holds every coast station that the ITU\'s coast-station database (MARS, the online form of ITU List IV) shows keeping DSC watch on an international MF/HF distress and safety frequency: 2187.5, 4207.5, 6312, 8414.5, 12577 or 16804.5 kHz. Each comes with the MMSI and the position of every site that keeps that watch, as the administration notified it to the ITU, and the station\'s own DSC notes. Distances are worked from the nearest site that keeps each band. The list is refreshed from the ITU every month.</p>'
        '<p><strong>Faded bands.</strong> For each band the tool works out the sky-wave path from your position to the station at the hour you set, with the method of Recommendation ITU-R P.533-14: the maximum usable frequency from the ITU-R P.1239 maps of the ionosphere for the month and the predicted sunspot number, the absorption and losses on each hop, and the radio noise at the station from ITU-R P.372. A band is faded when the ship\'s signal would reach the station on fewer than half the days of the month at that hour. That catches both ways a test fails: a band too high for the path, which skips over the station, and a band too low by day, which the lower ionosphere absorbs.</p>'
        '<div class="formula">Assumed link: ship MF/HF set of 150 W, antenna efficiency 25 %, rural coast receiving site, 8 dB signal-to-noise in 500 Hz</div>'
        '<p>The 25 % antenna efficiency is the figure IMO uses for a ship station (resolution MSC.509(105)). The 8 dB in 500 Hz is the IMO figure for the same 100-baud F1B signal on NAVTEX. On MF, a station is in reach day and night within the ground-wave range its administration declared in the IMO GMDSS Master Plan, or 150 nautical miles where none is declared; beyond that, MF is worked as sky wave like the HF bands.</p>'
        '<p><strong>Colours.</strong> A band is cyan when the latest ship report from the last 30 days says the station answered on it, and amber when the latest report says it did not. Reports come from this page: no sign-in, and only the station, band, time, result and a position rounded to 0.1° are kept.</p>'
        '<h3>The weekly test</h3>'
        '<p>IMO asks that live test calls to coast stations on the MF/HF DSC distress and safety frequencies be limited to once a week (COMSAR/Circ.35). Select Test call in the DSC menu, enter the station\'s MMSI, pick the band and send. Wait for the acknowledgement before trying another band. Australia\'s AMSA, for example, advises waiting 5 minutes before you try another band or station.</p>'
        '<div class="card checked"><div class="label">How this tool was checked</div><p>The reach model is a port of the parts of the ITU-R Study Group 3 reference program for P.533 and P.372 (ITURHFProp 14.2) that this tool needs. It was run on that program\'s own test cases and agreed with every printed value it was compared on, to the last printed figure: the basic MUF and loss of every propagation mode, field strength, received power, the three kinds of radio noise, signal-to-noise ratio and circuit reliability. The cases cover a 4,477 km path, all 24 hours of a 175 km path, 12 hours each of a 2,560 km and a 7,405 km path, and two noise-only cases. The two longer cases use antenna files this tool does not need, so there the MUFs, losses and elevation angles are compared. On the page the ionosphere maps are stored on a 3° grid instead of 1.5°. Across 2,000 random ship-to-station paths this changed the faded or not answer on 2 bands, both within 5 points of the 50 % line, and moved the reliability by 0.21 points or less on 95 % of them. One deliberate difference: the reference program reverses the interpolation weights of the maps south of the equator and west of Greenwich, which makes a small jump at both lines; the page interpolates the ordinary way.</p></div>'
        '<h3>Limits</h3><ul>'
        '<li>The prediction is a monthly median. A quiet or disturbed day, your own installation and the station\'s receiver all make a difference. A faded band can still work, and a clear one can fail.</li>'
        '<li>Paths longer than 7,000 km are not predicted, because P.533 uses a separate long-path method there. Those bands are shown without fading.</li>'
        '<li>A station that keeps watch is not obliged to acknowledge a test call. Where the station\'s ITU notes say it will not, the tool says so.</li>'
        '<li>VHF DSC (channel 70) is not included: for VHF, call a station within line of sight.</li>'
        '<li>Check the MMSI against the List of Coast Stations (ITU List IV) or the Admiralty List of Radio Signals carried on board.</li></ul>'),
    faq=[
        ('How often should a ship make a DSC test call to a coast station?',
         'Once a week. IMO asks administrations to limit live test calls on the MF/HF DSC distress and safety frequencies to one a week (COMSAR/Circ.35), because too many test calls interfere with real distress traffic. The daily test of the DSC equipment is done without transmitting.'),
        ('Which band should I use for the DSC test call?',
         'The one that reaches the station at that hour: higher bands by day and over long distances, lower bands at night and closer in. The tool fades the bands that are usually out of reach at the hour you set, from the ITU-R P.533 prediction.'),
        ('What do I do if the coast station does not acknowledge?',
         'Wait a few minutes, then try another band or another station. Do not repeat the call again and again on the same frequency. If none answer, check the antenna, the transmitter output and the MMSI you entered, and log it.'),
    ],
    guides=[(G + 'systems/gmdss-equipment/', 'GMDSS equipment on ships'),
            (G + 'certificates/gmdss-general-operators-certificate-goc/', 'GMDSS General Operator\'s Certificate (GOC)')],
))
