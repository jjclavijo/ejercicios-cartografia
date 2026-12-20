#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["pyyaml"]
# ///
"""inventario_datos.py — Busca en el árbol original los datos pesados de cada ejercicio.

    uv run herramientas/inventario_datos.py ARBOL [--salida datos.tsv] [--capas] [--todas] [--material MATERIAL]

ARBOL     la carpeta Cartografia-nuevo (donde están los shp, gpkg, tif… que no van al repo).
Las rutas de `fuentes:` son relativas a ejercicios/ del material, y en el material ejercicios/ y clases/
tienen las mismas rutas que en el árbol original: se buscan ahí directamente.
MATERIAL  (opcional) un clon de cartografia-material, si alguna vez sus rutas dejan de coincidir:
          entonces se pasa por su _origen.tsv.

Para cada página con `datos:` en el encabezado (o todas, con --todas) junta candidatos de tres maneras:
  carpeta   archivos de datos en la carpeta de sus fuentes (y subcarpetas);
  proyecto  capas que usan los proyectos de QGIS (.qgs/.qgz) de esa carpeta y de archivos/;
  nombre    archivos de todo el árbol cuyo nombre aparece en `datos:`.
Escribe una fila por archivo (un shapefile cuenta con todos sus archivos hermanos) y, por pantalla,
un resumen por página con el total y lo que figura en `datos:` y no se encontró.

Lo que esté bajo una carpeta «entregas» no se lista nunca (sólo se cuenta): son trabajos de alumnos.
No modifica nada: sólo lee.
"""
import argparse, os, re, subprocess, sys, zipfile
from collections import defaultdict
from pathlib import Path, PurePosixPath

import yaml

RAIZ = Path(__file__).resolve().parent.parent

DATOS = {".shp", ".gpkg", ".geojson", ".json", ".topojson", ".kml", ".kmz", ".gml", ".csv", ".dxf",
         ".tif", ".tiff", ".asc", ".img", ".vrt", ".jp2", ".ecw", ".sqlite", ".zip", ".gz", ".7z",
         ".xlsx", ".xls", ".ods", ".nc", ".hgt", ".bil", ".dem", ".qgs", ".qgz", ".qml", ".jpg", ".jpeg", ".png"}
# en una carpeta se listan sólo estas (las imágenes y planillas sueltas suelen ser figuras o enunciados)
DATOS_CARPETA = DATOS - {".jpg", ".jpeg", ".png", ".xlsx", ".xls", ".ods", ".json", ".qml"}
# palabras de `datos:` que parecen nombres de archivo pero no lo son
PALABRAS = {"openstreetmap", "naturalearth", "geojson", "topojson", "traffic_signals", "geonames", "geopackage"}
HERMANOS_SHP = (".shp", ".shx", ".dbf", ".prj", ".cpg", ".qix", ".sbn", ".sbx", ".qpj", ".shp.xml")
RASTER = {".tif", ".tiff", ".asc", ".img", ".vrt", ".jp2", ".ecw", ".hgt", ".bil", ".dem", ".jpg", ".jpeg", ".png", ".nc"}


def es_entrega(ruta):
    return any(p.lower().startswith("entrega") for p in PurePosixPath(ruta).parts)


def leer_paginas(todas):
    for qmd in sorted((RAIZ / "ejercicios").glob("*/*/index.qmd")):
        texto = qmd.read_text(encoding="utf-8")
        m = re.match(r"---\n(.*?)\n---", texto, re.S)
        y = yaml.safe_load(m.group(1)) if m else {}
        if y.get("datos") or todas:
            yield f"{qmd.parent.parent.name}/{qmd.parent.name}", qmd.parent, y


def leer_origen(material):
    origen = {}
    for linea in (material / "_origen.tsv").read_text(encoding="utf-8").splitlines():
        c = linea.split("\t")
        if len(c) >= 3 and not linea.startswith("#"):
            origen[c[0]] = c[2]
    return origen


def carpetas_originales(fuente, origen):
    """Carpeta(s) del árbol original que corresponden a una ruta de `fuentes:`."""
    f = fuente.strip()
    if " " in f.split("/")[0] or f.startswith("repo "):  # texto libre («repo recursos-tematica…»)
        return set()
    m = str(PurePosixPath("ejercicios") / f)
    m = os.path.normpath(m).replace(os.sep, "/")  # ../clases/… → clases/…
    if origen is None:  # mismas rutas que en el árbol original
        return {m if not Path(m).suffix else str(PurePosixPath(m).parent)}
    if m in origen:
        return {str(PurePosixPath(origen[m]).parent)}
    pref = m.rstrip("/") + "/"
    hallado = set()
    for mat, ori in origen.items():
        if mat.startswith(pref):
            resto = mat[len(pref):]
            if ori.endswith(resto):
                hallado.add(ori[: len(ori) - len(resto)].rstrip("/"))
    return hallado


