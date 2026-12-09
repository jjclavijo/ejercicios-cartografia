# Convenciones del repo (para agentes y colaboradores)

- Un ejercicio por carpeta: `ejercicios/<tipo>/<cursada>-<nombre>/index.qmd`, con `<tipo>` = `tps`, `examenes`, `guias`, `tutoriales`, `actividades` o `ejemplos`.
  Si no se sabe la cursada, la carpeta va sin el prefijo y `cursadas: []`.
  Los ejemplos de clase (`ejemplos`) están en la tabla de la portada y además tienen su página.
- Si el autor no es el docente a cargo (p. ej. un ayudante), va en `author:`.
  Si el mismo ejercicio se usó en varias cursadas va una sola vez, con todas en `cursadas:`.
- Encabezado: `title`, `tipo`, `cursadas`, `categories` (temas, para filtrar), `fuentes` (rutas en el repo privado `cartografia-material`), y `resources: [archivos/*]` si hay adjuntos.
- Una oración por línea. Párrafo nuevo = línea en blanco.
- Nada de estilo en los `.qmd`: solo bloques semánticos (`.nota`, `.ejemplo`, `.destacado`, `.pendiente`, `.correccion`, `.agregado`, `.resolucion`, con `titulo="..."` opcional). El aspecto va en `estilos/`.
- Las resoluciones van siempre en `::: {.resolucion}`: el perfil `enunciado` las saca del PDF.
- No se cambia el contenido técnico al migrar: un error del original se corrige y se deja anotado en un bloque `.correccion`; lo propio de la migración va en `.nota titulo="de la migración"`.
- Figuras en `figuras/`: vectoriales sin extensión (el PDF usa `x.pdf`, la web `x.svg`); raster con extensión.
- Adjuntos (planillas, notebooks, proyectos de QGIS, PDF originales) en `archivos/`. Los datos pesados (shp, tif, gml…) no van al repo: se publican aparte y se listan en `datos:`.
- Macros de LaTeX: en `_macros.qmd` (web) y `estilos/a5.tex` (PDF), siempre en los dos.
- Material de terceros (cartas, mapas, textos de otros autores): se cita y se enlaza; no se copia.
- Nunca datos de alumnos: ni nombres, ni padrones, ni notas, ni entregas. Ojo con los nombres de archivo (p. ej. enunciados personalizados con apellido).
- La migración se arma con `herramientas/migrar.py` y `herramientas/migracion.yml`; una vez revisado a mano, un `index.qmd` no se vuelve a generar.
- Antes de un PR: `python3 herramientas/limpiar_metadatos.py` (autores en los metadatos de los adjuntos de Office), y `quarto render`, `quarto render --profile a5` y `quarto render --profile enunciado,a5` sin errores.
