#!/usr/bin/env python3
"""limpiar_metadatos.py — Vacía autor y «modificado por» de los adjuntos de Office (xlsx, docx, pptx, ods, odt).

    python3 herramientas/limpiar_metadatos.py [CARPETA]   (por defecto: ejercicios/)

Los adjuntos se publican; sus metadatos pueden traer nombres de quien los editó.
Reescribe el archivo solo si hay algo que borrar.
"""
import re, shutil, sys, tempfile, zipfile
from pathlib import Path

PATRONES = [
    (r"<dc:creator>[^<]*</dc:creator>", "<dc:creator></dc:creator>"),
    (r"<cp:lastModifiedBy>[^<]*</cp:lastModifiedBy>", "<cp:lastModifiedBy></cp:lastModifiedBy>"),
    (r"<meta:initial-creator>[^<]*</meta:initial-creator>", "<meta:initial-creator></meta:initial-creator>"),
]
INTERNOS = {"docProps/core.xml", "meta.xml"}


def limpiar(f):
    with zipfile.ZipFile(f) as z:
        if not INTERNOS & set(z.namelist()):
            return False
        cambios = {}
        for n in INTERNOS & set(z.namelist()):
            t = z.read(n).decode("utf-8")
            u = t
            for a, b in PATRONES:
                u = re.sub(a, b, u)
            if u != t:
                cambios[n] = u
        if not cambios:
            return False
        tmp = Path(tempfile.mkstemp(suffix=f.suffix)[1])
        with zipfile.ZipFile(tmp, "w") as out:
            for info in z.infolist():
                datos = cambios[info.filename].encode("utf-8") if info.filename in cambios else z.read(info.filename)
                out.writestr(info, datos)
    shutil.move(tmp, f)
    return True


if __name__ == "__main__":
    raiz = Path(sys.argv[1] if len(sys.argv) > 1 else "ejercicios")
    for f in sorted(raiz.rglob("*")):
        if f.suffix.lower() in {".xlsx", ".docx", ".pptx", ".ods", ".odt"} and limpiar(f):
            print("limpio:", f)