def indice_nombres(arbol):
    idx = defaultdict(list)
    for dp, dn, fn in os.walk(arbol):
        dn[:] = [d for d in dn if not d.startswith(".")]
        for f in fn:
            if Path(f).suffix.lower() in DATOS:
                rel = os.path.relpath(os.path.join(dp, f), arbol).replace(os.sep, "/")
                idx[f.lower()].append(rel)
                idx[Path(f).stem.lower()].append(rel)
    return idx


def fuentes_de_proyecto(ruta):
    """Rutas de las capas de un proyecto de QGIS (.qgs o .qgz)."""
    try:
        if ruta.suffix.lower() == ".qgz":
            with zipfile.ZipFile(ruta) as z:
                nombre = next(n for n in z.namelist() if n.endswith(".qgs"))
                xml = z.read(nombre).decode("utf-8", "replace")
        else:
            xml = ruta.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        print(f"  AVISO: no se pudo leer {ruta.name}: {e}", file=sys.stderr)
        return []
    salida = []
    for ds in re.findall(r"<datasource>(.*?)</datasource>", xml, re.S):
        ds = ds.strip().replace("&amp;", "&")
        if not ds:
            continue
        if re.match(r"^(dbname=|url=|type=xyz|http|crs=|service=|contextualWMSLegend|tilePixelRatio|memory)", ds):
            continue  # servicios, bases de datos, capas en memoria: no son archivos
        ds = ds.split("|")[0]
        ds = re.sub(r"^/vsizip/", "", ds)
        if ds.startswith("file:"):
            ds = ds[5:].split("?")[0]
        salida.append(ds)
    return salida


def resolver_capa(ds, proyecto_rel, arbol, idx):
    """Una ruta de capa de un proyecto → ruta relativa al árbol, si existe."""
    base = PurePosixPath(proyecto_rel).parent
    cand = os.path.normpath(str(base / ds)).replace(os.sep, "/")
    if (arbol / cand).is_file():
        return cand
    nombre = PurePosixPath(ds.replace("\\", "/")).name.lower()  # ruta absoluta de otra máquina
    hallados = [h for h in idx.get(nombre, []) if not es_entrega(h)]
    return hallados[0] if len(hallados) == 1 else (hallados or None)


def tamano(arbol, rel):
    p = arbol / rel
    if p.suffix.lower() == ".shp":
        stem = str(p)[:-4]
        return sum(os.path.getsize(stem + h) for h in HERMANOS_SHP if os.path.isfile(stem + h))
    return p.stat().st_size if p.is_file() else 0


def capas(arbol, rel):
    p = str(arbol / rel)
    ext = Path(rel).suffix.lower()
    try:
        if ext in RASTER:
            out = subprocess.run(["gdalinfo", p], capture_output=True, text=True, timeout=60).stdout
            tam = re.search(r"Size is (\d+), (\d+)", out)
            tipos = re.findall(r"Band \d+ .*?Type=(\w+)", out)
            crs = re.search(r'(?:PROJCRS|GEOGCRS|PROJCS|GEOGCS)\["([^"]+)"', out)
            return (f"{tam.group(1)}x{tam.group(2)} " if tam else "") + f"{len(tipos)} banda(s) {','.join(sorted(set(tipos)))}" + (f"; {crs.group(1)}" if crs else "")
        if ext in {".shp", ".gpkg", ".geojson", ".kml", ".kmz", ".gml", ".dxf", ".sqlite", ".topojson"}:
            r = subprocess.run(["ogrinfo", "-ro", "-q", p], capture_output=True, text=True, timeout=60)
            if r.returncode or (ext == ".gpkg" and not re.search(r"^\d+: ", r.stdout, re.M)):
                if ext == ".gpkg":  # GeoPackage sólo con rasters: ogrinfo no lo abre
                    g = subprocess.run(["gdalinfo", p], capture_output=True, text=True, timeout=60).stdout
                    tam = re.search(r"Size is (\d+), (\d+)", g)
                    sub = re.findall(r"SUBDATASET_\d+_NAME=", g)
                    if tam or sub:
                        return f"raster {tam.group(1)}x{tam.group(2)}" if tam else f"{len(sub)} raster(s)"
                return "(GDAL no lo pudo abrir)"
            out = r.stdout
            nombres = re.findall(r"^\d+: (.+)$", out, re.M)
            return f"{len(nombres)} capa(s): " + "; ".join(nombres[:8]) + (" …" if len(nombres) > 8 else "")
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return "(sin GDAL)"
    return ""


