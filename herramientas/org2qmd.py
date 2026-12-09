#!/usr/bin/env python3
"""
org2qmd.py — Convierte un apunte viejo en org-mode (pipeline de apuntes-src) a .qmd.

    python3 herramientas/org2qmd.py apunte.org salida.md [--imagenes DIR --figuras DIR]
    python3 herramientas/org2qmd.py --de markdown apunte.md salida.md
    python3 herramientas/org2qmd.py --de latex apunte.tex salida.md   (clases tufte incluidas)

El primer título del org pasa a ser el título del apunte (se informa; va al YAML a mano)
y las secciones quedan con `##` como nivel superior.

Resuelve las convenciones del pipeline viejo:
  - `::: clase` … `::::::`         → bloque semántico (derecha → apartado)
  - `#+NAME: eqn:x` + equation      → $$ … $$ {#eq-x}
  - `[[eqn:x]]`                     → @eq-x
  - `[[file:img/x.png]]`            → ![](figuras/x.png)  (las raster conservan la extensión)
  - `\\includepdf{./diag/x.pdf}`     → ![](figuras/x)      (vectoriales: x.pdf y x.svg)
  - `\\mathds`                       → `\\mathbb`; `\\symbf` → `\\boldsymbol`
  - `\\label{x}` en un entorno, `\\ref{x}` → {#eq-x}, @eq-x
  - bloque con imágenes (`::: derecha`, `::: figure`) → figura de Quarto, con `[fig:x]` como
    etiqueta y `\\caption{…}` (o el texto que acompaña, p. ej. el crédito) como epígrafe
  - `::: tabla` → la tabla sola
  - bloques `#+BEGIN_EXPORT latex` que quedan sueltos se descartan y se avisa
  - subárboles :noexport:           → se excluyen (pandoc); se pueden extraer con --solo-noexport
Después parte el texto en una oración por línea (fuera de las ecuaciones).
Requiere pandoc.
"""
import argparse, re, subprocess, sys
from pathlib import Path

DIV_RENOMBRE = {"derecha": "apartado"}
DIV_SIN_ENVOLTORIO = {"tabla"}
RX_IMG = re.compile(r"\[\[(?:file:)?(?:\./)?((?:img|imgs|diag)/[^\]]+?\.(?:png|jpg|jpeg|pdf|svg))\]\]")
FIGURAS: list[tuple[list[str], str | None, str, bool]] = []   # (imágenes, etiqueta, epígrafe, venía del margen)
AVISOS: list[str] = []
ETIQUETAS_FIG: set[str] = set()


def figura(bloque: list[str], de_margen: bool = False) -> str:
    texto = "\n".join(bloque)
    imgs = RX_IMG.findall(texto)
    m = re.search(r"\[fig:([^\]]+)\]", texto)
    etiqueta = m.group(1) if m else None
    if etiqueta:
        base, n = etiqueta, 2
        while etiqueta in ETIQUETAS_FIG:
            etiqueta = f"{base}-{n}"; n += 1
        ETIQUETAS_FIG.add(etiqueta)
    cap = re.search(r"\\caption\{(.+?)\}\s*$", texto, flags=re.M)
    if cap:
        epigrafe = cap.group(1)
    else:
        resto = re.sub(r"#\+BEGIN_EXPORT latex.*?#\+END_EXPORT", "", texto, flags=re.S)
        resto = RX_IMG.sub("", resto)
        resto = re.sub(r"\[fig:[^\]]+\]|\b[a-d]\)", "", resto)
        epigrafe = " ".join(resto.split())
    epigrafe = re.sub(r"\*([^*]+)\*", r"**\1**", epigrafe)
    FIGURAS.append((imgs, etiqueta, epigrafe, de_margen))
    return f"FIGURABLOQUE{len(FIGURAS) - 1}FIN"


def es_figura(clase: str, bloque: list[str]) -> bool:
    """Un bloque es figura si tiene imágenes y poco más que un epígrafe o crédito."""
    texto = "\n".join(bloque)
    if not RX_IMG.search(texto):
        return False
    if clase == "figure" or re.search(r"\\caption\{|\[fig:", texto):
        return True
    resto = re.sub(r"#\+BEGIN_EXPORT latex.*?#\+END_EXPORT", "", RX_IMG.sub("", texto), flags=re.S)
    return len(resto.split()) <= 30 and "$$" not in resto and "\\[" not in resto


