"""Build the monthly ionosphere and radio-noise files used by the DSC Test Stations reach prediction.
Run once from the repo root with the data folders of the ITU-R Study Group 3 HF software
(github.com/ITU-R-Study-Group-3/ITU-R-HF):
    python3 scripts/tools/dsc/build_ionosphere.py /path/to/ITU-R-HF
These maps do not change from year to year (the sunspot number is applied in the page), so the outputs are
committed and this script only needs re-running if the ITU publishes new maps.

Writes tools/assets/dsc/iono-MM.bin.gz and noise-MM.json for MM = 01..12.
- iono: ITU-R P.1239 monthly median foF2 and M(3000)F2 (the maps P.533 uses, file ionosMM.bin, 1.5-degree
  grid, 24 hours, sunspot number 0 and 100), stored on a 3-degree grid: 121 longitudes from 180 W,
  61 latitudes from 90 S. Layout [parameter][SSN][hour][lat][lng], one byte per value (foF2 x 10 MHz,
  (M(3000)F2 - 1.5) x 100), each row of 121 longitudes stored as differences mod 256, then gzip.
  Hour index h is the P.533 hour h + 1 UTC, as in the reference implementation.
- noise: the ITU-R P.372 atmospheric-noise coefficients of that month (COEFFMMW.txt), in the arrays the
  reference implementation reads: fakp[6][16][29], fakabp[6][2], dud[5][12][5], fam[12][14]."""
import gzip, json, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, '..', '..', '..', 'tools', 'assets', 'dsc'))
NH, NG, NT, NS = 24, 241, 121, 2   # hours, longitudes, latitudes, SSN levels in the ITU file


def read_ionos(path):
    b = open(path, 'rb').read()
    n = NH * NG * NT * NS
    if len(b) != 8 * n + 20:
        raise ValueError('unexpected size for ' + path)
    f = struct.unpack('<%df' % n, b[5:5 + 4 * n])
    m = struct.unpack('<%df' % n, b[15 + 4 * n:15 + 8 * n])
    return f, m   # index ((s * NG + j) * NT + k) * NH + h


def grid(f, m):
    out = bytearray()
    for arr, enc in ((f, lambda v: v * 10.0), (m, lambda v: (v - 1.5) * 100.0)):
        for s in range(NS):
            for h in range(NH):
                for k in range(0, NT, 2):          # every 3 degrees of latitude, 90 S .. 90 N
                    prev = 0
                    for j in range(0, NG, 2):      # every 3 degrees of longitude, 180 W .. 180 E
                        q = int(round(enc(arr[((s * NG + j) * NT + k) * NH + h])))
                        q = 0 if q < 0 else 255 if q > 255 else q
                        out.append((q - prev) & 255)
                        prev = q
    return bytes(out)


def read_noise(path):
    L = open(path, encoding='latin-1').read().split('\n')
    p = 1 + 400 + 181 + 84 + 114 + 175 + 114 + 155 + 202 + 138   # lines the P.372 reader skips

    def nums(count):
        nonlocal p
        out = []
        p += 1                                       # header line of each block
        while len(out) < count:
            out += [float(x) for x in L[p].split()]
            p += 1
        return out
    A, B, C, D = nums(29 * 16 * 6), nums(12), nums(300), nums(168)
    return {'fakp': [[A[16 * 29 * i + 29 * j:16 * 29 * i + 29 * j + 29] for j in range(16)] for i in range(6)],
            'fakabp': [[B[2 * j], B[2 * j + 1]] for j in range(6)],
            'dud': [[C[60 * i + 5 * j:60 * i + 5 * j + 5] for j in range(12)] for i in range(5)],
            'fam': [D[14 * j:14 * j + 14] for j in range(12)]}


def main():
    src = sys.argv[1]
    os.makedirs(OUT, exist_ok=True)
    for mo in range(1, 13):
        f, m = read_ionos(os.path.join(src, 'P533', 'Data', 'ionos%02d.bin' % mo))
        data = grid(f, m)
        with gzip.GzipFile(os.path.join(OUT, 'iono-%02d.bin.gz' % mo), 'wb', compresslevel=9, mtime=0) as g:
            g.write(data)
        nz = read_noise(os.path.join(src, 'P372', 'Data', 'COEFF%02dW.txt' % mo))
        json.dump(nz, open(os.path.join(OUT, 'noise-%02d.json' % mo), 'w'), separators=(',', ':'))
        print('month', mo, 'iono', len(data), 'bytes', 'gz', os.path.getsize(os.path.join(OUT, 'iono-%02d.bin.gz' % mo)))


if __name__ == '__main__':
    main()
