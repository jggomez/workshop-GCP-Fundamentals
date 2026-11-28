---
name: "Asistente del Curso de Google Cloud"
version: "1.0.0"
colors:
  primary: "#2F6BFF"
  primary_2: "#7B4DFF"
  primary_hover: "#2559E0"
  background: "#F3F5FB"
  background_glow: "#E8EDFB"
  surface: "#FFFFFF"
  text: "#1B1F2A"
  text_muted: "#5D6475"
  border: "#E1E5EF"
  chip: "#EEF2FF"
  chip_text: "#2A3FA8"
  code: "#F1F3F8"
  error: "#D93036"
  dark_background: "#0C1020"
  dark_surface: "#161C33"
  dark_text: "#E7EAF3"
  dark_text_muted: "#9AA3BA"
  dark_border: "#262E4D"
  dark_chip: "#1F2850"
  dark_chip_text: "#B9C8FF"
typography:
  font_sans: "Segoe UI, system-ui, -apple-system, Roboto, sans-serif"
  font_mono: "ui-monospace, Menlo, monospace"
  scale:
    h1: "1.15rem/1.3"
    h2: "1.35rem/1.3"
    body: "1rem/1.55"
    small: "0.88rem/1.4"
    caption: "0.78rem/1.3"
rounded:
  sm: "6px"
  md: "12px"
  lg: "18px"
  xl: "20px"
  full: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
components:
  gradient_brand:
    background: "linear-gradient(135deg, {colors.primary}, {colors.primary_2})"
  button_primary:
    background: "{components.gradient_brand.background}"
    color: "#FFFFFF"
    radius: "{rounded.md}"
    min_height: "46px"
  input_bar:
    background: "{colors.surface}"
    border: "1px solid {colors.border}"
    focus_border: "1px solid {colors.primary}"
    radius: "{rounded.lg}"
  bubble_user:
    background: "{components.gradient_brand.background}"
    color: "#FFFFFF"
    radius: "{rounded.lg} {rounded.lg} {rounded.sm} {rounded.lg}"
  bubble_assistant:
    background: "{colors.surface}"
    border: "1px solid {colors.border}"
    radius: "{rounded.lg} {rounded.lg} {rounded.lg} {rounded.sm}"
  source_chip:
    background: "{colors.chip}"
    color: "{colors.chip_text}"
    radius: "{rounded.full}"
  welcome_card:
    background: "{colors.surface}"
    border: "1px solid {colors.border}"
    radius: "{rounded.xl}"
---

# DESIGN.md — Asistente del Curso de Google Cloud

## Overview
Un chat moderno, claro y amable para estudiantes: **una sola pantalla** con encabezado, conversación y una barra de pregunta fija abajo. Transmite confianza (cada respuesta muestra sus fuentes) y rapidez (indicador de "escribiendo"). Todo en español. HTML, CSS y JavaScript en **un solo archivo**, sin frameworks de frontend ni librerías externas.

## Colors
Fondo con un brillo radial suave (`{colors.background_glow}` arriba, `{colors.background}` abajo). La identidad es el degradado azul-violeta (`{components.gradient_brand}`): se usa en el logo, el botón de enviar y las burbujas del estudiante. Las superficies son blancas con borde fino. **Modo oscuro** automático con `prefers-color-scheme: dark`, cambiando a los tokens `dark_*`. Contraste WCAG AA (≥ 4.5:1) en todo el texto.

## Typography
`font_sans` del sistema (sin descargar fuentes). Título del encabezado `h1`; título de bienvenida `h2`; respuestas en `body` con interlineado amplio (1.55) para leer cómodo; etiquetas de fuentes y tiempos en `caption`. Código en línea con `font_mono` sobre `{colors.code}`.

## Layout
Columna central de **máximo 820px**, con márgenes de `{spacing.md}` en móvil. Estructura vertical: encabezado (logo + título + subtítulo) → área de conversación con scroll propio → pie fijo con la barra de pregunta y una nota corta. Sin scroll horizontal en ningún ancho (375, 768, 1280 y 1920 px). En pantallas < 520px el botón muestra solo el ícono de flecha.

## Elevation & Depth
Sombra suave (`0 8px 30px rgba(28,44,92,.08)`) en la tarjeta de bienvenida, la burbuja del asistente y la barra de pregunta. Las burbujas del estudiante y el botón tienen una sombra tenue del color del degradado. Nada de bordes gruesos.

## Shapes
Esquinas redondeadas generosas: burbujas `{rounded.lg}` con la esquina del lado del emisor más cerrada (`{rounded.sm}`), tarjeta de bienvenida `{rounded.xl}`, botones e input `{rounded.md}`, etiquetas de fuentes `{rounded.full}` (píldoras). Logo y avatar: cuadrado redondeado con un ícono de nube en SVG en línea.

## Components
- **Encabezado**: logo (degradado + nube SVG), título "Asistente del Curso de Google Cloud" y subtítulo "14 módulos · respuestas con fuentes · solo con el material del curso".
- **Bienvenida** (estado vacío): tarjeta con "¿Qué quieres repasar hoy?", una frase de ayuda y **3 preguntas de ejemplo** como tarjetas clicables con emoji (🌎 región vs. zona, 🚀 Cloud Run vs. GKE, 💰 evitar cobros). Al hacer clic se envía la pregunta. Desaparece con la primera pregunta.
- **Burbuja del estudiante**: a la derecha, `bubble_user`.
- **Burbuja del asistente**: a la izquierda, con avatar; la respuesta se muestra con **viñetas como lista** y negritas, cursivas y código interpretados (nunca asteriscos visibles). La línea final de citas `[Módulo ...]` no se repite, porque las fuentes van como **píldoras** (`source_chip`: "**Módulo 05** · título de la sección") seguidas del tiempo ("3.2 s").
- **Estados**: *cargando* (tres puntos animados + "Buscando en el material...", botón deshabilitado); *sin información* (texto en gris e itálica, sin fuentes); *error* (borde `{colors.error}` y mensaje en español); *validación* ("Escribe tu pregunta (entre 3 y 500 caracteres).").
- **Barra de pregunta**: input sin borde dentro de `input_bar` + `button_primary` "Preguntar" con flecha. Debajo, la nota "Las respuestas las genera IA a partir del material del curso: verifica en el módulo citado."

## Do's and Don'ts
- **Do**: usar los tokens, animaciones sutiles (aparecer, puntos) que se desactiven con `prefers-reduced-motion`, foco visible en el input, objetivos táctiles ≥ 44px, y desplazar al último mensaje.
- **Do**: construir el contenido con `textContent` y `createElement` (la respuesta viene de un modelo de IA: **nunca** `innerHTML` con ese texto).
- **Don't**: usar logos o marcas de Google, fuentes o scripts externos, frameworks de frontend, ni guardar la conversación (se ve mientras la página está abierta).