def poner_figura(m) -> str:
    imgs, etiqueta, epigrafe, de_margen = FIGURAS[int(m.group(m.lastindex))]
    if not epigrafe.strip():
        etiqueta = None   # una figura numerada necesita epígrafe; sin él va como imagen suelta
    rutas = [re.sub(r"^(img|imgs|diag)/", "figuras/", x) for x in imgs]
    rutas = [r[:-4] if r.endswith(".pdf") else r for r in rutas]
    if len(rutas) == 1:
        partes = ([f"#fig-{etiqueta}"] if etiqueta else []) + (["width=70%"] if de_margen else [])
        attr = "{" + " ".join(partes) + "}" if partes else ""
        return f"![{epigrafe}]({rutas[0]}){attr}"
    attr = (f"#fig-{etiqueta} " if etiqueta else "") + f"layout-ncol={len(rutas)}"
    cuerpo = "\n\n".join(f"![]({r})" for r in rutas)
    pie = f"\n\n{epigrafe}" if epigrafe.strip() else ""
    return f"::: {{{attr}}}\n\n{cuerpo}{pie}\n\n:::"


ECUACIONES: list[tuple[str, str | None]] = []   # (latex, etiqueta), fuera de pandoc


def ecuacion(texto: str, etiqueta: str | None = None) -> str:
    ECUACIONES.append((texto.strip(), etiqueta))
    return f"MATHBLOQUE{len(ECUACIONES) - 1}FIN"


