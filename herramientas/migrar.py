#!/usr/bin/env python3
"""migrar.py — Arma (o rearma) los ejercicios a partir de herramientas/migracion.yml.

    python3 herramientas/migrar.py MATERIAL [--solo SLUG ...] [--pisar]

MATERIAL es la carpeta `ejercicios/` del repo privado cartografia-material.
Para cada entrada del manifiesto:
  - convierte la fuente principal (org, md, tex) con org2qmd.py y le pone el encabezado YAML;
    si la fuente es un PDF, deja el texto extraído con pdftotext dentro de un bloque .pendiente
    para transcribirlo a mano;
  - copia las figuras que usa a figuras/ y los adjuntos a archivos/.
No pisa un index.qmd que ya existe (ya se editó a mano) salvo con --pisar.
"""
import argparse, glob, re, shutil, subprocess, sys, tempfile
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
TIPOS = {"TP": "tps", "Examen": "examenes", "Guía": "guias", "Tutorial": "tutoriales", "Actividad": "actividades", "Ejemplo": "ejemplos"}
FORMATOS = {".org": "org", ".md": "markdown", ".mkdwn": "markdown", ".mkdn": "markdown",
            ".mdown": "markdown", ".tex": "latex", ".txt": "markdown"}
OFIMATICA = {".docx", ".odt"}


def limpiar(md):
    """Saca lo que solo tenía sentido en el PDF viejo (saltos de página, opciones de org)."""
    md = re.sub(r"```\{=(?:tex|latex)\}\n\s*\\(?:vfill|newpage|clearpage|pagebreak|bigskip|medskip)\s*\n```\n?", "", md)
    md = re.sub(r"```\{=org\}\n(?:#\+[^\n]*\n)+```\n?", "", md)
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip() + "\n"


def encabezado(e):
    y = {"title": e["titulo"], "tipo": e["tipo"], "cursadas": e["cursadas"], "categories": e["temas"]}
    for k in ("subtitulo", "datos"):
        if e.get(k):
            y["subtitle" if k == "subtitulo" else k] = e[k]
    y["fuentes"] = [e["fuente"]] if e.get("fuente") else []
    y["fuentes"] += e.get("otras_fuentes", [])
    if e.get("adjuntos"):
        y["resources"] = ["archivos/*"]
    return "---\n" + yaml.safe_dump(y, allow_unicode=True, sort_keys=False, width=200) + "---\n\n"


def migrar(e, material, pisar):
    destino = RAIZ / "ejercicios" / TIPOS[e["tipo"]] / e["slug"]
    qmd = destino / "index.qmd"
    destino.mkdir(parents=True, exist_ok=True)
    # adjuntos (siempre se recopian)
    for patron in e.get("adjuntos", []):
        hallados = glob.glob(str(material / patron), recursive=True)
        if not hallados:
            print(f"  AVISO {e['slug']}: no hay adjuntos para {patron}")
        for f in hallados:
            (destino / "archivos").mkdir(exist_ok=True)
            shutil.copy2(f, destino / "archivos" / Path(f).name)
    if qmd.exists() and not pisar:
        print(f"  {e['slug']}: index.qmd ya existe, no se pisa")
        return
    cuerpo = ""
    fuente = material / e["fuente"] if e.get("fuente") else None
    tmpdir = None
    if fuente and fuente.suffix.lower() in OFIMATICA:
        # docx/odt → markdown con pandoc; las imágenes van a figuras/
        tmpdir = tempfile.TemporaryDirectory()
        md = Path(tmpdir.name) / "fuente.md"
        subprocess.run(["pandoc", str(fuente), "-t", "markdown-raw_html-native_divs-native_spans-bracketed_spans-link_attributes",
                        "--wrap=none", f"--extract-media={tmpdir.name}", "-o", str(md)], check=True)
        texto = md.read_text(encoding="utf-8")
        for img in Path(tmpdir.name).rglob("media/*"):
            (destino / "figuras").mkdir(exist_ok=True)
            shutil.copy2(img, destino / "figuras" / img.name)
        texto = re.sub(r"\]\(" + re.escape(tmpdir.name) + r"/media/", "](figuras/", texto)
        md.write_text(texto, encoding="utf-8")
        fuente = md
    if fuente and fuente.suffix.lower() == ".txt":
        crudo = fuente.read_bytes()
        try:
            texto = crudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = crudo.decode("latin-1")
        tmpdir = tmpdir or tempfile.TemporaryDirectory()
        fuente = Path(tmpdir.name) / "fuente.md"
        fuente.write_text(texto, encoding="utf-8")
    if fuente and fuente.suffix.lower() in FORMATOS:
        with tempfile.NamedTemporaryFile(suffix=".md") as t:
            r = subprocess.run([sys.executable, str(RAIZ / "herramientas/org2qmd.py"), "--de", FORMATOS[fuente.suffix.lower()],
                                str(fuente), t.name, "--imagenes", str(fuente.parent), "--figuras", str(destino / "figuras")]
                               + ([] if e.get("primer_titulo_es_titulo") else ["--conservar-titulos"]),
                               capture_output=True, text=True)
            for l in (r.stdout + r.stderr).splitlines():
                if "AVISO" in l or "Error" in l:
                    print(f"  {e['slug']}: {l}")
            cuerpo = limpiar(Path(t.name).read_text())
    elif fuente and fuente.suffix.lower() == ".pdf":
        texto = subprocess.run(["pdftotext", "-layout", str(fuente), "-"], capture_output=True, text=True).stdout
        cuerpo = ("::: {.pendiente titulo=\"transcribir del PDF original\"}\n```\n" + texto.strip() + "\n```\n:::\n")
    if e.get("nota"):
        cuerpo = e["nota"].strip() + "\n\n" + cuerpo
    qmd.write_text(encabezado(e) + cuerpo, encoding="utf-8")
    print(f"  {e['slug']}: {len(cuerpo.split())} palabras")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("material", type=Path)
    ap.add_argument("--solo", nargs="*")
    ap.add_argument("--pisar", action="store_true")
    a = ap.parse_args()
    entradas = yaml.safe_load((RAIZ / "herramientas/migracion.yml").read_text())
    for e in entradas:
        if a.solo and e["slug"] not in a.solo:
            continue
        migrar(e, a.material, a.pisar)


if __name__ == "__main__":
    main()