def tokens_datos(datos):
    """Nombres de archivo (o de capa) que aparecen en el texto de `datos:`."""
    texto = " ".join(map(str, datos or []))
    toks = set(re.findall(r"[\w+\-.áéíóúñÁÉÍÓÚÑ]+\.(?:" + "|".join(e[1:] for e in DATOS) + r")\b", texto, re.I))
    toks |= {t for t in re.findall(r"[\w+\-áéíóúñ]{4,}", texto) if re.search(r"[_\d]|[a-z][A-Z]", t)}  # Puntos_x, ne_10m…, ortodromBsAs
    toks = {t.lower() for t in toks if not t.isdigit()} - PALABRAS
    # si está «x.shp», no hace falta buscar también «x»
    return {t for t in toks if not any(o != t and o.startswith(t + ".") for o in toks)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("arbol", type=Path)
    ap.add_argument("--material", type=Path, help="clon de cartografia-material (opcional)")
    ap.add_argument("--salida", type=Path, default=Path("datos.tsv"))
    ap.add_argument("--capas", action="store_true", help="describir capas y rasters con ogrinfo/gdalinfo")
    ap.add_argument("--todas", action="store_true", help="también las páginas sin `datos:`")
    a = ap.parse_args()
    arbol = a.arbol.expanduser().resolve()
    origen = leer_origen(a.material.expanduser()) if a.material else None
    print("Indexando el árbol…", file=sys.stderr)
    idx = indice_nombres(arbol)

    filas, excluidos = [], 0
    for pagina, carpeta_pag, y in leer_paginas(a.todas):
        vistos = {}

        def agregar(rel, como, nota=""):
            nonlocal excluidos
            if es_entrega(rel):
                excluidos += 1
                return
            if Path(rel).suffix.lower() in {".shx", ".dbf", ".prj", ".cpg", ".qix", ".sbn", ".sbx", ".qpj"}:
                return  # van con su .shp
            if rel not in vistos:
                vistos[rel] = [como, nota]
            elif como not in vistos[rel][0]:
                vistos[rel][0] += "+" + como

        carpetas = set()
        for f in y.get("fuentes") or []:
            carpetas |= carpetas_originales(str(f), origen)
        proyectos = []
        for c in sorted(carpetas):
            base = arbol / c
            if not base.is_dir():
                print(f"  AVISO {pagina}: no está la carpeta {c}", file=sys.stderr)
                continue
            for dp, dn, fn in os.walk(base):
                dn[:] = [d for d in dn if not d.startswith(".")]
                for f in fn:
                    rel = os.path.relpath(os.path.join(dp, f), arbol).replace(os.sep, "/")
                    ext = Path(f).suffix.lower()
                    if ext in DATOS_CARPETA:
                        agregar(rel, "carpeta")
                    if ext in {".qgs", ".qgz"}:
                        proyectos.append((Path(dp) / f, rel))
        for p in (carpeta_pag / "archivos").glob("*.qg[sz]") if (carpeta_pag / "archivos").is_dir() else []:
            hallado = idx.get(p.name.lower(), [])
            proyectos.append((p, hallado[0] if len(hallado) == 1 else f"(repo)/{p.name}"))
        for p, prel in proyectos:
            for ds in fuentes_de_proyecto(p):
                r = resolver_capa(ds, prel, arbol, idx)
                if isinstance(r, str):
                    agregar(r, "proyecto", PurePosixPath(prel).name)
                elif isinstance(r, list):
                    for x in r:
                        agregar(x, "proyecto?", f"{PurePosixPath(prel).name}: varias con ese nombre")
                else:
                    agregar(f"(falta) {ds}", "proyecto", f"{PurePosixPath(prel).name}: no está en el árbol")

        no_hallados = []
        for t in sorted(tokens_datos(y.get("datos"))):
            todos = idx.get(t, []) or [r for k, v in idx.items() if Path(t).suffix and k.endswith(" " + t) for r in v]
            hallados = [h for h in todos if not es_entrega(h)]
            excluidos += len(todos) - len(hallados)
            if not hallados and not (Path(t).suffix and any(not es_entrega(h) for h in idx.get(Path(t).stem, []))):
                no_hallados.append(t)
            for h in hallados:
                agregar(h, "nombre", t if len(hallados) == 1 else f"{t}: {len(hallados)} con ese nombre")

        total = 0
        for rel, (como, nota) in sorted(vistos.items()):
            b = tamano(arbol, rel) if not rel.startswith("(falta)") else 0
            total += b
            desc = capas(arbol, rel) if a.capas and b else ""
            filas.append([pagina, como, rel, Path(rel).suffix.lower(), str(b), f"{b/1e6:.1f}", desc, nota])
        print(f"{pagina}: {len(vistos)} archivos, {total/1e6:.1f} MB"
              + (f"; en `datos:` y no encontrados: {', '.join(no_hallados)}" if no_hallados else ""))

    with open(a.salida, "w", encoding="utf-8") as s:
        s.write("pagina\tcomo\tarchivo\text\tbytes\tMB\tcapas\tnota\n")
        for f in filas:
            s.write("\t".join(c.replace("\t", " ") for c in f) + "\n")
    print(f"\n{len(filas)} filas en {a.salida}" + (f"; {excluidos} archivos de entregas no listados" if excluidos else ""))


if __name__ == "__main__":
    main()