def preprocesar(org: str) -> str:
    lineas = org.splitlines()
    out, pila = [], []
    i = 0
    while i < len(lineas):
        l = lineas[i]
        if l.startswith("#+LATEX_CLASS"):
            i += 1; continue
        m = re.match(r"^:::\s*([A-Za-z]+)\s*$", l)
        if m:
            j = i + 1; prof = 1
            while j < len(lineas):
                if re.match(r"^:::\s*[A-Za-z]+\s*$", lineas[j]): prof += 1
                elif re.match(r"^::::+\s*$", lineas[j]):
                    prof -= 1
                    if prof == 0: break
                j += 1
            bloque = lineas[i + 1:j]
            if prof == 0 and es_figura(m.group(1), bloque):
                out.append(""); out.append(figura(bloque, m.group(1) == "derecha")); out.append("")
                i = j + 1; continue
            if m.group(1) in DIV_SIN_ENVOLTORIO:
                pila.append(None); i += 1; continue
            clase = DIV_RENOMBRE.get(m.group(1), m.group(1))
            pila.append(clase); out.append(f"#+begin_{clase}"); i += 1; continue
        if re.match(r"^::::+\s*$", l) and pila:
            c = pila.pop()
            if c: out.append(f"#+end_{c}")
            i += 1; continue
        m = re.match(r"^#\+NAME:\s*eqn:(\S+)", l)
        etiqueta = m.group(1) if m else None
        k = i + 1 if m else i
        menv = re.match(r"^\s*\\begin\{(equation|align)\*?\}", lineas[k]) if k < len(lineas) else None
        if menv:
            env = menv.group(1)
            j = k + 1; cuerpo = []
            while j < len(lineas) and not re.match(r"^\s*\\end\{" + env, lineas[j]):
                # \nonumber no aplica; un $$ suelto dentro de un entorno es un error de tipeo del original
                cuerpo.append(lineas[j].replace("\\nonumber", "").replace("$$", "")); j += 1
            texto = "\n".join(cuerpo)
            etiq_int = re.findall(r"\\label\{([^}]+)\}", texto)
            if etiq_int and not etiqueta:
                etiqueta = etiq_int[0]
                if len(etiq_int) > 1:
                    AVISOS.append(f"entorno con varias \\label ({etiq_int}); se usa solo la primera")
            texto = re.sub(r"\s*\\label\{[^}]+\}", "", texto)
            internas = re.split(r"^#\+NAME:\s*eqn:(\S+)\s*$", texto, flags=re.M)
            if len(internas) > 1:   # align con varias ecuaciones etiquetadas: una ecuación por etiqueta
                for et, parte in zip(internas[1::2], internas[2::2]):
                    parte = re.sub(r"\\\\\s*$", "", parte.strip())
                    out.append(""); out.append(ecuacion(parte, et)); out.append("")
                i = j + 1; continue
            if env == "align":
                texto = "\\begin{aligned}\n" + texto + "\n\\end{aligned}"
            out.append(ecuacion(texto, etiqueta))
            i = j + 1; continue
        if pila and pila[-1] and re.match(r"^\*+ ", l):   # un título dentro de un bloque pasa a ser su título
            t = re.sub(r"^\*+ +", "", l).strip().rstrip(".")
            t = re.sub(r"^Apartado:\s*", "", t)
            out.append(f"DIVTITULO{t}DIVFIN"); i += 1; continue
        out.append(l); i += 1
    s = "\n".join(out) + "\n"
    s = re.sub(r"\[\[eqn:([^\]]+)\]\]", r"EQREF\1EQFIN", s)
    s = re.sub(r"\\(?:eq)?ref\{([^}]+)\}", r"EQREF\1EQFIN", s)
    s = re.sub(r"\[\[fig:([^\]]+)\]\]", r"FIGREF\1FIN", s)
    s = s.replace("\\symbf", "\\boldsymbol")
    # notas al pie vacías en el original: se sacan la llamada y la definición
    vacias = re.findall(r"^\[fn:([^\]]+)\][ \t]*$(?=\n(?:\s*\n|\[fn:|\Z))", s, flags=re.M)
    for n in vacias:
        s = re.sub(r"^\[fn:" + re.escape(n) + r"\][ \t]*$\n?", "", s, flags=re.M)
        s = re.sub(r"\s?\[fn:" + re.escape(n) + r"\]", "", s)
    if vacias:
        AVISOS.append(f"notas al pie vacías en el original, quitadas: {vacias}")
    # imágenes sueltas (fuera de un bloque de figura)
    s = RX_IMG.sub(lambda m: "[[file:" + re.sub(r"^(img|imgs|diag)/", "figuras/", m.group(1)) + "]]", s)
    s = re.sub(r"\[\[file:(?:\./)?img/([^\]]+?)\.(png|jpg|jpeg|pdf)\]\]", r"[[file:figuras/\1.\2]]", s)
    s = re.sub(r"#\+BEGIN_EXPORT latex\s*\n\\includepdf\[[^\]]*\]\{\./diag/([^}]+)\.pdf\}\s*\n#\+END_EXPORT",
               r"[[file:figuras/\1.pdf]]", s)
    s = s.replace("\\mathds", "\\mathbb")
    sueltos = re.findall(r"#\+BEGIN_EXPORT latex.*?#\+END_EXPORT", s, flags=re.S | re.I)
    if sueltos:
        AVISOS.append(f"{len(sueltos)} bloques de LaTeX crudo descartados")
        s = re.sub(r"#\+BEGIN_EXPORT latex.*?#\+END_EXPORT\n?", "", s, flags=re.S | re.I)
    return s


