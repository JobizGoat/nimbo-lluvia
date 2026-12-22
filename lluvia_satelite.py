"""Lluvia estimada por satélite (NOAA Enterprise Rain Rate, cada 10 min, 2 km) → imagen para el mapa.

  python lluvia_satelite.py CARPETA_DE_SALIDA     (necesita: requirements.txt)

Escribe ahora.png (con los colores de la app) y ahora.json (hora, límites, picos y
lluvia media en celdas de 0.1°, para saber si llueve en un punto).
Datos públicos de NOAA, sin clave: s3://noaa-enterprise-rainrate-pds
"""
import base64, datetime as dt, json, math, os, re, sys, tempfile, urllib.request
import h5py, numpy as np
from PIL import Image

BUCKET = 'https://noaa-enterprise-rainrate-pds.s3.amazonaws.com/'
S, W, N, E = -7.0, -93.0, 4.0, -74.0  # Ecuador, Galápagos y el mar de alrededor
# Mismos colores que RainScale.precipStops de la app
STOPS = [(0.1, 0x9CCBFF), (0.5, 0x5B9BFF), (2, 0x2F66E8), (5, 0xF4CF45), (10, 0xF28A2E), (20, 0xE2473F), (40, 0xB64CC4)]
HEAVY = 7.6


def latest():
    now = dt.datetime.now(dt.timezone.utc)
    for h in range(3):
        p = (now - dt.timedelta(hours=h)).strftime('BLEND/RainRate-Blend-INST/%Y/%m/%d/%H/')
        x = urllib.request.urlopen(f'{BUCKET}?list-type=2&prefix={p}', timeout=20).read().decode()
        keys = sorted(re.findall(r'<Key>([^<]+\.nc)</Key>', x))
        if keys:
            return keys[-1]
    raise SystemExit('No hay datos de las últimas 3 horas')


def main(out):
    key = latest()
    t = dt.datetime.strptime(re.search(r'_s(\d{12})', key).group(1), '%Y%m%d%H%M')
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, 'r.nc')
        urllib.request.urlretrieve(BUCKET + key, f)
        with h5py.File(f) as h:
            v = h['RRQPE']
            r0, r1 = round((70 - N) / .02), round((70 - S) / .02)
            c0, c1 = round((W + 180) / .02), round((E + 180) / .02)
            raw = v[r0:r1 + 1, c0:c1 + 1].astype(float)
            mm = np.where(raw == v.attrs['_FillValue'][0], 0, raw * float(v.attrs['scale_factor'][0]))
    # Doble resolución suavizada, con las filas en proyección Mercator (la del mapa).
    merc = lambda a: math.log(math.tan(math.pi / 4 + math.radians(a) / 2))
    hh, ww = (mm.shape[0] - 1) * 2, (mm.shape[1] - 1) * 2
    ys = np.linspace(merc(N), merc(S), hh)
    fy = (N - np.degrees(2 * np.arctan(np.exp(ys)) - math.pi / 2)) / .02
    fx = np.linspace(0, mm.shape[1] - 1, ww)
    k = np.array([1, 2, 1]) / 4
    sm = np.apply_along_axis(np.convolve, 0, np.apply_along_axis(np.convolve, 1, mm, k, 'same'), k, 'same')
    y0, x0 = np.clip(fy.astype(int), 0, mm.shape[0] - 2), np.clip(fx.astype(int), 0, mm.shape[1] - 2)
    ay, ax = np.clip(fy - y0, 0, 1)[:, None], (fx - x0)[None, :]
    g = lambda j, i: sm[np.ix_(y0 + j, x0 + i)]
    z = (g(0, 0) * (1 - ax) + g(0, 1) * ax) * (1 - ay) + (g(1, 0) * (1 - ax) + g(1, 1) * ax) * ay
    xs = [s[0] for s in STOPS]
    img = np.zeros((hh, ww, 4))
    for c, sh in enumerate((16, 8, 0)):
        img[..., c] = np.interp(z, xs, [(s[1] >> sh) & 255 for s in STOPS])
    img[..., 3] = 255 * np.clip((z / .1 - .5) / .5, 0, 1) * (.55 + .3 * np.clip(z / 5, 0, 1))
    yy, xx = np.mgrid[0:hh, 0:ww]
    img[(z >= HEAVY) & ((yy + xx) % 14 < 2)] = (255, 138, 31, 235)  # rayas de lluvia fuerte
    os.makedirs(out, exist_ok=True)
    # 256 colores: pesa mucho menos y no se nota.
    Image.fromarray(img.astype('uint8')).quantize(256, method=Image.Quantize.FASTOCTREE).save(os.path.join(out, 'ahora.png'), optimize=True)
    # Picos de lluvia fuerte, separados al menos 2.5 grados.
    peaks, m = [], sm.copy()
    while len(peaks) < 6 and m.max() >= HEAVY:
        j, i = np.unravel_index(m.argmax(), m.shape)
        peaks.append([round(N - float(j) * .02, 2), round(W + float(i) * .02, 2), round(float(m[j, i]), 1)])
        m[max(0, j - 125):j + 126, max(0, i - 125):i + 126] = 0
    # Media por celda de 0.1°, de norte a sur y de oeste a este, en pasos de
    # 0.2 mm/h (un byte por celda, máximo 51 mm/h).
    ny, nx = round((N - S) / .1), round((E - W) / .1)
    cells = mm[:ny * 5, :nx * 5].reshape(ny, 5, nx, 5).mean(axis=(1, 3))
    grid = base64.b64encode(np.clip(np.round(cells / .2), 0, 255).astype('uint8').tobytes()).decode()
    with open(os.path.join(out, 'ahora.json'), 'w') as f:
        json.dump({'hora': t.strftime('%Y-%m-%dT%H:%M:00Z'), 'limites': [S, W, N, E], 'picos': peaks,
                   'celda': .1, 'paso': .2, 'nx': nx, 'ny': ny, 'valores': grid}, f)
    print(t, peaks, os.path.getsize(os.path.join(out, 'ahora.png')) // 1024, 'KB')


main(sys.argv[1])
