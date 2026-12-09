-- Bloques semánticos, independientes del formato de salida.
--
--   ::: {.definicion}          ::: {.nota titulo="sobre la notación"}
--   Texto...                   Texto...
--   :::                        :::
--
-- Clases: definicion, nota, ejemplo, ejercicio, apartado, destacado,
--         agregado (texto agregado al armar el apunte, a revisar), pendiente (falta escribirlo),
--         correccion (posible error en el original),
--         resolucion (resolución del docente: en la web se despliega con un clic; en el PDF
--         se omite si el documento tiene `resoluciones: false`, como en el perfil a5-enunciado).
-- Spans: [texto]{.fuente} (de dónde sale; va al margen derecho), [texto]{.aclaracion} (entre corchetes),
--        [palabra]{.dudoso} (lleva [?]).
-- PDF: entorno tcolorbox bloque<clase> (estilos/a5.tex). HTML: div con clase "bloque <clase>" y un título.

local TITULOS = {
  definicion = "Definición", nota = "Nota", ejemplo = "Ejemplo",
  ejercicio = "Ejercicio", apartado = "Apartado", destacado = "",
  agregado = "Agregado — no es texto del docente, a revisar",
  pendiente = "Pendiente — se completa más adelante",
  correccion = "Posible error en el original — revisar",
  resolucion = "Resolución",
}

local MOSTRAR_RESOLUCIONES = true

local function clase_bloque(div)
  for _, c in ipairs(div.classes) do
    if TITULOS[c] then return c end
  end
end

function Div(div)
  local c = clase_bloque(div)
  if not c then return nil end
  local titulo = div.attributes["titulo"]
  if c == "resolucion" then
    if not MOSTRAR_RESOLUCIONES then return {} end
    if FORMAT:match("html") then
      local texto = TITULOS[c] .. (titulo and (": " .. titulo) or "")
      local r = { pandoc.RawBlock("html", '<details class="bloque resolucion"><summary>' .. texto .. '</summary>') }
      for _, b in ipairs(div.content) do table.insert(r, b) end
      table.insert(r, pandoc.RawBlock("html", "</details>"))
      return r
    end
  end
  if FORMAT:match("latex") then
    local opt = titulo and ("[: " .. titulo .. "]") or ""
    local bloques = { pandoc.RawBlock("latex", "\\begin{bloque" .. c .. "}" .. opt) }
    for _, b in ipairs(div.content) do table.insert(bloques, b) end
    table.insert(bloques, pandoc.RawBlock("latex", "\\end{bloque" .. c .. "}"))
    return bloques
  elseif FORMAT:match("html") then
    local base = TITULOS[c]
    local texto = (base ~= "" and base or "") .. (titulo and ((base ~= "" and ": " or "") .. titulo) or "")
    if texto ~= "" then
      local cab = pandoc.Div({ pandoc.Plain({ pandoc.Str(texto) }) }, { class = "bloque-titulo" })
      table.insert(div.content, 1, cab)
    end
    div.classes:insert("bloque")
    div.attributes["titulo"] = nil
    return div
  end
end

local function tiene(span, clase)
  for _, c in ipairs(span.classes) do if c == clase then return true end end
  return false
end

function Span(span)
  local latex = FORMAT:match("latex")
  if tiene(span, "fuente") then
    if latex then
      local r = { pandoc.RawInline("latex", "\\fuente{") }
      for _, x in ipairs(span.content) do table.insert(r, x) end
      table.insert(r, pandoc.RawInline("latex", "}"))
      return r
    end
    span.classes:insert("fuente-html"); return span
  elseif tiene(span, "aclaracion") then
    local r = { pandoc.Str("[") }
    for _, x in ipairs(span.content) do table.insert(r, x) end
    table.insert(r, pandoc.Str("]"))
    if latex then
      table.insert(r, 1, pandoc.RawInline("latex", "{\\sffamily\\small"))
      table.insert(r, pandoc.RawInline("latex", "}"))
      return r
    end
    return pandoc.Span(r, { class = "aclaracion" })
  elseif tiene(span, "dudoso") then
    local r = {}
    for _, x in ipairs(span.content) do table.insert(r, x) end
    table.insert(r, pandoc.Superscript({ pandoc.Str("[?]") }))
    return r
  end
end

local function leer_meta(meta)
  if meta.resoluciones ~= nil and pandoc.utils.stringify(meta.resoluciones) == "false" then
    MOSTRAR_RESOLUCIONES = false
  end
end

return { { Meta = leer_meta }, { Div = Div, Span = Span } }