def preprocesar_latex(tex: str) -> str:
    """Macros de tufte y del preámbulo que pandoc no conoce."""
    m = re.search(r"\\begin\{document\}(.*?)\\end\{document\}", tex, flags=re.S)
    cuerpo = m.group(1) if m else tex
    cuerpo = re.sub(r"\\newthought\{([^}]*)\}", r"\\textbf{\1}", cuerpo)
    cuerpo = re.sub(r"\\index\{(?:[^{}]|\{[^{}]*\})*\}", "", cuerpo)
    cuerpo = re.sub(r"\\normalsubformula\{", r"{", cuerpo)
    cuerpo = re.sub(r"\\wideslash\{([^}]*)\}\{([^}]*)\}", r"{}^{\1}/_{\2}", cuerpo)
    cuerpo = re.sub(r"\\chapter\*?\{", r"\\section{", cuerpo)
    cuerpo = re.sub(r"\\ref\{fig:([^}]+)\}", r"FIGREF\1FIN", cuerpo)
    cuerpo = re.sub(r"\\(?:sidenote|marginnote)(?:\[[^\]]*\])?\{", r"\\footnote{", cuerpo)
    cuerpo = re.sub(r"\\begin\{(figure\*|fullwidth)\}", r"\\begin{figure}", cuerpo)
    cuerpo = re.sub(r"\\end\{(figure\*|fullwidth)\}", r"\\end{figure}", cuerpo)
    cuerpo = re.sub(r"\\(maketitle|newpage|clearpage|tableofcontents|vfill|null|centering)\b", "", cuerpo)
    # figuras de Inkscape (\incfig{n} → n.pdf_tex): se compilan aparte a figuras/n.pdf
    cuerpo = re.sub(r"\\incfig\{([^}]+)\}", r"\\includegraphics{\1}", cuerpo)
    cuerpo = re.sub(r"\\scalebox\{[^}]*\}\{\s*(\\includegraphics(?:\[[^\]]*\])?\{[^}]*\})\s*\}", r"\1", cuerpo)
    cuerpo = re.sub(r"\\(smallcaps|textsc)\{", r"\\textsc{", cuerpo)
    # entornos figure: se arman aparte (pandoc los pasa a HTML cuando tienen más de una imagen o texto)
    def fig_latex(m):
        cuerpo_fig = m.group(2)
        imgs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{(?:[^}]*/)?([^}/]+)\}", cuerpo_fig)
        if not imgs:
            return m.group(0)
        lab = re.search(r"\\label\{([^}]+)\}", cuerpo_fig)
        cap = re.search(r"\\caption\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}", cuerpo_fig)
        resto = re.sub(r"\\(includegraphics|caption|label)(\[[^\]]*\])?\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}", "", cuerpo_fig)
        resto = re.sub(r"\\(centering|hfill|null|small|footnotesize|scriptsize)\b|\b[a-d]\)", "", resto)
        resto = " ".join(resto.split())
        textos = [t for t in [cap.group(1) if cap else "", resto] if t.strip()]
        epigrafe = " ".join(textos)
        epigrafe = re.sub(r"\\\((.+?)\\\)", r"$\1$", epigrafe)
        epigrafe = re.sub(r"\\textit\{([^}]*)\}|\\emph\{([^}]*)\}", lambda q: "*" + (q.group(1) or q.group(2)) + "*", epigrafe)
        epigrafe = re.sub(r"\\textbf\{([^}]*)\}", r"**\1**", epigrafe)
        epigrafe = epigrafe.replace("``", '"').replace("''", '"')
        etiqueta = re.sub(r"^fig[:-]", "", lab.group(1)).replace(":", "-") if lab else None
        if etiqueta:
            base, n = etiqueta, 2
            while etiqueta in ETIQUETAS_FIG:
                etiqueta = f"{base}-{n}"; n += 1
            ETIQUETAS_FIG.add(etiqueta)
        FIGURAS.append(([f"figuras/{x}" for x in imgs], etiqueta, epigrafe, m.group(1) == "marginfigure"))
        return f"\n\nFIGURABLOQUE{len(FIGURAS) - 1}FIN\n\n"
    cuerpo = re.sub(r"\\begin\{(figure|marginfigure)\}(?:\[[^\]]*\])?(.*?)\\end\{\1\}", fig_latex, cuerpo, flags=re.S)
    # imágenes: solo el nombre, en figuras/
    cuerpo = re.sub(r"\\includegraphics(\[[^\]]*\])?\{(?:[^}]*/)?([^}/]+)\}", r"\\includegraphics{figuras/\2}", cuerpo)
    return cuerpo


def compilar_pdf_tex(pdftex: Path, destino: Path) -> None:
    """Figura de Inkscape (pdf + pdf_tex con los textos) → un PDF autónomo con los textos incluidos."""
    import shutil, tempfile
    with tempfile.TemporaryDirectory() as tmp:
        for f in pdftex.parent.glob(pdftex.name.replace(".pdf_tex", "") + ".pdf*"):
            shutil.copy2(f, tmp)
        doc = ("\\documentclass[border=2pt]{standalone}\n\\usepackage{graphicx,xcolor,transparent}\n"
               "\\usepackage[T1]{fontenc}\n\\usepackage{amsmath,amssymb}\n\\renewcommand{\\familydefault}{\\sfdefault}\n"
               "\\begin{document}\\def\\svgwidth{12cm}\\input{" + pdftex.name + "}\\end{document}\n")
        (Path(tmp) / "fig.tex").write_text(doc)
        r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "fig.tex"], cwd=tmp, capture_output=True, text=True)
        if (Path(tmp) / "fig.pdf").exists():
            shutil.copy2(Path(tmp) / "fig.pdf", destino)
        else:
            AVISOS.append(f"no compiló la figura {pdftex.name}")


