#!/usr/bin/env python3
"""mapas.py — Dibuja grillas y costas en una proyección de PROJ, para las figuras de los ejercicios.

    python3 herramientas/mapas.py "+proj=fouc" salida.pdf [--paso 15] [--lon0 LON] [--circulo R]

Las líneas de costa (herramientas/datos/costas.csv, Natural Earth simplificado, dominio público)
son polilíneas separadas por filas vacías. Sirve para reemplazar figuras de terceros por figuras propias.
"""
import argparse, csv, math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pyproj import Transformer
from pathlib import Path

COSTAS = Path(__file__).parent / "datos" / "costas.csv"


def costas():
    linea = []
    with open(COSTAS) as f:
        next(f)
        for fila in csv.reader(f):
            if not fila:
                if linea:
                    yield np.array(linea)
                linea = []
            else:
                linea.append((float(fila[0]), float(fila[1])))
    if linea:
        yield np.array(linea)


def dibujar(proj, salida, paso=15, lon0=0.0, ancho=6, circulo=None):
    t = Transformer.from_crs("+proj=longlat +R=1 +no_defs", proj + " +R=1 +no_defs", always_xy=True)
    fig, ax = plt.subplots(figsize=(ancho, ancho))

    def trazo(lon, lat, **kw):
        x, y = t.transform(lon, lat)
        x, y = np.asarray(x, float), np.asarray(y, float)
        ok = np.isfinite(x) & np.isfinite(y)
        x[~ok] = np.nan
        y[~ok] = np.nan
        # cortar saltos grandes (cruces del antimeridiano o del borde)
        d = np.hypot(np.diff(x), np.diff(y))
        lim = 0.5 * np.nanmax(np.abs(x[ok])) if ok.any() else 1
        cortes = np.where(d > lim)[0]
        x = np.insert(x, cortes + 1, np.nan)
        y = np.insert(y, cortes + 1, np.nan)
        ax.plot(x, y, **kw)

    fino = np.linspace(-90, 90, 361)
    for lon in np.arange(-180, 180.1, paso):
        trazo(np.full_like(fino, lon0 + lon), fino, color="0.55", lw=0.5)
    fino = np.linspace(-180, 180, 721)
    for lat in np.arange(-90 + paso, 90, paso):
        trazo(lon0 + fino, np.full_like(fino, lat), color="0.55", lw=0.5)
    # borde: los meridianos extremos
    if circulo:  # azimutales del mundo entero: el borde es un círculo
        a = np.linspace(0, 2 * np.pi, 400)
        ax.plot(circulo * np.cos(a), circulo * np.sin(a), color="black", lw=1)
    else:
        lats = np.linspace(-90, 90, 361)
        for lon in (lon0 - 179.999, lon0 + 179.999):
            trazo(np.full_like(lats, lon), lats, color="black", lw=1)
    for c in costas():
        trazo(c[:, 0], c[:, 1], color="black", lw=0.6)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(salida, bbox_inches="tight", pad_inches=0.02)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("proj")
    ap.add_argument("salida")
    ap.add_argument("--paso", type=float, default=15)
    ap.add_argument("--lon0", type=float, default=0)
    ap.add_argument("--circulo", type=float, help="radio del borde circular (proyecciones azimutales)")
    a = ap.parse_args()
    dibujar(a.proj, a.salida, a.paso, a.lon0, circulo=a.circulo)
