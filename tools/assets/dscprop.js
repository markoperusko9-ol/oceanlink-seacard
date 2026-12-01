/* Ocean Link seafarer tools: HF sky-wave reach for DSC test calls.
   A port of the parts of Recommendation ITU-R P.533-14 needed to say whether a ship-to-coast DSC call on a
   given band is likely to get through at a given hour: path geometry, control points, foF2 and M(3000)F2 from
   the ITU-R P.1239 monthly maps, foE, gyrofrequency, basic MUF (E and F2), E-layer screening, the short-path
   (up to 7000 km) median sky-wave field strength with absorption, P.372 radio noise, the median S/N and the
   basic circuit reliability for an analogue-type requirement.
   It follows the ITU-R Study Group 3 reference implementation (ITURHFProp / P533 / P372, version 14.2),
   which was published "free from any copyright assertions" for implementers, and is tested against that
   program's own output files in scripts/tools/tests/dsc.test.js.
   Pure functions, no DOM. Latitude and longitude in radians inside the model (+N, +E). */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.OLProp = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var PI = Math.PI, R0 = 6371.009, D2R = 0.0174532925, R2D = 57.2957795;
  var MAXF2 = 6, MAXE = 3, MINELE = 3.0, MAXSSN = 160, NOIL = 9.14, NONE = 99;
  var HR100 = 0, HR300 = 1;
  var WINTER = 0, EQUINOX = 1, SUMMER = 2;
  var TINY = -307;

  function pow(a, b) { return Math.pow(a, b); }
  // The reference implementation's max() and min() macros: (x > y ? x : y). Unlike Math.max they return the second
  // value when the first is not a number, which the polar-night cases rely on.
  function MAX(x, y) { return x > y ? x : y; }
  function MIN(x, y) { return x < y ? x : y; }
  function log10(x) { return Math.log(x) / Math.LN10; }
  function trunc(x) { return x < 0 ? Math.ceil(x) : Math.floor(x); }
  function fmod(a, b) { return a - b * trunc(a / b); }

  /* ---------------- geometry ---------------- */
  function gcDistance(a, b) {
    return 2.0 * R0 * Math.asin(Math.sqrt(pow(Math.sin((a.lat - b.lat) / 2.0), 2) +
      Math.cos(a.lat) * Math.cos(b.lat) * pow(Math.sin((a.lng - b.lng) / 2.0), 2)));
  }
  function gcPoint(a, b, distance, fraction) {
    var cp = newCP();
    if (distance !== 0) {
      cp.distance = distance * fraction;
      var d = distance / R0, A = Math.sin((1 - fraction) * d) / Math.sin(d), B = Math.sin(fraction * d) / Math.sin(d);
      var x = A * Math.cos(a.lat) * Math.cos(a.lng) + B * Math.cos(b.lat) * Math.cos(b.lng);
      var y = A * Math.cos(a.lat) * Math.sin(a.lng) + B * Math.cos(b.lat) * Math.sin(b.lng);
      var z = A * Math.sin(a.lat) + B * Math.sin(b.lat);
      cp.L.lat = Math.atan2(z, Math.sqrt(x * x + y * y));
      cp.L.lng = Math.atan2(y, x);
    } else { cp.L.lat = a.lat; cp.L.lng = a.lng; }
    return cp;
  }
  function geomagLat(L) {
    var pl = 78.5 * D2R, pg = -68.2 * D2R;
    return Math.asin(Math.sin(L.lat) * Math.sin(pl) + Math.cos(L.lat) * Math.cos(pl) * Math.cos(L.lng - pg));
  }
  function elevationAngle(dh, hr) {
    return Math.atan((1.0 / Math.tan(dh / (2.0 * R0))) - ((R0 / (R0 + hr)) / Math.sin(dh / (2.0 * R0))));
  }
  function incidenceAngle(delta, hr) { return Math.asin(R0 * Math.cos(delta) / (R0 + hr)); }

  function newCP() {
    return { L: { lat: 0, lng: 0 }, distance: 0, foE: 0, foF2: 0, M3kF2: 0, dip: [0, 0], fH: [0, 0], ltime: 0, hr: 0, x: 0,
      Sun: { ha: 0, sha: 0, sza: 0, decl: 0, eot: 0, lsr: 0, lsn: 0, lss: 0 } };
  }
  function copyCP(c) { return JSON.parse(JSON.stringify(c)); }

  /* ---------------- Sun (P.533 reference implementation, mid-month) ---------------- */
  var DOTY = [0, 31, 59, 90, 120, 152, 181, 212, 243, 273, 304, 334];
  function solar(cp, month, hour) {
    var A = 0.98565327, B = 3.98891967, S = Math.sin(23.45 * D2R), C = Math.cos(23.45 * D2R), V = 78.746118 * D2R;
    var ltime = hour + trunc(cp.L.lng / (15.0 * D2R)), tzone = trunc(cp.L.lng / (15.0 * D2R));
    var D = DOTY[month] + 15 + hour / 24.0;
    var lambda = A * D2R * (D - 2), nu = lambda + 1.915169 * D2R * Math.sin(lambda), eps = A * D2R * (D - 80);
    if (eps >= 270 * D2R) eps -= 2.0 * PI; else if (eps >= 90 * D2R) eps -= PI;
    var beta = Math.atan(C * Math.tan(eps));
    cp.Sun.eot = B * ((eps - beta) + (lambda - nu)) * R2D;
    cp.Sun.decl = Math.asin(S * Math.sin((Math.sin(A * (D - 2) * D2R) * 0.016713 + A * (D - 2) * D2R) - V));
    var toffset = ((cp.L.lng / (15.0 * D2R)) - tzone) * 60.0 + cp.Sun.eot;
    var tst = ltime * 60 + toffset;
    cp.Sun.ha = ((tst / 4.0) - 180) * D2R;
    cp.Sun.sha = Math.acos((Math.cos(90.833 * D2R) / (Math.cos(cp.L.lat) * Math.cos(cp.Sun.decl))) - (Math.tan(cp.L.lat) * Math.tan(cp.Sun.decl)));
    var cosphi = Math.sin(cp.L.lat) * Math.sin(cp.Sun.decl) + Math.cos(cp.L.lat) * Math.cos(cp.Sun.decl) * Math.cos(cp.Sun.ha);
    if (Math.abs(cosphi) > 1.0) cosphi = cosphi >= 0 ? 1.0 : -1.0;
    cp.Sun.sza = Math.acos(cosphi);
    cp.Sun.lsr = fmod((720.0 + (-cp.L.lng - cp.Sun.sha) * R2D * 4.0 - cp.Sun.eot) / 60.0 + 24.0, 24.0);
    cp.Sun.lss = fmod((720.0 + (-cp.L.lng + cp.Sun.sha) * R2D * 4.0 - cp.Sun.eot) / 60.0 + 24.0, 24.0);
    cp.Sun.lsn = fmod((720.0 + (-cp.L.lng) * R2D * 4.0 - cp.Sun.eot) / 60.0 + 24.0, 24.0);
    cp.ltime = hour;
  }

  /* ---------------- E-layer critical frequency ---------------- */
  function findfoE(cp, month, hour, SSN) {
    SSN = MIN(SSN, MAXSSN);
    var phi = 63.7 + 0.728 * SSN + 0.00089 * SSN * SSN, A = 1.0 + 0.0094 * (phi - 66.0), M, N, X, Y, p, D;
    M = Math.abs(cp.L.lat) < 32.0 * D2R ? -1.93 + 1.92 * Math.cos(cp.L.lat) : 0.11 - 0.49 * Math.cos(cp.L.lat);
    N = Math.abs(cp.L.lat - cp.Sun.decl) < 80.0 * D2R ? cp.L.lat - cp.Sun.decl : 80.0 * D2R;
    var B = pow(Math.cos(N), M);
    if (Math.abs(cp.L.lat) < 32.0 * D2R) { X = 23.0; Y = 116.0; } else { X = 92.0; Y = 35.0; }
    var C = X + Y * Math.cos(cp.L.lat);
    p = Math.abs(cp.L.lat) <= 12.0 * D2R ? 1.31 : 1.2;
    var sza = cp.Sun.sza;
    if (sza <= 73.0 * D2R) D = pow(Math.cos(sza), p);
    else if (sza > 73.0 * D2R && sza < PI / 2.0) {
      var dsza = 6.27e-13 * pow((sza * R2D - 50.0), 8.0) * D2R;
      D = pow(Math.cos(sza - dsza), p);
    } else {
      var h, hr = (hour + 1) % 24, lss = cp.Sun.lss, lsr = cp.Sun.lsr;
      if (lss >= lsr && hr >= lss && hr >= lsr) h = hr - lss;
      else if (lss < lsr && hr >= lss && hr < lsr) h = hr - lss;
      else if (lss >= lsr && hr < lss && hr < lsr) h = 24.0 - lss + hr;
      else h = 0.0;
      // Polar summer/winter test kept exactly as in the reference implementation.
      if ((cp.L.lat > 72.5622 * D2R && (month === 10 || month === 11 || month === 0)) ||
          (cp.L.lat < 72.5622 * D2R && (month === 4 || month === 5 || month === 6))) {
        D = pow(0.072, p) * Math.exp(25.2 - 0.28 * sza * R2D);
      } else {
        D = MAX(pow(0.072, p) * Math.exp(-1.4 * h), pow(0.072, p) * Math.exp(25.2 - 0.28 * sza * R2D));
      }
    }
    cp.foE = MAX(pow(A * B * C * D, 0.25), pow(0.004 * pow(1.0 + 0.021 * phi, 2), 0.25));
  }

  /* ---------------- gyrofrequency and dip (P.533 magfit) ---------------- */
  var MG = [[0.000000, 0.304112, 0.024035, -0.031518, -0.041794, 0.016256, -0.019523],
    [0.000000, 0.021474, -0.051253, 0.062130, -0.045298, -0.034407, -0.004853],
    [0.000000, 0.000000, -0.013381, -0.024898, -0.021795, -0.019447, 0.003212],
    [0.000000, 0.000000, 0.000000, -0.0064960, 0.007008, -0.000608, 0.021413],
    [0.000000, 0.000000, 0.000000, 0.000000, -0.002044, 0.002775, 0.001051],
    [0.000000, 0.000000, 0.000000, 0.000000, 0.000000, 0.000697, 0.000227],
    [0.000000, 0.000000, 0.000000, 0.000000, 0.000000, 0.000000, 0.001115]];
  var MH = [[0, 0, 0, 0, 0, 0, 0],
    [0.000000, -0.057989, 0.033124, 0.014870, -0.011825, -0.000796, -0.005758],
    [0.000000, 0.000000, -0.001579, -0.004075, 0.010006, -0.002000, -0.008735],
    [0.000000, 0.000000, 0.000000, 0.000210, 0.000430, 0.004597, -0.003406],
    [0.000000, 0.000000, 0.000000, 0.000000, 0.001385, 0.002421, -0.000118],
    [0.000000, 0.000000, 0.000000, 0.000000, 0.000000, -0.001218, -0.001116],
    [0.000000, 0.000000, 0.000000, 0.000000, 0.000000, 0.000000, -0.000325]];
  var MCT = [[0, 0, 0.33333333, 0.266666666, 0.25714286, 0.25396825, 0.25252525],
    [0, 0, 0, 0.200000000, 0.22857142, 0.23809523, 0.24242424],
    [0, 0, 0, 0, 0.14285714, 0.19047619, 0.21212121],
    [0, 0, 0, 0, 0, 0.11111111, 0.16161616],
    [0, 0, 0, 0, 0, 0, 0.09090909],
    [0, 0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0, 0]];
  function magfit(cp, height) {
    var P = [], DP = [], i, j;
    for (i = 0; i < 7; i++) { P.push([0, 0, 0, 0, 0, 0, 0]); DP.push([0, 0, 0, 0, 0, 0, 0]); }
    P[0][0] = 1.0;
    var lat = cp.L.lat, lng = cp.L.lng, AR = R0 / (R0 + height), Fx = 0, Fy = 0, Fz = 0;
    for (var N = 1; N <= 6; N++) {
      var SZ = 0, SX = 0, SY = 0;
      for (var M = 0; M <= N; M++) {
        if (N === M) {
          P[M][N] = Math.cos(lat) * P[M - 1][N - 1];
          DP[M][N] = Math.cos(lat) * DP[M - 1][N - 1] + Math.sin(lat) * P[M - 1][N - 1];
        } else if (N !== 1) {
          P[M][N] = Math.sin(lat) * P[M][N - 1] - MCT[M][N] * P[M][N - 2];
          DP[M][N] = Math.sin(lat) * DP[M][N - 1] - Math.cos(lat) * P[M][N - 1] - MCT[M][N] * DP[M][N - 2];
        } else {
          P[M][N] = Math.sin(lat) * P[M][N - 1];
          DP[M][N] = Math.sin(lat) * DP[M][N - 1] - Math.cos(lat) * P[M][N - 1];
        }
        SZ += P[M][N] * (MG[M][N] * Math.cos(M * lng) + MH[M][N] * Math.sin(M * lng));
        SX += DP[M][N] * (MG[M][N] * Math.cos(M * lng) + MH[M][N] * Math.sin(M * lng));
        SY += M * P[M][N] * (MG[M][N] * Math.sin(M * lng) - MH[M][N] * Math.cos(M * lng));
      }
      Fz += pow(AR, N + 2) * (N + 1) * SZ;
      Fx -= pow(AR, N + 2) * SX;
      Fy += pow(AR, N + 2) * SY;
    }
    var k = height === 100 ? HR100 : HR300;
    cp.dip[k] = Math.atan(Fz / Math.sqrt(Fx * Fx + pow(Fy / Math.cos(lat), 2)));
    cp.fH[k] = 2.8 * Math.sqrt(Fx * Fx + pow(Fy / Math.cos(lat), 2) + Fz * Fz);
  }

  /* ---------------- control points ---------------- */
  function cpParams(path, cp) {
    var v = path.ion(cp.L.lat, cp.L.lng, path.hour); // { f: [foF2 @ SSN 0, @ SSN 100], m: [M3kF2 @ 0, @ 100] }
    var S = MIN(path.SSN, MAXSSN);
    cp.foF2 = (v.f[1] * S + v.f[0] * (100.0 - S)) / 100.0;
    cp.M3kF2 = (v.m[1] * S + v.m[0] * (100.0 - S)) / 100.0;
    solar(cp, path.month, path.hour);
    findfoE(cp, path.month, path.hour, path.SSN);
    magfit(cp, 100.0);
    magfit(cp, 300.0);
  }

  /* ---------------- basic MUF ---------------- */
  function calcB(cp) {
    cp.x = cp.foE !== 0 ? MAX(cp.foF2 / cp.foE, 2.0) : 2.0;
    return cp.M3kF2 - 0.124 + (cp.M3kF2 * cp.M3kF2 - 4) * (0.0215 + 0.005 * Math.sin((7.854 / cp.x) - 1.9635));
  }
  function calcDmax(cp) {
    var B = calcB(cp), x = cp.x;
    return 4780.0 + (12610.0 + 2140.0 / pow(x, 2) - 49720.0 / pow(x, 4) + 688900.0 / pow(x, 6)) * ((1.0 / B) - 0.303);
  }
  function calcCd(d, dmax) {
    var Z = 1.0 - 2.0 * d / dmax;
    return 0.74 - 0.591 * Z - 0.424 * pow(Z, 2) - 0.090 * pow(Z, 3) + 0.088 * pow(Z, 4) + 0.181 * pow(Z, 5) + 0.096 * pow(Z, 6);
  }
  function calcF2DMUF(cp, distance, dmax, B) {
    var Cd = calcCd(distance <= dmax ? distance : dmax, dmax), C3k = calcCd(3000.0, dmax);
    return (1.0 + (Cd / C3k) * (B - 1.0)) * cp.foF2 + (cp.fH[HR300] / 2.0) * (1.0 - (distance / dmax));
  }
  function newMode() { return { BMUF: 0, fs: 0, hr: 0, Lb: 0, Ew: TINY, ele: 0, Prw: TINY, Li: 0, MC: false }; }

  function mufBasic(path) {
    var CP = path.CP, n0, n, hr, aoi, dh, minele = MINELE * D2R;
    hr = MIN(1490.0 / CP[2].M3kF2 - 176.0, 500.0);
    CP[2].hr = hr;
    aoi = incidenceAngle(minele, hr);
    dh = MIN((PI - aoi - (PI / 2.0 + minele)) * R0 * 2.0, 4000.0);
    for (n0 = 0; n0 < MAXF2; n0++) if (dh > path.distance / (n0 + 1)) { path.n0F2 = n0; break; }
    if (path.n0F2 !== NONE) {
      path.dmax = MIN(calcDmax(CP[2]), 4000.0);
      var dmax = path.dmax;
      if (path.distance <= path.dmax) {
        path.F2[n0].BMUF = path.BMUF = calcF2DMUF(CP[2], path.distance / (n0 + 1.0), path.dmax, calcB(CP[2]));
      } else {
        CP[1] = gcPoint(path.tx, path.rx, path.distance, 1.0 / (2.0 * (n0 + 1)));
        CP[3] = gcPoint(path.tx, path.rx, path.distance, 1.0 - 1.0 / (2.0 * (n0 + 1)));
        cpParams(path, CP[1]); cpParams(path, CP[3]);
        var a = calcF2DMUF(CP[1], path.distance / (n0 + 1.0), dmax, calcB(CP[1]));
        var b = calcF2DMUF(CP[3], path.distance / (n0 + 1.0), dmax, calcB(CP[3]));
        path.F2[n0].BMUF = path.BMUF = MIN(a, b);
      }
      for (n = n0 + 1; n < MAXF2; n++) {
        if (path.distance <= path.dmax) {
          path.F2[n].BMUF = calcF2DMUF(CP[2], path.distance / (n + 1.0), dmax, calcB(CP[2]));
        } else {
          var m00 = calcF2DMUF(CP[1], path.distance / (n0 + 1.0), calcDmax(CP[1]), calcB(CP[1]));
          var m01 = calcF2DMUF(CP[3], path.distance / (n0 + 1.0), calcDmax(CP[3]), calcB(CP[3]));
          var mn0 = calcF2DMUF(CP[1], path.distance / (n + 1.0), calcDmax(CP[1]), calcB(CP[1]));
          var mn1 = calcF2DMUF(CP[3], path.distance / (n + 1.0), calcDmax(CP[3]), calcB(CP[3]));
          path.F2[n].BMUF = path.BMUF * MIN(mn0 / m00, mn1 / m01);
        }
      }
    }
    if (path.distance < 4000.0) {
      hr = 110.0;
      aoi = incidenceAngle(minele, hr);
      dh = MIN((PI - aoi - (PI / 2.0 + minele)) * R0 * 2.0, 4000.0);
      for (n0 = 0; n0 < 3; n0++) if (dh > path.distance / (n0 + 1)) { path.n0E = n0; break; }
      if (path.n0E !== NONE) {
        for (n = n0; n < MAXE; n++) {
          path.E[n].hr = hr;
          var dd = MIN(path.distance / (n + 1), 4000.0);
          var i110 = incidenceAngle(elevationAngle(dd, hr), hr);
          if (path.distance < 2000.0) path.E[n].BMUF = CP[2].foE / Math.cos(i110);
          else path.E[n].BMUF = MIN(CP[4].foE, CP[0].foE) / Math.cos(i110);
        }
      }
    }
    if (path.n0E !== NONE) {
      path.BMUF = path.n0F2 !== NONE ? MAX(path.E[path.n0E].BMUF, path.F2[path.n0F2].BMUF) : path.E[path.n0E].BMUF;
    } else if (path.n0F2 !== NONE) path.BMUF = path.F2[path.n0F2].BMUF;
    else path.BMUF = Infinity;
  }

  /* ---------------- E-layer screening ---------------- */
  function mirrorHeight(path, cp, d) {
    var x = cp.foF2 / cp.foE, y = MAX(x, 1.8), h, hr = 0;
    var deltaM = (0.18 / (y - 1.4)) + (0.096 * (MIN(path.SSN, 160) - 25.0) / 150.0);
    var xr = path.f / cp.foF2, H = (1490.0 / (cp.M3kF2 + deltaM)) - 316.0;
    if (x > 3.33 && xr >= 1.0) {
      var E1 = -0.09707 * pow(xr, 3) + 0.6870 * xr * xr - 0.7506 * xr + 0.6, F1, G;
      F1 = xr <= 1.71 ? -1.862 * pow(xr, 4) + 12.95 * pow(xr, 3) - 32.03 * xr * xr + 33.50 * xr - 10.91 : 1.21 + 0.2 * xr;
      G = xr <= 3.7 ? -2.102 * pow(xr, 4) + 19.50 * pow(xr, 3) - 63.15 * xr * xr - 44.73 : 19.25; // as in the reference code
      var ds = 160.0 + (H + 43.0) * G, a = (d - ds) / (H + 140.0), A1 = 140.0 + (H - 47.0) * E1, B1 = 150.0 + (H - 17.0) * F1 - A1;
      h = (B1 >= 0 && a >= 0) ? A1 + B1 * pow(2.4, -a) : A1 + B1;
      hr = MIN(h, 800.0);
    } else if (x > 3.33 && xr < 1.0) {
      var Z = MAX(xr, 0.1), E2 = 0.1906 * Z * Z + 0.00583 * Z + 0.1936, A2 = 151.0 + (H - 47.0) * E2;
      var F2 = 0.645 * Z * Z + 0.883 * Z + 0.162, B2 = 141.0 + (H - 24.0) * F2 - A2;
      var df = MIN(0.115 * d / (Z * (H + 140.0)), 0.65);
      var b = -7.535 * pow(df, 4) + 15.75 * pow(df, 3) - 8.834 * df * df - 0.378 * df + 1.0;
      h = B2 >= 0 ? A2 + B2 * b : A2 + B2;
      hr = MIN(h, 800.0);
    } else {
      var J = -0.7126 * pow(y, 3) + 5.863 * y * y - 16.13 * y + 16.07;
      var U = 8.0E-5 * (H - 80.0) * (1.0 + 11.0 * pow(y, -2.2)) + 1.2E-3 * H * pow(y, -3.6);
      hr = MIN(115.0 + H * J + U * d, 800.0);
    }
    return hr;
  }
  function eLayerScreening(path) {
    if (path.distance > 4000) return;
    var CP = path.CP, foE = path.distance <= 2000.0 ? CP[2].foE : MAX(CP[0].foE, CP[4].foE);
    for (var k = path.n0F2; k < MAXF2; k++) {
      var dh = path.distance / (k + 1);
      if (path.distance <= path.dmax) path.F2[k].hr = mirrorHeight(path, CP[2], dh);
      else path.F2[k].hr = (mirrorHeight(path, CP[1], dh) + mirrorHeight(path, CP[2], dh) + mirrorHeight(path, CP[3], dh)) / 3.0;
      var i = incidenceAngle(elevationAngle(dh, path.F2[k].hr), 110.0);
      path.F2[k].fs = (1.05 * foE) / Math.cos(i);
    }
  }

  /* ---------------- absorption ---------------- */
  var PPT = [30.0, 30.0, 30.0, 27.5, 32.5, 35.0, 37.5, 35.0, 32.5, 30.0, 30.0, 30.0];
  var PVAL1 = [[[1.510, -0.353, -0.090, 0.191, 0.133, -0.067, -0.053], [1.400, -0.365, -1.212, -0.049, 1.187, 0.119, -0.400]],
    [[1.490, -0.348, -0.055, 0.164, 0.160, -0.041, -0.080], [1.450, -0.119, -0.913, -0.640, 0.347, 0.458, 0.107]],
    [[1.520, -0.410, -0.138, 0.308, 0.267, -0.113, -0.133], [1.500, -0.492, -0.958, 0.216, 0.267, -0.029, 0.187]],
    [[1.580, -0.129, -0.228, -0.192, 0.200, 0.116, -0.027], [1.530, -0.468, -1.312, 0.096, 0.973, 0.057, -0.187]],
    [[1.590, 0.002, -0.102, -0.579, -0.467, 0.522, 0.613], [1.490, -0.937, -1.622, 1.365, 1.720, -0.873, -0.453]],
    [[1.600, -0.060, -0.175, -0.037, 0.147, -0.008, -0.027], [1.460, -0.881, -1.595, 0.901, 2.133, -0.395, -0.933]]];
  var PVAL2 = [[[1.60, -0.030, -0.135, -0.137, 0.053, 0.072, 0.027], [1.43, -0.902, -1.667, 0.905, 2.480, -0.383, -1.173]],
    [[1.59, -0.032, -0.083, -0.119, 0.000, 0.031, 0.053], [1.46, -0.831, -1.653, 0.708, 2.320, -0.257, -1.067]],
    [[1.59, -0.060, -0.180, -0.181, 0.267, 0.081, -0.107], [1.51, -0.809, -1.740, 0.750, 2.240, -0.301, -0.960]],
    [[1.57, -0.189, -0.207, -0.005, 0.293, 0.004, -0.107], [1.52, -0.433, -1.015, -0.017, 0.440, 0.115, 0.080]],
    [[1.55, -0.292, -0.275, 0.093, 0.427, -0.026, -0.187], [1.44, -0.279, -0.770, -0.266, 0.053, 0.245, 0.267]],
    [[1.51, -0.347, -0.082, 0.160, 0.093, -0.048, -0.027], [1.40, -0.355, -1.212, -0.102, 1.187, 0.172, -0.400]]];
  function diurnalExponent(cp, month) {
    var p = 0, moddip = Math.abs(Math.atan2(cp.dip[HR100], Math.sqrt(Math.cos(cp.L.lat)))), i;
    if (moddip > 70.0 * D2R) moddip = 70.0 * D2R;
    if (cp.L.lat < 0.0) { month = month + 6; if (month > 11) month -= 12; }
    var PP = PPT[month] * D2R;
    if (moddip > PP) { i = 1; moddip = -1.0 + 2.0 * (moddip - PP) / (70.0 * D2R - PP); } else { i = 0; moddip = -1.0 + 2.0 * moddip / PP; }
    var SX = 1.0;
    for (var j = 0; j < 7; j++) { p += (month <= 5 ? PVAL1[month][i][j] : PVAL2[month - 6][i][j]) * SX; SX *= moddip; }
    return p;
  }
  var ATNO = [
    [323.9, 297.5, 274.5, 256.4, 244.2, 235.0, 229.5, 226.1, 226.8, 229.0, 232.5, 237.0, 243.4, 249.9, 258.1, 267.5, 277.5, 283.3, 283.2, 273.1, 257.0, 232.1, 201.4, 171.5, 146.0, 123.0, 103.1, 83.0, 66.6],
    [312.1, 285.1, 263.1, 251.8, 249.5, 250.9, 254.5, 260.3, 266.7, 272.3, 277.8, 280.3, 283.9, 284.5, 284.4, 283.0, 278.6, 273.0, 265.7, 256.3, 244.8, 232.0, 218.1, 204.5, 189.9, 172.3, 155.3, 135.5, 116.2],
    [347.7, 321.9, 302.5, 293.8, 291.4, 289.3, 292.1, 296.6, 304.3, 313.0, 321.7, 333.8, 342.6, 349.6, 355.2, 355.6, 352.2, 341.7, 327.3, 308.4, 286.0, 265.0, 244.1, 223.8, 202.8, 181.8, 160.8, 141.6, 123.4],
    [338.0, 313.2, 297.0, 290.2, 292.1, 299.4, 308.0, 320.4, 331.6, 340.7, 347.8, 353.8, 357.0, 360.0, 359.8, 358.3, 355.8, 350.8, 344.5, 332.7, 316.4, 292.5, 266.1, 236.4, 214.0, 193.8, 177.5, 165.0, 155.9],
    [328.1, 303.8, 287.7, 282.5, 284.4, 289.4, 294.8, 303.6, 312.9, 322.7, 332.3, 343.8, 350.6, 358.7, 364.3, 365.8, 362.4, 356.0, 346.7, 333.0, 318.8, 299.7, 282.1, 260.5, 240.5, 220.6, 203.9, 186.3, 173.0],
    [305.1, 288.5, 275.2, 273.7, 278.6, 288.9, 302.5, 319.3, 333.6, 346.3, 356.3, 364.7, 371.7, 373.6, 374.2, 373.1, 370.5, 365.1, 358.5, 347.7, 335.0, 320.3, 299.1, 276.6, 253.2, 230.7, 214.0, 196.6, 185.3],
    [345.4, 319.4, 298.7, 290.1, 290.0, 291.8, 296.3, 302.9, 312.1, 320.1, 327.8, 334.1, 340.2, 343.3, 345.7, 346.5, 345.3, 341.1, 334.5, 321.7, 304.2, 286.8, 265.9, 244.8, 224.1, 204.5, 183.6, 164.1, 145.2],
    [341.9, 314.8, 295.3, 277.9, 265.0, 258.2, 254.4, 255.8, 257.3, 262.9, 268.5, 279.0, 287.5, 295.2, 299.6, 300.2, 298.9, 291.5, 279.0, 262.6, 245.7, 227.0, 203.6, 182.3, 163.2, 147.1, 133.9, 119.9, 110.8],
    [318.8, 293.3, 268.3, 251.7, 240.4, 233.1, 229.4, 228.8, 230.5, 235.5, 239.7, 242.6, 245.4, 247.5, 248.9, 249.9, 248.5, 244.4, 237.3, 225.6, 213.5, 195.2, 172.7, 151.3, 131.1, 113.1, 100.1, 89.0, 80.0]];
  function absorptionFactor(cp, month) {
    var i = month;
    if (i === 6) i = 5; else if (i === 7) i = 4; else if (i === 8) i = 6; else if (i === 9) i = 7; else if (i === 10) i = 8; else if (i === 11) i = 0;
    var X = Math.abs(cp.L.lat * R2D);
    if (X >= 70.0) X = 69.99;
    X = X / 2.5;
    var j = trunc(X); X = X - j;
    return ATNO[i][j + 1] * X + ATNO[i][j] * (1.0 - X);
  }
  function penetrationFactor(T) {
    var X, phi;
    if (T <= 1.0) {
      if (T < 0.0) phi = 0.0;
      else { X = (T - 0.475) / 0.475; phi = MIN((((((-0.093 * X + 0.04) * X + 0.127) * X - 0.027) * X + 0.044) * X + 0.159) * X + 0.225, 0.53); }
    } else if (T <= 2.2) {
      X = (T - 1.65) / 0.55; phi = MIN((((((0.043 * X - 0.07) * X - 0.027) * X + 0.034) * X + 0.054) * X - 0.049) * X + 0.375, 0.53);
    } else if (T <= 10.0) phi = 0.34 + ((10.0 - T) * 0.02) / 7.8;
    else phi = 0.34;
    return phi / 0.34;
  }
  function absorptionTerm(cp, month, fv) {
    var p = diurnalExponent(cp, month);
    var chij = MIN(cp.Sun.sza, 102.0 * D2R), Fchij = MAX(pow(Math.cos(0.881 * chij), p), 0.02);
    var c0 = copyCP(cp);
    solar(c0, month, cp.Sun.lsn);
    var Fnoon = MAX(pow(Math.cos(0.881 * c0.Sun.sza), p), 0.02);
    return absorptionFactor(cp, month) * penetrationFactor(fv / cp.foE) * Fchij / Fnoon;
  }
  function penetrationPoints(path, noh, hr, fv) {
    var dh = path.distance / (noh + 1.0), delta = elevationAngle(dh, hr), aoi90 = incidenceAngle(delta, 90.0);
    var dh90 = R0 * (PI / 2.0 - delta - aoi90), sum = 0;
    for (var i = 0; i <= noh; i++) {
      var a = gcPoint(path.tx, path.rx, path.distance, (i * dh + dh90) / path.distance);
      cpParams(path, a); a.hr = 90.0; sum += absorptionTerm(a, path.month, fv);
      var b = gcPoint(path.tx, path.rx, path.distance, ((i + 1) * dh - dh90) / path.distance);
      cpParams(path, b); b.hr = 90.0; sum += absorptionTerm(b, path.month, fv);
    }
    return sum / (2.0 * (noh + 1));
  }

  /* ---------------- auroral and other signal losses (Lh table, P.533 Table 1) ---------------- */
  var LH = [[[[2.0, 6.6, 6.2, 1.5, 0.5, 1.4, 1.5, 1.0], [3.4, 8.3, 8.6, 0.9, 0.5, 2.5, 3.0, 3.0], [6.2, 15.6, 12.8, 2.3, 1.5, 4.6, 7.0, 5.0], [7.0, 16.0, 14.0, 3.6, 2.0, 6.8, 9.8, 6.6], [2.0, 4.5, 6.6, 1.4, 0.8, 2.7, 3.0, 2.0], [1.3, 1.0, 3.2, 0.3, 0.4, 1.8, 2.3, 0.9], [0.9, 0.6, 2.2, 0.2, 0.2, 1.2, 1.5, 0.6], [0.4, 0.3, 1.1, 0.1, 0.1, 0.6, 0.7, 0.3]],
    [[1.4, 2.5, 7.4, 3.8, 1.0, 2.4, 2.4, 3.3], [3.3, 11.0, 11.6, 5.1, 2.6, 4.0, 6.0, 7.0], [6.5, 12.0, 21.4, 8.5, 4.8, 6.0, 10.0, 13.7], [6.7, 11.2, 17.0, 9.0, 7.2, 9.0, 10.9, 15.0], [2.4, 4.4, 7.5, 5.0, 2.6, 4.8, 5.5, 6.1], [1.7, 2.0, 5.0, 3.0, 2.2, 4.0, 3.0, 4.0], [1.1, 1.3, 3.3, 2.0, 1.4, 2.6, 2.0, 2.6], [0.5, 0.6, 1.6, 1.0, 0.7, 1.3, 1.0, 1.3]],
    [[2.2, 2.7, 1.2, 2.3, 2.2, 3.8, 4.2, 3.8], [2.4, 3.0, 2.8, 3.0, 2.7, 4.2, 4.8, 4.5], [4.9, 4.2, 6.2, 4.5, 3.8, 5.4, 7.7, 7.2], [6.5, 4.8, 9.0, 6.0, 4.8, 9.1, 9.5, 8.9], [3.2, 2.7, 4.0, 3.0, 3.0, 6.5, 6.7, 5.0], [2.5, 1.8, 2.4, 2.3, 2.6, 5.0, 4.6, 4.0], [1.6, 1.2, 1.6, 1.5, 1.7, 3.3, 3.1, 2.6], [0.8, 0.6, 0.8, 0.7, 0.8, 1.6, 1.5, 1.3]]],
    [[[1.5, 2.7, 2.5, 0.8, 0.0, 0.9, 0.8, 1.6], [2.5, 4.5, 4.3, 0.8, 0.3, 1.6, 2.0, 4.8], [5.5, 5.0, 7.0, 1.9, 0.5, 3.0, 4.5, 9.6], [5.3, 7.0, 5.9, 2.0, 0.7, 4.0, 4.5, 10.0], [1.6, 2.4, 2.7, 0.6, 0.4, 1.7, 1.8, 3.5], [0.9, 1.0, 1.3, 0.1, 0.1, 1.0, 1.5, 1.4], [0.6, 0.6, 0.8, 0.1, 0.1, 0.6, 1.0, 0.5], [0.3, 0.3, 0.4, 0.0, 0.0, 0.3, 0.5, 0.4]],
    [[1.0, 1.2, 2.7, 3.0, 0.6, 2.0, 2.3, 1.6], [1.8, 2.9, 4.1, 5.7, 1.5, 3.2, 5.6, 3.6], [3.7, 5.6, 7.7, 8.1, 3.5, 5.0, 9.5, 7.3], [3.9, 5.2, 7.6, 9.0, 5.0, 7.5, 10.0, 7.9], [1.4, 2.0, 3.2, 3.8, 1.8, 4.0, 5.4, 3.4], [0.9, 0.9, 1.8, 2.0, 1.3, 3.1, 2.7, 2.0], [0.6, 0.6, 1.2, 1.3, 0.8, 2.0, 1.8, 1.3], [0.3, 0.3, 0.6, 0.6, 0.4, 1.0, 0.9, 0.6]],
    [[1.9, 3.8, 2.2, 1.1, 2.1, 1.2, 2.3, 2.4], [1.9, 4.6, 2.9, 1.3, 2.2, 1.3, 2.8, 2.7], [4.4, 6.3, 5.9, 1.9, 3.3, 1.7, 4.4, 4.5], [5.5, 8.5, 7.6, 2.6, 4.2, 3.2, 5.5, 5.7], [2.8, 3.8, 3.7, 1.4, 2.7, 1.6, 4.5, 3.2], [2.2, 2.4, 2.2, 1.0, 2.2, 1.2, 4.4, 2.5], [1.4, 1.6, 1.4, 0.6, 1.4, 0.8, 2.9, 1.6], [0.7, 0.8, 0.7, 0.3, 0.7, 0.4, 1.4, 0.8]]]];
  function seasonForLh(L, month) {
    var north = L.lat >= 0;
    if (month === 11 || month === 0 || month === 1) return north ? WINTER : SUMMER;
    if (month === 5 || month === 6 || month === 7) return north ? SUMMER : WINTER;
    return EQUINOX;
  }
  function findLh(cp, dh, hour, month) {
    var g = Math.abs(geomagLat(cp.L)), season = seasonForLh(cp.L, month), tx = dh <= 2500.0 ? 0 : 1, mplt = 7, gm;
    if (hour >= 1 && hour < 4) mplt = 0; else if (hour >= 4 && hour < 7) mplt = 1; else if (hour >= 7 && hour < 10) mplt = 2;
    else if (hour >= 10 && hour < 13) mplt = 3; else if (hour >= 13 && hour < 16) mplt = 4; else if (hour >= 16 && hour < 19) mplt = 5;
    else if (hour >= 19 && hour < 22) mplt = 6;
    if (g >= 77.5 * D2R) gm = 0; else if (g >= 72.5 * D2R) gm = 1; else if (g >= 67.5 * D2R) gm = 2; else if (g >= 62.5 * D2R) gm = 3;
    else if (g >= 57.5 * D2R) gm = 4; else if (g >= 52.5 * D2R) gm = 5; else if (g >= 47.5 * D2R) gm = 6; else if (g >= 42.5 * D2R) gm = 7;
    else return 0.0;
    return LH[tx][season][gm][mplt];
  }
  function smallestCPfoF2(path) {
    // Reproduces the reference implementation's selection, including control points it has not filled (foF2 = 0).
    var idx = [0, 1, 2, 3, 4], i, j, t = 0;
    for (i = 0; i < 5; i++) for (j = 0; j < 5; j++) if (path.CP[idx[i]].foF2 > path.CP[idx[j]].foF2) { t = idx[i]; idx[i] = idx[j]; idx[j] = t; }
    for (i = 0; i < 5; i++) if (idx[i] !== 0) t = idx[i];
    return t;
  }

  /* ---------------- median sky-wave field strength, paths up to 7000 km ---------------- */
  function fieldStrengthShort(path) {
    var CP = path.CP, SSN = MIN(path.SSN, MAXSSN), hrE = 110.0, hrF2, n;
    hrF2 = path.distance > path.dmax ? MIN((1490.0 / CP[smallestCPfoF2(path)].M3kF2) - 176.0, 500.0) : CP[2].hr;
    var tz = trunc(CP[2].L.lng / (15.0 * D2R)), mplt = trunc(fmod(CP[2].ltime + tz, 24));
    function lossTerms(nh, hr, fv, isE) {
      var AT = penetrationPoints(path, nh, hr, fv), fL, Lh, dh = path.distance / (nh + 1.0);
      var set = path.distance <= 2000.0 ? [2] : ((isE || path.distance <= path.dmax) ? [2, 0, 4] : [2, 0, 4, 1, 3]);
      fL = 0; Lh = 0;
      set.forEach(function (k) { fL += Math.abs(CP[k].fH[HR100] * Math.sin(CP[k].dip[HR100])); Lh += findLh(CP[k], dh, mplt, path.month); });
      return { AT: AT, fL: fL / set.length, Lh: Lh / set.length };
    }
    function finish(m, nh, delta, aoi110, t, LmFn) {
      var dh = path.distance / (nh + 1.0), psi = dh / (2.0 * R0);
      path.ptick = Math.abs(2.0 * R0 * (Math.sin(psi) / Math.cos(delta + psi))) * (nh + 1.0);
      var Li = ((nh + 1.0) * (1.0 + 0.0067 * SSN) * t.AT) / (pow(path.f + t.fL, 2) * Math.cos(aoi110));
      var Lm = path.f <= m.BMUF ? 0.0 : LmFn(path.f / m.BMUF);
      var Lg = 2.0 * nh;
      m.Li = Li;
      m.Lb = 32.45 + 20.0 * log10(path.f) + 20.0 * log10(path.ptick) + Li + Lm + Lg + t.Lh + NOIL;
      m.Ew = 136.6 + path.txpower + path.Gt + 20.0 * log10(path.f) - m.Lb;
    }
    if (path.n0E !== NONE) {
      for (n = path.n0E; n < MAXE; n++) {
        var m = path.E[n];
        if ((n === path.n0E && path.distance / (path.n0E + 1.0) <= 2000.0) || (n > path.n0E && m.BMUF !== 0)) {
          var delta = elevationAngle(path.distance / (n + 1.0), hrE), aoi110 = incidenceAngle(delta, hrE);
          m.ele = delta;
          finish(m, n, delta, aoi110, lossTerms(n, hrE, path.f * Math.cos(aoi110), true), function (r) { return MIN(46.0 * pow(r - 1.0, 0.5) + 5, 58.0); });
        } else break;
      }
    }
    if (path.n0F2 !== NONE) {
      for (n = path.n0F2; n < MAXF2; n++) {
        var mm = path.F2[n];
        if (((n === path.n0F2 && path.distance / (path.n0F2 + 1.0) <= path.dmax) || (n > path.n0F2 && mm.BMUF !== 0)) && mm.fs < path.f) {
          var dl = elevationAngle(path.distance / (n + 1.0), hrF2), a110 = incidenceAngle(dl, 110.0);
          mm.ele = dl;
          finish(mm, n, dl, a110, lossTerms(n, hrF2, path.f * Math.cos(a110)), function (r) {
            return path.distance <= 3000 ? MIN(36.0 * pow(r - 1.0, 0.5) + 5.0, 60.0) : MIN(70.0 * (r - 1.0) + 8, 80.0);
          });
        }
      }
    }
    var Etw = 0, SumPr = 0, best = TINY;
    path.modes = [];
    function add(m, name) {
      Etw += pow(10.0, m.Ew / 10.0);
      m.Prw = m.Ew + path.Gr - 20.0 * log10(path.f) - 107.2;
      SumPr += pow(10.0, m.Prw / 10.0);
      if (m.Prw > best) { best = m.Prw; path.dominant = name; }
      m.MC = true;
      path.modes.push({ mode: name, BMUF: m.BMUF, Lb: m.Lb, Ew: m.Ew, Li: m.Li, ele: m.ele * R2D });
    }
    if (path.n0E !== NONE) for (n = path.n0E; n < MAXE; n++) {
      if ((n === path.n0E && path.distance / (path.n0E + 1) <= 2000.0) || (n !== path.n0E && path.E[n].BMUF !== 0)) add(path.E[n], (n + 1) + 'E');
    }
    if (path.n0F2 !== NONE) for (n = path.n0F2; n < MAXF2; n++) {
      var q = path.F2[n];
      if (((n === path.n0F2 && path.distance / (path.n0F2 + 1) <= path.dmax) || (n !== path.n0F2 && q.BMUF !== 0)) && q.fs < path.f) add(q, (n + 1) + 'F2');
    }
    path.Es = Etw !== 0 ? 10.0 * log10(Etw) : TINY;
    path.Pr = SumPr !== 0 ? 10.0 * log10(SumPr) : TINY;
  }

  /* ---------------- radio noise, ITU-R P.372 ---------------- */
  // nd: one month of P.372 atmospheric-noise coefficients { fakp[6][16][29], fakabp[6][2], fam[12][14], dud[5][12][5] }
  function famParams(nd, tmblk, lng, lat, f) {
    var q = lng < 0 ? (lng + 2.0 * PI) / 2.0 : lng / 2.0, ZZ = [], j, k, R;
    for (j = 0; j < 29; j++) {
      R = 0;
      for (k = 0; k < 15; k++) R += Math.sin((k + 1.0) * q) * nd.fakp[tmblk][k][j];
      ZZ[j] = R + nd.fakp[tmblk][15][j];
    }
    q = lat + PI / 2.0; R = 0;
    for (j = 0; j < 29; j++) R += Math.sin((j + 1.0) * q) * ZZ[j];
    var Fam1 = R + nd.fakabp[tmblk][0] + nd.fakabp[tmblk][1] * q;
    var i = lat < 0 ? tmblk + 6 : tmblk, u = [-0.75, (8.0 * pow(2.0, log10(f)) - 11.0) / 4.0], cz = 0, pz = 0, px = 0;
    for (k = 0; k < 2; k++) {
      pz = u[k] * nd.fam[i][0] + nd.fam[i][1];
      px = u[k] * nd.fam[i][7] + nd.fam[i][8];
      for (j = 2; j < 7; j++) { pz = u[k] * pz + nd.fam[i][j]; px = u[k] * px + nd.fam[i][j + 7]; }
      if (k === 0) cz = Fam1 * (2.0 - pz) - px;
    }
    var FA = cz * pz + px, x = log10(MIN(f, 20.0)), v = [];
    for (j = 0; j < 5; j++) {
      if (j === 4 && f > 10.0) x = 1.0;
      var y = nd.dud[j][i][0];
      for (k = 1; k < 5; k++) y = y * x + nd.dud[j][i][k];
      v[j] = y;
    }
    return { FA: FA, Du: v[0], Dl: v[1] };
  }
  var MANMADE = { CITY: [76.8, 27.7, 11.0, 6.7], RESIDENTIAL: [72.5, 27.7, 10.6, 5.3], RURAL: [67.2, 27.7, 9.2, 4.6],
    QUIETRURAL: [53.6, 28.6, 9.2, 4.6], QUIET: [65.2, 29.1, 9.2, 4.6], NOISY: [83.2, 37.5, 11.0, 6.7] };
  function noise(nd, hour, lng, lat, f, manmade) {
    var lt = hour + trunc(lng / (15.0 * D2R));
    if (lt < 0) lt += 24; else if (lt > 23) lt -= 24;
    var b0 = trunc(lt / 4) % 6, b1 = (b0 + 1) % 6, s = fmod(lt, 4.0) / 4.0;
    var a = famParams(nd, b0, lng, lat, f), b = famParams(nd, b1, lng, lat, f);
    function mix(x, y) { return 10.0 * log10(pow(10, x / 10) + (pow(10, y / 10) - pow(10, x / 10)) * s); }
    var mm = MANMADE[manmade];
    return { FaA: mix(a.FA, b.FA), DuA: mix(a.Du, b.Du), DlA: mix(a.Dl, b.Dl),
      FaM: mm[0] - mm[1] * log10(f), DuM: mm[2], DlM: mm[3], FaG: 52.0 - 23.0 * log10(f), DuG: 2.0, DlG: 2.0 };
  }

  /* ---------------- S/N and basic circuit reliability (analogue) ---------------- */
  var T2LD = [[8.0, 12.0, 13.0, 10.0, 8.0, 8.0, 8.0, 7.0, 6.0, 5.0], [11.0, 16.0, 17.0, 13.0, 11.0, 11.0, 11.0, 9.0, 8.0, 7.0]];
  var T2UD = [[6.0, 8.0, 12.0, 13.0, 12.0, 9.0, 9.0, 8.0, 7.0, 7.0], [9.0, 11.0, 12.0, 13.0, 12.0, 9.0, 9.0, 8.0, 7.0, 7.0]];
  function reliability(path, nz) {
    var x = pow(10, nz.FaA / 10) + pow(10, nz.FaM / 10) + pow(10, nz.FaG / 10);
    path.SNR = path.Pr - 10.0 * log10(x) - 10.0 * log10(path.BW) + 204;
    var gt60 = 0, CP = path.CP;
    if (path.distance > 2000.0) [2, 0, 4].forEach(function (k) { if (geomagLat(CP[k].L) >= 60.0 * D2R) gt60 = 1; });
    var r = path.f / path.BMUF, b = 9;
    if (r <= 0.8) b = 0; else if (r <= 1.0) b = 1; else if (r <= 1.2) b = 2; else if (r <= 1.4) b = 3; else if (r <= 1.6) b = 4;
    else if (r <= 1.8) b = 5; else if (r <= 2.0) b = 6; else if (r <= 3.0) b = 7; else if (r <= 4.0) b = 8;
    var DlSd = T2LD[gt60][b], DuSd = T2UD[gt60][b], DuSh = 5.0, DlSh = 8.0;
    var y = pow(10, (nz.FaA - nz.DlA) / 10) + pow(10, (nz.FaM - nz.DlM) / 10) + pow(10, (nz.FaG - nz.DlG) / 10);
    path.DuSN = Math.sqrt(pow(10 * log10(x / y), 2) + DuSd * DuSd + DuSh * DuSh);
    y = pow(10, (nz.FaA + nz.DuA) / 10) + pow(10, (nz.FaM + nz.DuM) / 10) + pow(10, (nz.FaG + nz.DuG) / 10);
    path.DlSN = Math.sqrt(pow(10 * log10(y / x), 2) + DlSd * DlSd + DlSh * DlSh);
    path.BCR = path.SNR >= path.SNRr ? MIN(130.0 - 80.0 / (1.0 + (path.SNR - path.SNRr) / path.DlSN), 100.0)
      : MAX(80.0 / (1.0 + (path.SNRr - path.SNR) / path.DuSN) - 30.0, 0.0);
  }

  /* ---------------- one path, one hour, one frequency ----------------
     p = { tx:{lat,lng} rad, rx:{lat,lng} rad, month 0-11, hour 0-23 (the P.533 hour index: UTC hour - 1),
           SSN, f MHz, txpower dB(1 kW), Gt dBi, Gr dBi, BW Hz, SNRr dB, manmade, ion(lat,lng,hour) -> {f:[2],m:[2]}, noise }
     Returns the path object with distance (km), BMUF, modes, Es, Pr, SNR and BCR (%).
     Paths over 7000 km return { distance, beyond: true } (P.533 uses a separate long-path method there). */
  function predict(p) {
    var path = { tx: p.tx, rx: p.rx, month: p.month, hour: p.hour, SSN: p.SSN, f: p.f, txpower: p.txpower, Gt: p.Gt || 0, Gr: p.Gr || 0,
      BW: p.BW, SNRr: p.SNRr, ion: p.ion, n0F2: NONE, n0E: NONE, BMUF: 0, dmax: 4000, ptick: 0, dominant: '' };
    path.distance = gcDistance(p.tx, p.rx) || 1e-9;
    if (path.distance > (p.maxShort || 7000.0)) return { distance: path.distance, beyond: true };
    path.F2 = []; path.E = [];
    for (var i = 0; i < MAXF2; i++) path.F2.push(newMode());
    for (i = 0; i < MAXE; i++) path.E.push(newMode());
    path.CP = [newCP(), newCP(), newCP(), newCP(), newCP()];
    path.CP[2] = gcPoint(p.tx, p.rx, path.distance, 0.5);
    cpParams(path, path.CP[2]);
    if (path.distance >= 2000.0) {
      path.CP[4] = gcPoint(p.tx, p.rx, path.distance, (path.distance - 1000) / path.distance);
      path.CP[0] = gcPoint(p.tx, p.rx, path.distance, 1000.0 / path.distance);
      cpParams(path, path.CP[0]); cpParams(path, path.CP[4]);
    }
    mufBasic(path);
    eLayerScreening(path);
    fieldStrengthShort(path);
    if (p.noise) {
      path.noiseP = noise(p.noise, p.hour, p.rx.lng, p.rx.lat, p.f, p.manmade || 'RURAL');
      reliability(path, path.noiseP);
    }
    return path;
  }

  /* ---------------- data access for the web page ----------------
     The page stores one month of the P.1239 maps on a 3-degree grid (121 longitudes from 180 W, 61 latitudes from 90 S,
     24 hours, SSN 0 and 100), quantised to 0.1 MHz for foF2 and 0.01 for M(3000)F2, read with ordinary bilinear
     interpolation. (The reference program's lookup reverses the weights south of the equator and west of Greenwich,
     which leaves a small step in the maps along both lines; the page does not copy that.) */
  function gridIon(buf) {
    var NL = 121, NT = 61, H = 24, plane = NL * NT * H, step = 3 * Math.PI / 180;
    function at(arr, s, h, j, k) { return arr[s * plane + h * NT * NL + k * NL + j]; }
    return function (lat, lng, hour) {
      var x = (lng + Math.PI) / step, y = (lat + Math.PI / 2) / step;
      if (x >= NL - 1) x = NL - 1 - 1e-9; if (x < 0) x = 0; if (y >= NT - 1) y = NT - 1 - 1e-9; if (y < 0) y = 0;
      var j = Math.floor(x), k = Math.floor(y), fx = x - j, fy = y - k, out = { f: [0, 0], m: [0, 0] };
      for (var s = 0; s < 2; s++) {
        var f = (at(buf.f, s, hour, j, k) * (1 - fx) * (1 - fy) + at(buf.f, s, hour, j + 1, k) * fx * (1 - fy) +
          at(buf.f, s, hour, j, k + 1) * (1 - fx) * fy + at(buf.f, s, hour, j + 1, k + 1) * fx * fy);
        var m = (at(buf.m, s, hour, j, k) * (1 - fx) * (1 - fy) + at(buf.m, s, hour, j + 1, k) * fx * (1 - fy) +
          at(buf.m, s, hour, j, k + 1) * (1 - fx) * fy + at(buf.m, s, hour, j + 1, k + 1) * fx * fy);
        out.f[s] = f / 10; out.m[s] = 1.5 + m / 100;
      }
      return out;
    };
  }
  // Undo the longitude delta coding of the stored map (bytes are differences mod 256 along each row of 121 longitudes).
  function decodeGrid(bytes) {
    var NL = 121, out = new Uint8Array(bytes.length);
    for (var r = 0; r < bytes.length; r += NL) {
      var acc = 0;
      for (var j = 0; j < NL; j++) { acc = (acc + bytes[r + j]) & 255; out[r + j] = acc; }
    }
    var half = out.length / 2;
    return { f: out.subarray(0, half), m: out.subarray(half) };
  }

  /* ---------------- DSC test call from a ship to a coast station ----------------
     The link the page assumes, stated on the page: a ship MF/HF set of 150 W into an antenna of 25 % efficiency
     (the ship-station efficiency in IMO resolution MSC.509(105), annex 3), an isotropic receiving antenna at a
     rural coast receiving site (ITU-R P.372 rural man-made noise), and the S/N that IMO sets for the same
     100-baud F1B modulation on NAVTEX: 8 dB in 500 Hz. */
  var LINK = { watts: 150, efficiency: 0.25, BW: 500, SNRr: 8, manmade: 'RURAL' };
  var BANDS = { MF: 2.1875, '4': 4.2075, '6': 6.312, '8': 8.4145, '12': 12.577, '16': 16.8045 };
  // The P.533 hour for a time: hours are labelled 1-24 UTC and the maps are indexed from 0 for 01 UTC.
  function hourIndex(ms) {
    var d = new Date(ms), t = d.getUTCHours() + d.getUTCMinutes() / 60, label = Math.round(t);
    if (label === 0) label = 24;
    return label - 1;
  }
  /* ship, site: { lat, lon } in degrees. data: { ion (gridIon), noise (month coefficients), r12 }.
     Returns { km, nm, ok, bcr, snr, muf, reason } where reason is 'ground' (MF within the station's ground-wave
     range), 'sky' (P.533 sky wave), or 'far' (path over 7000 km: P.533's long-path method is not included). */
  function reach(ship, site, band, ms, data, mfRangeNm) {
    var tx = { lat: ship.lat * D2R, lng: ship.lon * D2R }, rx = { lat: site.lat * D2R, lng: site.lon * D2R };
    var km = gcDistance(tx, rx), nm = km / 1.852;
    if (band === 'MF' && nm <= (mfRangeNm || 150)) return { km: km, nm: nm, ok: true, reason: 'ground' };
    if (km > 7000) return { km: km, nm: nm, ok: null, reason: 'far' };
    var d = new Date(ms);
    var p = predict({ tx: tx, rx: rx, month: d.getUTCMonth(), hour: hourIndex(ms), SSN: data.r12, f: BANDS[band],
      txpower: 10 * log10(LINK.watts / 1000), Gt: 10 * log10(LINK.efficiency), Gr: 0, BW: LINK.BW, SNRr: LINK.SNRr,
      ion: data.ion, noise: data.noise, manmade: LINK.manmade });
    var ok = p.BCR >= 50;
    return { km: km, nm: nm, ok: ok, bcr: p.BCR, snr: p.SNR, muf: p.BMUF, reason: 'sky' };
  }

  return { predict: predict, gridIon: gridIon, decodeGrid: decodeGrid, noise: noise, gcDistance: gcDistance,
    reach: reach, hourIndex: hourIndex, LINK: LINK, BANDS: BANDS,
    _internal: { solar: solar, findfoE: findfoE, magfit: magfit, newCP: newCP, mirrorHeight: mirrorHeight } };
});