def pandoc(org: str, formato: str = "org") -> str:
    r = subprocess.run(["pandoc", "-f", formato, "-t", "markdown-simple_tables-grid_tables",
                        "--wrap=none"], input=org, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr)
    return r.stdout


def partir_oraciones(parrafo: str) -> str:
    """Una oración por línea, sin tocar lo que está entre $…$."""
    if parrafo.lstrip().startswith(("#", ":::", "|", "!", "$$", "- ", "* ", "[^", "<")) \
            or re.match(r"\s*\d+\.\s", parrafo) or "$$" in parrafo or "\n|" in parrafo:
        return parrafo
    trozos, actual, en_math = [], "", False
    k = 0
    while k < len(parrafo):
        ch = parrafo[k]
        actual += ch
        if ch == "$" and (k == 0 or parrafo[k - 1] != "\\"):
            en_math = not en_math
        elif not en_math and ch in ".?!" and k + 2 < len(parrafo) and parrafo[k + 1] == " " \
                and re.match(r"[A-ZÁÉÍÓÚÑ¿¡]", parrafo[k + 2]) \
                and not re.search(r"(\b[A-Z]|\bp|\bvol|\bno|\bej|\bpág|\bfig)\.$", actual):
            trozos.append(actual.strip()); actual = ""; k += 1
        k += 1
    trozos.append(actual.strip())
    return "\n".join(t for t in trozos if t)


def bloque_math(m):
    etiqueta = m.group(2) or ""
    return "\n$$\n" + m.group(1).strip() + "\n$$" + (" " + etiqueta.strip() if etiqueta else "") + "\n"


def arreglar_parrafo(p: str) -> str:
    if not p.strip():
        return p
    ind = re.match(r"[ \t]*", p).group(0)
    lineas = p.split("\n")
    cuerpo = "\n".join(l[len(ind):] if l.startswith(ind) else l.lstrip() for l in lineas)
    if "$$" in cuerpo:
        cuerpo = re.sub(r"[ \t]*\$\$(.+?)\$\$( \{#eq-[^}]+\})?[ \t]*", bloque_math, cuerpo, flags=re.S)
        cuerpo = re.sub(r"\n{2,}", "\n", cuerpo).strip("\n")
    else:
        cuerpo = partir_oraciones(cuerpo)
    return "\n".join((ind + l) if l.strip() else l for l in cuerpo.split("\n"))


def postprocesar(md: str, quitar_primer_titulo: bool) -> tuple[str, str | None]:
    # ecuaciones apartadas antes de pandoc
    def poner(m):
        tex, et = ECUACIONES[int(m.group(1))]
        return "$$" + tex + "$$" + (f" EQLABEL{et}EQFIN" if et else "")
    md = re.sub(r"MATHBLOQUE(\d+)FIN", poner, md)
    def poner_figura_sangrada(m):
        ind = m.group(1)
        return "\n".join((ind + l) if l.strip() else l for l in poner_figura(m).split("\n"))
    md = re.sub(r"^([ \t]*)FIGURABLOQUE(\d+)FIN", poner_figura_sangrada, md, flags=re.M)
    md = re.sub(r"FIGREF(.+?)FIN", lambda m: "@fig-" + m.group(1), md)
    # ecuaciones con etiqueta
    md = re.sub(r"(\$\$.*?\$\$)\s*\n*\s*EQLABEL(.+?)EQFIN", lambda m: f"{m.group(1)} {{#eq-{m.group(2).replace(':', '-')}}}",
                md, flags=re.S)
    md = re.sub(r"EQREF(.+?)EQFIN", lambda m: "@eq-" + m.group(1).replace(":", "-"), md)
    # PDF enlazado como archivo → figura
    md = re.sub(r"\[file:(figuras/[^\]]+?)\.pdf\]\(\1\.pdf\)", r"![](\1)", md)
    # figuras sin extensión
    md = re.sub(r"!\[([^\]]*)\]\((figuras/[^)\s]+?)\.pdf\)", r"![\1](\2)", md)
    # títulos: el primero pasa al YAML; las secciones quedan con ## como nivel superior
    titulo = None
    if quitar_primer_titulo:
        m = re.search(r"^#+ (.+)$", md, flags=re.M)
        if m:
            titulo = m.group(1).strip()
            md = md[:m.start()] + md[m.end():]
    md = re.sub(r"^#+ Footnotes\s*$\n?", "", md, flags=re.M)
    trozos = re.split(r"(^```.*?^```[ \t]*$)", md, flags=re.M | re.S)   # no tocar bloques de código
    niveles = [len(x) for k, t in enumerate(trozos) if k % 2 == 0 for x in re.findall(r"^(#+) ", t, flags=re.M)]
    if niveles:
        delta = min(niveles) - 2
        for k in range(0, len(trozos), 2):
            trozos[k] = re.sub(r"^(#+) ", lambda m: "#" * max(1, len(m.group(1)) - delta) + " ", trozos[k], flags=re.M)
        md = "".join(trozos)
    # ids de figuras (latex): {#x} → {#fig-x}, sin repetir
    vistos = set()
    def id_fig(m):
        base = m.group(1); nuevo = "fig-" + base; n = 2
        while nuevo in vistos:
            nuevo = f"fig-{base}-{n}"; n += 1
        vistos.add(nuevo)
        return f"){{#{nuevo}}}"
    md = re.sub(r"\)\{#(?!fig-|eq-)([^}\s]+)\}", id_fig, md)
    # divs de pandoc: ::: apartado → ::: {.apartado}, con su título si lo tenía
    md = re.sub(r"^(:::+) (\w+)\s*\n+DIVTITULO(.+?)DIVFIN\s*\n", lambda m: f'{m.group(1)} {{.{m.group(2)} titulo="{m.group(3)}"}}\n', md, flags=re.M)
    md = re.sub(r"^(:::+) (\w+)\s*$", r"\1 {.\2}", md, flags=re.M)
    # \underline{\x} escrito fuera de matemática en el org
    md = re.sub(r"\[`(\\[A-Za-z]+)`\{=latex\}\]\{\.underline\}", r"$\\underline{\1}$", md)
    # $ x $ con espacios no es matemática para pandoc: $x$ (se recorren los pares en orden)
    def recortar(linea):
        if linea.startswith("$$") or "$$" in linea:
            return linea
        partes = re.split(r"(?<!\\)\$", linea)
        if len(partes) % 2 == 0:
            return linea
        for k in range(1, len(partes), 2):
            partes[k] = partes[k].strip()
        return "$".join(partes)
    md = "\n".join(recortar(l) for l in md.split("\n"))
    # anchos explícitos de multlined (MathJax no conoce \textwidth)
    md = re.sub(r"(\\begin\{multlined\}(?:\[[tcb]\])?)\[[0-9.]*\\textwidth\]", r"\1", md)
    md = re.sub(r"\$\$\s+\{#eq-", "$$ {#eq-", md)
    # restos de pandoc: ids automáticos de títulos, separadores de listas, comillas escapadas
    md = re.sub(r"^(#+ .*?) \{#[^ }]+((?: \.unnumbered)?)\}\s*$", lambda m: m.group(1) + (" {.unnumbered}" if m.group(2) else ""), md, flags=re.M)
    md = re.sub(r"```\{=html\}\n<!-- -->\n```\n?", "", md)
    md = md.replace('\\"', '"')
    # títulos sin punto final
    md = re.sub(r"^(#+ .+?)\.\s*$", r"\1", md, flags=re.M)
    # sin renglones en blanco dentro de una ecuación (cortan la matemática)
    md = re.sub(r"\$\$.+?\$\$", lambda m: re.sub(r"\n[ \t]*\n+", "\n", m.group(0)).replace("\\hfill", ""), md, flags=re.S)
    # por párrafo, respetando la sangría (listas anidadas): ecuaciones en sus propias líneas
    # y una oración por línea
    md = "\n\n".join(arreglar_parrafo(p) for p in md.split("\n\n"))
    md = re.sub(r"\n{3,}", "\n\n", md).strip() + "\n"
    return md, titulo


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("org"); ap.add_argument("salida")
    ap.add_argument("--imagenes", help="carpeta raíz del repo viejo (de donde salen img/, imgs/, diag/)")
    ap.add_argument("--figuras", help="carpeta figuras/ del apunte nuevo, a donde se copian")
    ap.add_argument("--conservar-titulos", action="store_true", help="no usar el primer título como título del apunte")
    ap.add_argument("--de", default="org", choices=["org", "markdown", "latex"], help="formato de la fuente")
    ap.add_argument("--solo-noexport", action="store_true",
                    help="convierte solo los subárboles :noexport: (para guardarlos aparte)")
    a = ap.parse_args()
    org = Path(a.org).read_text(encoding="utf-8")
    if a.solo_noexport:
        bloques = re.findall(r"^\* (.+?) +:noexport:\s*\n(.*?)(?=^\* |\Z)", org, flags=re.M | re.S)
        org = "\n".join(f"* {t}\n{c}" for t, c in bloques if t.strip().lower() != "footnotes")
    if a.de == "org":
        entrada = preprocesar(org)
    elif a.de == "latex":
        entrada = preprocesar_latex(org)
        mt = re.search(r"\\title\{((?:[^{}]|\{[^{}]*\})*)\}", org)
        if mt:
            t = re.sub(r"\\thanks\{[^}]*\}", "", mt.group(1)).replace("\\\\", " ")
            entrada = "\\section{" + " ".join(t.split()) + "}\n" + entrada
    else:
        entrada = org.replace("\\mathds", "\\mathbb")
    md, titulo = postprocesar(pandoc(entrada, a.de), quitar_primer_titulo=not (a.solo_noexport or a.conservar_titulos))
    Path(a.salida).write_text(md, encoding="utf-8")
    print(f"{a.salida}: {len(md.split())} palabras; título: {titulo}")
    if a.imagenes:
        # figuras sin extensión: se busca el archivo; las raster llevan extensión, las PDF no
        def resolver(m):
            nombre = m.group(1)
            for ext in (".pdf", ".png", ".jpg", ".jpeg", ".svg"):
                if (Path(a.imagenes) / (nombre + ext)).exists():
                    return f"](figuras/{nombre}{'' if ext == '.pdf' else ext})"
            AVISOS.append(f"no encuentro la figura {nombre}")
            return m.group(0)
        md = re.sub(r"\]\(figuras/([^)./\s]+)\)", resolver, md)
        Path(a.salida).write_text(md, encoding="utf-8")
        refs = re.findall(r"figuras/([^)\s]+)", md)
        refs = [r if "." in r else r + ".pdf" for r in refs]
        org = org + "\n" + "\n".join(refs)
    if a.imagenes and a.figuras:
        import shutil
        usadas = set(re.findall(r"(?:img|imgs|diag)/[^\]\s)]+", org))
        if a.de != "org":   # en markdown y latex: cualquier imagen referenciada
            usadas |= set(re.findall(r"(?:includegraphics(?:\[[^\]]*\])?\{|\]\(|\n)([^})\s\n]+\.(?:png|jpg|jpeg|pdf|svg))", org))
            usadas = {u for u in usadas if (Path(a.imagenes) / u).exists()}
        Path(a.figuras).mkdir(parents=True, exist_ok=True)
        for u in sorted(usadas):
            src = Path(a.imagenes) / u
            pdftex = src.with_suffix(".pdf_tex")
            if src.suffix == ".pdf" and pdftex.exists():
                compilar_pdf_tex(pdftex, Path(a.figuras) / src.name)
                continue
            if src.exists():
                shutil.copy2(src, Path(a.figuras) / src.name)
            else:
                AVISOS.append(f"no está la imagen {u}")
        print(f"figuras copiadas: {len(usadas)}")
    for x in AVISOS:
        print("AVISO:", x)


if __name__ == "__main__":
    main()
