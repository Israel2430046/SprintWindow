"""Genera el reporte final en PDF (reportlab)."""
import sys
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

OUT = sys.argv[1]
import os
import matplotlib
WIN = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
MPL = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")  # DejaVu viene con matplotlib en cualquier SO
FONTS = {"UI": ("segoeui.ttf", "DejaVuSans.ttf"), "UI-B": ("segoeuib.ttf", "DejaVuSans-Bold.ttf"),
         "UI-I": ("segoeuii.ttf", "DejaVuSans-Oblique.ttf"), "Mono": ("consola.ttf", "DejaVuSansMono.ttf")}
use_win = all(os.path.exists(os.path.join(WIN, w)) for w, _ in FONTS.values())
for name, (w, d) in FONTS.items():
    pdfmetrics.registerFont(TTFont(name, os.path.join(WIN, w) if use_win else os.path.join(MPL, d)))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("UI", normal="UI", bold="UI-B", italic="UI-I", boldItalic="UI-B")

from reportlab.lib.enums import TA_JUSTIFY
from reportlab.platypus import CondPageBreak, HRFlowable
from reportlab.platypus.tableofcontents import TableOfContents

DOCTOR = "--doctor" in sys.argv  # versión para el profesor: identifica la rama comparada
UNI = "Universidad Politécnica de Victoria"
CARRERA = "Ingeniería en Tecnologías de la Información e Innovación Digital"
MATERIA = "Fundamentos de Inteligencia Artificial"
PROFESOR = "Dr. Said Polanco Martagón"
INTEGRANTES = ["Israel Eliseo Cisneros Salas", "Jesús Juárez Ramírez", "Barbie Viridiana Lumbreras Olvera",
               "José Emiliano Puga Saucedo", "Osvaldo Fabián Ramiro Balboa"]  # orden por primer apellido
FECHA = "Ciudad Victoria, Tamaulipas, 1 de diciembre de 2026"
COMPARADA = ("rama <b>algoritmo-genetico</b> (versión alternativa, solo AG, commit 4b30501)" if DOCTOR
             else "versión alternativa del equipo (solo AG)")

INK, MUTED, BLUE, ORANGE, LINE, TINT = (colors.HexColor(c) for c in
                                         ("#1b1b1a", "#52514e", "#2a78d6", "#eb6834", "#d9d8d2", "#f3f2ee"))
NAVY = colors.HexColor("#1d3557")
base = dict(fontName="UI", textColor=INK)
H1 = ParagraphStyle("h1", keepWithNext=1, fontSize=15, leading=19, spaceBefore=16, spaceAfter=3, fontName="UI-B", textColor=NAVY)
H2 = ParagraphStyle("h2", keepWithNext=1, fontSize=11.5, leading=15, spaceBefore=10, spaceAfter=4, fontName="UI-B", textColor=NAVY)
P = ParagraphStyle("p", fontSize=9.8, leading=14, spaceAfter=6, alignment=TA_JUSTIFY, **base)
PL = ParagraphStyle("pl", parent=P, alignment=TA_LEFT)  # párrafos con rutas largas
SM = ParagraphStyle("sm", fontSize=8.4, leading=11, textColor=MUTED, fontName="UI")
LI = ParagraphStyle("li", parent=P, leftIndent=14, bulletIndent=3, spaceAfter=3, bulletFontName="UI")
CELL = ParagraphStyle("cell", fontSize=8.4, leading=10.8, **base)
CELLB = ParagraphStyle("cellb", parent=CELL, fontName="UI-B", textColor=colors.white)
CELLK = ParagraphStyle("cellk", parent=CELL, fontName="UI-B")
CODE = ParagraphStyle("code", fontName="Mono", fontSize=8.2, leading=10.6, textColor=INK, backColor=TINT,
                      borderPadding=5, spaceBefore=3, spaceAfter=8, leftIndent=4)
CAP = ParagraphStyle("cap", parent=SM, alignment=TA_CENTER, spaceBefore=3, spaceAfter=12)
TCAP = ParagraphStyle("tcap", parent=SM, fontName="UI-B", textColor=NAVY, keepWithNext=1, spaceBefore=4, spaceAfter=3)
REF = ParagraphStyle("ref", parent=P, fontSize=9, leading=12.5, leftIndent=18, firstLineIndent=-18, alignment=TA_LEFT)

story = []
p = lambda t, s=P: story.append(Paragraph(t, s))
NT = [0]


def h1(t, need=4):
    story.append(CondPageBreak(need * cm))  # evita títulos huérfanos al pie
    num, _, rest = t.partition(" ")
    story.append(Paragraph(f'<font color="#2a78d6">{num}</font>&nbsp;&nbsp;{rest}' if num[0].isdigit() else t, H1))
    hr = HRFlowable(width="100%", thickness=0.8, color=NAVY, spaceBefore=0, spaceAfter=8)
    hr.keepWithNext = 1
    story.append(hr)


h2 = lambda t: story.append(Paragraph(t, H2))


def bullets(items):
    for t in items:
        story.append(Paragraph(t, LI, bulletText="•"))
    story.append(Spacer(1, 3))


def table(rows, widths, head=True, hl=None, cap=None):
    if cap:
        NT[0] += 1
        story.append(Paragraph(f"Tabla {NT[0]}. {cap}", TCAP))
    data = [[Paragraph(str(c), (CELLB if i == 0 else CELL) if head else (CELLK if j == 0 else CELL))
             for j, c in enumerate(r)] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if head else 0, hAlign="LEFT")
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
             ("BOX", (0, 0), (-1, -1), 0.6, NAVY),
             ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
             ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]
    if head:
        style += [("BACKGROUND", (0, 0), (-1, 0), NAVY)]
        style += [("BACKGROUND", (0, r), (-1, r), TINT) for r in range(2, len(rows), 2)]
    for r in hl or []:
        style.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#eef4fc")))
    t.setStyle(TableStyle(style))
    story.append(t)
    story.append(Spacer(1, 10))


def tablec(cap, rows, widths, **kw):
    table(rows, widths, cap=cap, **kw)


def fig(path, w_cm, caption):
    from PIL import Image as PI
    iw, ih = PI.open(path).size
    story.append(KeepTogether([Image(path, width=w_cm * cm, height=w_cm * cm * ih / iw), Paragraph(caption, CAP)]))


# ------------------------------------------------------------------ portada
C = lambda size, lead, font="UI", color=INK, after=0: ParagraphStyle(
    f"c{size}{font}", fontSize=size, leading=lead, fontName=font, textColor=color, alignment=TA_CENTER, spaceAfter=after)
story += [Spacer(1, 1.2 * cm),
          Paragraph(UNI.upper(), C(15, 19, "UI-B", NAVY, 4)),
          Paragraph(CARRERA, C(11, 14, "UI", MUTED, 22)),
          HRFlowable(width="60%", thickness=1.2, color=BLUE, spaceAfter=2.2 * cm),
          Paragraph("Reporte técnico final", C(12, 15, "UI", MUTED, 8)),
          Paragraph("SprintWindow: optimizador de corte<br/>de láminas de PVC (Nesting 2D)", C(23, 29, "UI-B", INK, 10)),
          Paragraph("Diseño, implementación, pruebas y comparación de versiones", C(12, 15, "UI-I", INK, 2.2 * cm)),
          Paragraph("Integrantes", C(10, 13, "UI-B", NAVY, 5))]
story += [Paragraph(n, C(10.5, 15)) for n in INTEGRANTES]
story += [Spacer(1, 1.2 * cm),
          Paragraph("Materia", C(10, 13, "UI-B", NAVY, 3)), Paragraph(MATERIA, C(10.5, 14, after=12)),
          Paragraph("Profesor", C(10, 13, "UI-B", NAVY, 3)), Paragraph(PROFESOR, C(10.5, 14, after=2 * cm)),
          Paragraph(FECHA, C(10, 13, "UI", MUTED))]
story.append(PageBreak())

# ------------------------------------------------------------------ índice
story.append(Paragraph("Índice", ParagraphStyle("idx", parent=H1, spaceAfter=10)))
toc = TableOfContents(dotsMinLevel=0)
toc.levelStyles = [ParagraphStyle("toc1", fontName="UI-B", fontSize=10, leading=15, textColor=INK, spaceBefore=3),
                   ParagraphStyle("toc2", fontName="UI", fontSize=9.4, leading=13, leftIndent=18, textColor=MUTED)]
story.append(toc)
story.append(PageBreak())

# ------------------------------------------------------------------ 1
h1("1. Resumen")
p("SprintWindow corta láminas de PVC de tamaños distintos en las piezas que forman cada persiana. El sistema "
  "recibe el inventario y la cola de órdenes, calcula cómo acomodar las piezas para desperdiciar lo menos posible "
  "y entrega un plano PNG por hoja para el operario. El núcleo es un algoritmo genético, como pide la ERS, "
  "combinado con búsqueda local (algoritmo memético).")
p("Existen dos versiones del optimizador desarrolladas en paralelo. Se compararon con los mismos 40 casos, las "
  "mismas semillas y el mismo límite de 25 s, y cada hoja producida se revisó con los validadores de ambas. "
  "<b>Se elige la rama memetico-merma</b> por los resultados de la Tabla 1.")
tablec("Indicadores principales de ambas versiones.", [["Indicador (18 pedidos realistas, guillotina)", "memetico-merma", "Alternativa"],
       ["Lámina consumida", "<b>970 m²</b>", "1 155 m² (+19 %)"],
       ["Aprovechamiento global", "<b>82.3 %</b>", "69.2 %"],
       ["Distancia a la cota teórica (6 casos con cota)", "<b>+3.4 %</b>", "+21.7 %"],
       ["Casos con solución perfecta conocida: corridas que la encuentran", "<b>21 de 54</b>", "0 de 54"],
       ["Corridas que usan más material que el método simple FIFO", "<b>0 de 200</b>", "48 de 200"],
       ["Corridas en que la versión usa menos material que la otra", "<b>187 de 200</b>", "0 de 200"],
       ["Hojas inválidas según ambos validadores", "0", "0"],
       ["Tiempo medio por corrida", "25 s", "<b>18 s</b>"]], [8.6, 3.6, 3.6])
p("La merma de 0 % solo es alcanzable con kerf y refilado en 0 y medidas que llenen la hoja. En ese escenario "
  "el sistema la encontró en todas las pruebas manuales y en 15 de 36 corridas de casos perfectos, y al lograrla se "
  "detiene porque demuestra que no puede mejorar. Con kerf de 3 mm y refilado de 10 mm el mínimo físico es la pérdida de "
  "la sierra y del borde (≈ 4 % o más), y el sistema la alcanza cuando las medidas lo permiten.")

# ------------------------------------------------------------------ 2
table([["Documento base", "Especificación de Requerimientos de Software (ERS) v1.0, SprintWindow"],
       ["Versión elegida", "rama <b>memetico-merma</b> (commit 58f6716)"],
       ["Versión comparada", COMPARADA]], [4, 12], head=False)

h1("2. El problema")
p("La ERS define un <i>Problema de Corte Bidimensional con Inventario Heterogéneo</i> (2D Heterogeneous Bin "
  "Packing / Cutting Stock). Es NP-difícil [7]: el número de acomodos crece de forma combinatoria y no existe un método "
  "exacto que resuelva 200 piezas en los 30 s que exige RNF-01. Por eso se usa una metaheurística.")
tablec("Reglas de negocio de la ERS y cómo las cumple el sistema.", [["Regla", "Tipo", "Cómo se cumple"],
       ["RN-01 Homogeneidad de material", "Dura", "Cada (color, textura, espesor) es un subproblema independiente."],
       ["RN-02 Rotación por textura", "Dura", "Con veta direccional ninguna pieza se rota y el validador lo verifica."],
       ["RN-03 Kerf", "Dura", "Separación de un kerf entre piezas y respecto al refilado en los 4 bordes."],
       ["RN-04 Cola FIFO / prioridad", "Blanda", "Término w<sub>2</sub>·Σ P<sub>i</sub>·ΔT<sub>i</sub> con ventana de tolerancia."],
       ["RN-05 Guillotina o libre", "Configurable", "Dos empacadores y validación recursiva de guillotina."],
       ["RN-06 Retazos", "Informativa", "Sobrantes ≥ 300 × 150 mm se marcan como retazo recuperable."]],
      [4.2, 2.2, 9.4])
p("La ERS no exige un reporte final. Su sección 6 define la aceptación con un piloto de 2 semanas en planta "
  "(reducción de merma de 12-18 %, cero defectos de especificación, adherencia > 95 % a la cola y aprobación de "
  "los planos). Ese piloto queda fuera de este reporte.")

# ------------------------------------------------------------------ 3
h1("3. Arquitectura")
p("Arquitectura desacoplada, como recomienda RNF-05: interfaz web en <b>Vue 3</b> y servidor en Python (FastAPI) "
  "que expone una API REST. <b>La aplicación no requiere internet para operar: Vue va incluido dentro del proyecto "
  "y los datos se guardan en SQLite, en un archivo local.</b> Solo la instalación inicial de dependencias de Python "
  "(<font face='Mono'>pip install</font>) necesita conexión.")

h2("3.1 Vue 3: la interfaz de usuario")
p("<b>Qué es.</b> Vue es un framework de JavaScript para construir interfaces web reactivas [10]: la pantalla se "
  "describe como una plantilla HTML ligada a datos, y cuando los datos cambian (por ejemplo, el avance de una "
  "corrida o una orden nueva en la cola) Vue actualiza solo la parte de la página afectada, sin recargarla.")
p("<b>Cómo se integró.</b> Se usa la versión <b>3.4.38</b> en su compilación global "
  "(<font face='Mono'>frontend/vendor/vue.global.prod.js</font>), cargada desde <font face='Mono'>index.html</font> "
  "con una etiqueta <font face='Mono'>&lt;script&gt;</font>. El archivo está <b>dentro del repositorio</b>, no se "
  "descarga de un CDN, y no hay paso de compilación (sin Node.js ni npm). El mismo servidor FastAPI entrega la "
  "interfaz como archivos estáticos.", PL)
p("<b>Por qué se eligió.</b>")
bullets(["<b>Funciona sin conexión:</b> en el taller no se puede depender de internet. Al ir incluido, la interfaz "
         "abre igual en una red local aislada.",
         "<b>Sin herramientas extra:</b> no requiere Node.js ni compilar, basta con Python para correr todo el sistema.",
         "<b>Reactividad:</b> la cola de órdenes, el inventario y el avance del algoritmo se actualizan solos al "
         "cambiar los datos, sin escribir código de manipulación del DOM.",
         "<b>Ligero:</b> toda la interfaz cabe en dos archivos (<font face='Mono'>index.html</font> y "
         "<font face='Mono'>app.js</font>, unas 650 líneas en total)."])

h2("3.2 SQLite: la persistencia de datos")
p("<b>Qué es.</b> SQLite es un motor de base de datos SQL que <b>no necesita servidor</b>: toda la base vive en un "
  "único archivo y se accede como una biblioteca [11]. Python lo trae en su biblioteca estándar "
  "(módulo <font face='Mono'>sqlite3</font>), así que no hay nada que instalar.")
p("<b>Cómo se integró.</b> El módulo <font face='Mono'>backend/app/db.py</font> crea al arrancar cuatro tablas "
  "(<b>lotes</b>, <b>órdenes</b>, <b>configuración</b> y <b>corridas</b>) en el archivo "
  "<font face='Mono'>data/sprintwindow.db</font>. Un candado (<font face='Mono'>threading.RLock</font>) serializa "
  "los accesos, porque las corridas del algoritmo se ejecutan en segundo plano mientras la API sigue respondiendo. "
  "La carpeta de datos se puede cambiar con la variable de entorno <font face='Mono'>NESTING_DATA_DIR</font>.", PL)
p("<b>Por qué se eligió.</b>")
bullets(["<b>Cero administración:</b> no hay que instalar, configurar ni mantener un servidor de base de datos "
         "(como MySQL o PostgreSQL) en la computadora del taller.",
         "<b>Respaldo trivial:</b> copiar el archivo <font face='Mono'>.db</font> es respaldar todo el sistema.",
         "<b>Transacciones:</b> al confirmar un plan, el descuento de hojas y el alta de retazos se guardan juntos "
         "o no se guardan, así el inventario no queda a medias.",
         "<b>Suficiente para la escala:</b> es un proyecto universitario para un solo taller con un usuario a la vez, "
         "con pocas decenas de lotes y órdenes, algo que SQLite maneja sin problema."])
h2("3.3 Módulos del sistema")
tablec("Capas y módulos del sistema.", [["Capa", "Archivo(s)", "Responsabilidad"],
       ["Interfaz", "frontend/index.html, app.js", "Inventario, cola de órdenes, configuración, planeación y corridas."],
       ["API", "backend/app/main.py", "29 rutas de API, corridas en segundo plano con avance y cancelación."],
       ["Persistencia", "backend/app/db.py", "SQLite: lotes, órdenes, configuración y corridas."],
       ["Despiece", "backend/app/despiece.py", "Convierte cada persiana en piezas con holguras (RF-06)."],
       ["Importación", "backend/app/importer.py", "CSV/XLSX con validación todo o nada (RF-02)."],
       ["Planos", "backend/app/render.py", "PNG A4 a 300 ppp y ZIP con lista de corte (RF-11, RF-12)."],
       ["Orquestador", "engine/optimizer.py", "Partición por material, métricas y comparación con FIFO (RF-07, RF-10)."],
       ["Algoritmo", "engine/ga.py, decoder.py", "AG, búsqueda local, decodificador y función de aptitud."],
       ["Empacadores", "engine/packers.py", "Guillotina recursiva y MaxRects/Bottom-Left-Fill, y retazos."],
       ["Validador", "engine/validation.py", "Verificación geométrica independiente antes de entregar (RNF-04)."]],
      [2.4, 4.6, 8.8])
p("Flujo de una optimización: orden → despiece → partición por material → algoritmo por subproblema → "
  "validación de cada hoja → métricas y comparación con FIFO → planos PNG. El usuario revisa la simulación y la "
  "confirma. Al confirmar se descuentan hojas y los retazos vuelven al inventario.")

# ------------------------------------------------------------------ 4
h1("4. El algoritmo de la versión elegida")
h2("4.1 Codificación y decodificador")
p("Cada individuo es una permutación de genes (id_pieza, rotada). El cromosoma no dice dónde va cada pieza, "
  "solo el orden y la orientación con que se intenta colocar. El <b>decodificador</b> abre hojas una por una: "
  "primero retazos del inventario (RF-03) y después hojas nuevas, eligiendo el lote que logra mayor "
  "aprovechamiento. Para colocar usa guillotina recursiva (cada corte de borde a borde) o Bottom-Left-Fill en "
  "modo libre [6]. Cada pieza se infla un kerf, de modo que siempre queda la separación de la sierra.")
h2("4.2 Función de aptitud")
p("Se minimiza F = w<sub>1</sub>·Σ(A<sub>merma,j</sub> / A<sub>ref</sub>) + w<sub>2</sub>·Σ P<sub>i</sub>·ΔT<sub>i</sub> − w<sub>3</sub>·Σ A<sub>retazo</sub> / "
  "A<sub>ref</sub> + w<sub>p</sub>·pendientes. Hay dos decisiones que se apartan de la letra de la ERS y son la "
  "causa principal de la diferencia con la otra versión:")
bullets(["<b>El retazo se acredita una sola vez</b>, en w<sub>3</sub>, y se exige w<sub>3</sub> < w<sub>1</sub> (la API lo valida). Si además se "
         "resta de la merma, abrir una hoja casi vacía baja F, porque su sobrante cuenta como retazo.",
         "<b>Se normaliza por A<sub>ref</sub></b>, el área de la hoja mayor del grupo, y no por cada hoja. Con "
         "hojas de tamaños distintos, dividir hoja por hoja no ordena las soluciones por m² consumidos.",
         "Las piezas pendientes se penalizan por pieza: omitir una nunca compensa ahorrar una hoja."])
h2("4.3 Algoritmo memético")
tablec("Etapas del algoritmo memético [5].", [["Etapa", "Tiempo", "Qué hace"],
       ["Algoritmo genético [4]", "10 % de T<sub>max</sub>",
        "Población de 40, torneo determinístico k = 3, elitismo 5 %, cruce OX o PMX, mutación por intercambio, "
        "inversión y rotación. Arranca con semillas (FIFO, área decreciente, etc.). Entrega un buen punto de partida."],
       ["Ruin &amp; recreate [8]", "90 % de T<sub>max</sub>",
        "Deshace 1 a 3 hojas (de preferencia las más vacías) y reacomoda sus piezas. En 1 de cada 5 intentos une "
        "antes en bloques las piezas que comparten un lado exacto."],
       ["Recocido simulado [3]", "dentro de la anterior",
        "Criterio de aceptación: acepta empeorar un poco al inicio y cada vez menos, y conserva siempre la mejor "
        "solución vista."],
       ["Pulido final", "al terminar",
        "Cambia cada hoja por una más chica si caben las mismas piezas y reacomoda para concentrar el sobrante."],
       ["Garantía", "al terminar", "Nunca entrega una solución peor que el método FIFO simple."]],
      [3.2, 2.6, 10.0])
p("Criterios de parada: G<sub>max</sub>, estancamiento, T<sub>max</sub> (25 s por defecto) u óptimo demostrado "
  "(F = 0, es decir, merma y retraso cero). Se dedica poco tiempo al AG porque se midió que, con 200 piezas, cada "
  "evaluación tarda unos 27 ms y el AG solo completaba entre 4 y 21 generaciones en 25 s. La búsqueda local "
  "reacomoda solo unas hojas por intento y hace miles de intentos en el mismo tiempo.")

# ------------------------------------------------------------------ 5
h1("5. Cómo se llegó a esta versión")
tablec("Evolución de la versión elegida.", [["Etapa", "Cambio", "Efecto medido"],
       ["Versión inicial", "AG + decodificador según la ERS.", "Línea base."],
       ["Primera auditoría", "Se corrigió la función de aptitud (retazo contado dos veces y premio a abrir hojas). "
                             "Retazos medidos tras descontar el kerf.",
        "Aprovechamiento en casos de 200 piezas: 66.2 % → 83.8 %. Demo: 90.2 → 82.0 m²."],
       ["Segunda auditoría", "Búsqueda local con bloques sin desperdicio, recocido simulado y reparto de tiempo 10/90.",
        "Óptimos encontrados en 52 casos perfectos nuevos: 10 → 21. Distancia a la cota: 5.3 % → 4.4 %."],
       ["Planos PNG", "Fuente con acentos, ñ, × y flecha de rotación en Windows.", "Planos legibles en Windows (RF-12)."],
       ["Limpieza", "Se quitaron archivos generados y se agregó .gitignore.", "Repositorio sin datos ni cachés."]],
      [3.0, 7.0, 5.8])

# ------------------------------------------------------------------ 6
h1("6. Metodología de pruebas")
bullets(["<b>40 casos</b>: la demo (12 órdenes, 4 materiales), 17 pedidos realistas generados con el despiece real "
         "(60 a 216 piezas, con y sin veta), 18 casos con solución perfecta conocida (hojas partidas por completo, "
         "con kerf 0 y con kerf 3) y 4 pruebas de aceptación manuales.",
         "<b>Mismas condiciones</b>: ambas versiones se corrieron con su función optimize(), la misma configuración por "
         "defecto (que es idéntica en las dos), T<sub>max</sub> = 25 s, guillotina con 3 semillas y modo libre con 2. "
         "En total, 400 corridas en una PC con Windows 11 de 12 núcleos, 6 corridas a la vez.",
         "<b>Cota inferior de Gilmore-Gomory</b> [1, 2] para 6 pedidos realistas: programación lineal con generación de columnas, "
         "donde cada columna es un patrón de guillotina calculado por programación dinámica. Ninguna solución puede "
         "usar menos m² que la cota. Es optimista porque admite fracciones de hoja.",
         "<b>Doble validación</b>: cada una de las 3 837 hojas producidas se revisó con el validador de cada versión. "
         "El de la alternativa es más estricto con los retazos (límites y separación entre ellos).",
         "<b>Pruebas automatizadas</b>: la suite propia de cada versión y pruebas cruzadas (las de una versión sobre el "
         "código de la otra)."])

# ------------------------------------------------------------------ 7
h1("7. Resultados", need=15)
fig("fig_m2.png", 15.5, "Figura 1. Lámina consumida por caso (guillotina, promedio de 3 semillas). El porcentaje es "
    "el material adicional que usa la alternativa. La marca negra es la cota teórica, disponible en 6 casos.")
tablec("Resultados en 18 pedidos realistas por modo de corte.", [["Pedidos realistas (18)", "Guillotina: elegida", "Guillotina: alternativa", "Libre: elegida", "Libre: alternativa"],
       ["Lámina consumida", "970 m²", "1 155 m²", "972 m²", "1 136 m²"],
       ["Aprovechamiento global", "82.3 %", "69.2 %", "82.2 %", "70.3 %"],
       ["Merma neta media reportada", "6.8 %", "8.4 %", "6.6 %", "5.9 %"],
       ["Distancia a la cota (real0-real5)", "+3.4 %", "+21.7 %", "+3.5 %", "+19.7 %"],
       ["Variación entre semillas", "0.8 %", "3.8 %", "0.4 %", "1.1 %"],
       ["Tiempo medio", "25.1 s", "18.4 s", "25.1 s", "18.9 s"]], [4.8, 2.8, 2.8, 2.7, 2.7])
fig("fig_perf.png", 15.5, "Figura 2. Casos con solución perfecta conocida (guillotina). La versión elegida encuentra el "
    "óptimo en 21 de 54 corridas y la merma de 0 % exacta en 15, la alternativa en ninguna.")
h2("7.1 La merma neta, sola, engaña")
p("En modo libre, la alternativa reporta menos merma neta que la versión elegida (5.9 % contra 6.6 %) mientras consume 17 % "
  "más lámina. La merma neta excluye los retazos, y la función de aptitud de la alternativa premia abrir hojas cuyo sobrante "
  "cuenta como retazo. Por eso las comparaciones de este reporte usan m² consumidos y aprovechamiento global, que "
  "no dependen de cómo se clasifique el sobrante.")
fig("fig_trampa.png", 15.5, "Figura 3. Modo libre, 18 pedidos realistas, promedio de 2 semillas.")
h2("7.2 Ejemplo: el mismo pedido en las dos versiones")
p("Pedido de prueba con kerf de 3 mm y refilado de 10 mm: un lienzo, un faldón, 2 paneles y 8 tablillas, que "
  "caben en una hoja dejando solo la pérdida de la sierra y del borde. La versión elegida usa 1 hoja (95.5 %). "
  "La alternativa deja 3 tablillas para una segunda hoja, que queda con 6 % de uso y 90 % clasificado como retazo.")
t = Table([[Image("plan_mio_1.png", width=5.1 * cm, height=3.64 * cm),
            Image("plan_ag_1.png", width=5.1 * cm, height=3.64 * cm),
            Image("plan_ag_2.png", width=5.1 * cm, height=3.64 * cm)],
           [Paragraph("Elegida, hoja 1 de 1: 95.5 %", CAP), Paragraph("Alternativa, hoja 1 de 2: 89.5 %", CAP),
            Paragraph("Alternativa, hoja 2 de 2: 6.0 %", CAP)]], colWidths=[5.3 * cm] * 3)
story.append(KeepTogether([t]))
h2("7.3 Pruebas de aceptación manuales")
tablec("Pruebas de aceptación manuales.", [["Prueba", "Condición", "Elegida", "Alternativa"],
       ["Merma 0 con 5 órdenes mixtas", "kerf 0, refilado 0", "2 hojas, 100 %, 0 % merma", "3.7 hojas, 55.6 %"],
       ["Plano dibujado a mano (P-1 a P-3)", "kerf 0, refilado 0", "1 hoja, 100 %", "2.3 hojas, 44.4 %"],
       ["Kerf real (R-1 a R-3)", "kerf 3, refilado 10", "1 hoja, 95.5 %", "2 hojas, 47.8 %"],
       ["Orden OP-1007 (plano de referencia)", "kerf 3, refilado 10", "1 hoja, merma 3.82 %", "1 hoja, merma 4.67 %"]],
      [5.0, 3.4, 3.8, 3.6])
p("En OP-1007 ambas versiones colocan las piezas igual. La diferencia está en cómo parten el sobrante. Un informe "
  "previo de la alternativa reportaba 3.46 % porque medía los retazos sin descontar el kerf en los bordes derecho e inferior. "
  "El commit actual de la alternativa ya corrige esa asimetría.")
h2("7.4 Pruebas automatizadas")
tablec("Pruebas automatizadas propias y cruzadas.", [["Suite", "Resultado", "Interpretación"],
       ["Propia de la versión elegida", "41 de 41", "Geometría, reglas, operadores, rendimiento, API, PNG y casos de merma 0."],
       ["Propias de la alternativa", "55 de 55", "Incluye pruebas detalladas de kerf en bordes y retazos."],
       ["Pruebas de la alternativa sobre la versión elegida", "21 pasan, 12 fallan",
        "7 usan una interfaz interna que la elegida no tiene (GuillotineBin con kerf). 5 son reales: el validador de "
        "la elegida no rechaza un retazo insertado a mano fuera del área útil ni dos retazos pegados. El optimizador "
        "nunca los genera (0 hojas inválidas con el validador de la alternativa), pero el validador debería detectarlo."],
       ["Pruebas de la elegida sobre la alternativa", "7 pasan, 2 fallan",
        "Ambas reales: en la alternativa, repartir las mismas 4 piezas en más hojas da menor F (0.065 en 1 hoja, −0.17 en más), "
        "y su AG entrega más material que su propio FIFO (10.98 m² contra 10.30 m²)."]],
      [4.4, 2.6, 8.8])
h2("7.5 Pruebas con elitismo y mutación de 0.01")
p("Se hicieron dos pruebas adicionales con ambas versiones, bajando el elitismo a 0.01 y la probabilidad de mutación a "
  "0.01 (los valores por defecto son 0.05 y 0.35). La primera con 1 000 generaciones máximas y la segunda con 10 000.")
tablec("Pruebas con elitismo 0.01 y probabilidad de mutación 0.01.", [["Prueba", "Generaciones", "Resultado de cada versión", "Tiempo"],
       ["1", "1 000", "Igual al que ya daba con los parámetros por defecto.", "El genético puro, más rápido."],
       ["2", "10 000", "Igual al que ya daba con los parámetros por defecto.", "El genético puro, más rápido."]],
      [1.6, 2.4, 6.6, 5.2])
p("En ninguna de las dos pruebas cambiaron los resultados que ya daba cada versión: la memética siguió consumiendo menos "
  "lámina y el genético puro siguió con su mismo resultado. Aumentar las generaciones no mejora la solución porque la búsqueda "
  "se detiene antes por estancamiento o por el límite de tiempo. Lo que sí se observó es que el genético puro "
  "termina más rápido, ya que no tiene la fase de búsqueda local que la memética ejecuta después del AG.")

# ------------------------------------------------------------------ 8
h1("8. Comparación de versiones y decisión")
tablec("Comparación cualitativa de las dos versiones.", [["Aspecto", "memetico-merma (elegida)", "Alternativa"],
       ["Base", "Versión inicial + dos auditorías.", "Versión inicial + corrección de kerf en bordes y retazos."],
       ["Función de aptitud", "Retazo acreditado una vez, normalizada por la hoja mayor.",
        "La original: resta el retazo de la merma y además lo premia. También premia abrir hojas."],
       ["Búsqueda", "AG + ruin &amp; recreate + recocido simulado + pulido.", "Solo AG."],
       ["Kerf en los 4 bordes", "Sí.", "Sí (corregido en su último commit)."],
       ["Validador", "Piezas, kerf, veta, guillotina y retazo contra pieza.",
        "Además: retazos dentro del área útil, separación entre retazos y bloqueo al confirmar simulaciones "
        "antiguas inválidas."],
       ["Material", "<b>Menos en 187 de 200 corridas, empate en 13.</b>", "Nunca menos."],
       ["Tiempo", "Usa casi siempre los 25 s.", "<b>Termina antes (≈ 18 s).</b>"],
       ["Formato de porcentajes", "1 decimal.", "2 decimales."]], [3.4, 6.2, 6.2])
p("<b>Decisión.</b> El objetivo de la ERS es minimizar el desperdicio de PVC, que es el principal costo directo. "
  "En las 200 corridas pareadas la versión elegida nunca consumió más lámina, y en promedio usa entre 14 % y 16 % menos lámina que "
  "la alternativa con el mismo nivel de validez geométrica. El defecto de la alternativa no está en la geometría sino en su función de "
  "aptitud, que conduce al algoritmo hacia soluciones con hojas casi vacías. Las ventajas de la alternativa (validador más "
  "estricto con los retazos, bloqueo de corridas antiguas inválidas y dos decimales) son pequeñas y se pueden "
  "incorporar a la versión elegida sin cambiar su algoritmo. Corregir la aptitud y la búsqueda de la alternativa equivale a "
  "rehacer lo que ya tiene la elegida.")

# ------------------------------------------------------------------ 9
h1("9. Lo bueno y lo malo de la versión elegida")
h2("Fortalezas")
bullets(["Queda a 3.4 % o menos de la cota teórica en pedidos realistas. Parte de esa distancia es inevitable porque la "
         "cota admite fracciones de hoja.",
         "Encuentra la merma de 0 % en casos pequeños y medianos donde existe (15 de 36 corridas con kerf 0 y todas las "
         "pruebas manuales) y se detiene al demostrarla (F = 0).",
         "Resultados estables: 0.8 % de variación entre semillas.",
         "Nunca entrega una solución peor que el método FIFO.",
         "Cumple las reglas duras: 0 hojas inválidas de 1 822 con dos validadores.",
         "Planos legibles en Windows y Linux, y flujo de 3 clics (RNF-03)."])
h2("Limitaciones")
bullets(["El validador independiente no revisa que los retazos estén dentro del área útil ni separados entre sí "
         "(la alternativa sí lo hace). Hoy se cumple por construcción, no por verificación.",
         "Usa casi siempre los 25 s completos, aunque la solución ya no mejore.",
         "En casos perfectos de 4 u 8 hojas casi siempre usa 1 hoja de más que el óptimo y no siempre encuentra la "
         "merma de 0 % aunque exista.",
         "El algoritmo genético aporta poco por sí solo con muchas piezas. El resultado depende sobre todo de la "
         "búsqueda local.",
         "Con refilado 0 se sigue reservando un kerf en el borde (interpretación conservadora de RN-03).",
         "Las holguras del despiece son valores de referencia y deben calibrarse con la planta.",
         "No se ha hecho el piloto en planta que exige la sección 6 de la ERS."])

# ------------------------------------------------------------------ 10
h1("10. Recomendaciones")
bullets(["Incorporar de la alternativa la validación de retazos (límites y separación) y el bloqueo de confirmación de corridas "
         "inválidas.",
         "Detener la búsqueda cuando la solución alcance la cota teórica, para no esperar los 25 s.",
         "Definir con Ingeniería de Procesos si con refilado 0 se requiere kerf en el borde, y calibrar las holguras.",
         "Ejecutar el piloto de 2 semanas de la sección 6 y medir la reducción de merma contra el histórico."])

# ------------------------------------------------------------------ 11
h1("11. Cómo ejecutar y reproducir")
p("Desde la carpeta del proyecto, en Windows (PowerShell):")
story.append(Paragraph("py -m venv .venv<br/>.\\.venv\\Scripts\\python -m pip install -r requirements.txt<br/>"
                       "cd backend<br/>..\\.venv\\Scripts\\python -m uvicorn app.main:app --port 8000", CODE))
p("Después se abre http://localhost:8000. Las pruebas automatizadas se corren desde backend con "
  "<font name='Mono'>..\\.venv\\Scripts\\python -m pytest -q</font> (unos 2 minutos). Los CSV de la prueba de merma 0 "
  "están en muestras/. Los scripts de comparación entre versiones, del cálculo de la cota y de este reporte están en "
  "tools/benchmark, con instrucciones para reproducir las cifras.")
p("En la barra superior de la aplicación hay un selector para elegir el algoritmo antes de pulsar Optimizar: "
  "<b>Memético</b> (AG + ruin &amp; recreate con recocido simulado, la versión elegida) o <b>Genético puro</b> (la versión "
  "alternativa, solo AG). Los dos usan el mismo inventario, cola y parámetros, y cada corrida guarda qué algoritmo se usó.")
p("En Linux o macOS, <font name='Mono'>./run.sh</font> crea el entorno, instala las dependencias y levanta el servidor.")

# ------------------------------------------------------------------ 12
h1("12. Conclusiones")
p("El sistema cumple los requerimientos funcionales y no funcionales de la ERS que pueden verificarse sin el piloto "
  "en planta: respeta las reglas duras de corte (0 hojas inválidas en 3 837 revisadas con dos validadores), resuelve "
  "200 piezas dentro de los 30 s de RNF-01 y entrega los planos que pide RF-12.")
p("El hallazgo principal del proyecto es que la definición de la función de aptitud pesa más que los operadores de "
  "búsqueda. La función original contaba el retazo dos veces y premiaba abrir hojas casi vacías. Con ella, más "
  "tiempo de búsqueda producía soluciones peores en m² consumidos. Corregirla elevó el aprovechamiento de 66 % a 84 % "
  "antes de cambiar el algoritmo.")
p("El segundo hallazgo es que, con 200 piezas y 25 s, el algoritmo genético solo alcanza unas decenas de "
  "generaciones. Complementarlo con búsqueda local (ruin &amp; recreate con recocido simulado) dejó la solución a 3.4 % "
  "de una cota inferior teórica y permitió demostrar la merma de 0 % cuando existe. La comparación con la versión "
  "alternativa, que conserva la función original y usa solo el AG, confirma ambos puntos: consume 19 % más lámina con "
  "la misma validez geométrica.")
p("Queda pendiente el piloto de dos semanas que define la sección 6 de la ERS, que es el criterio de aceptación "
  "formal, así como incorporar al validador las revisiones de retazos de la versión alternativa.")

# ------------------------------------------------------------------ referencias
h1("Referencias")
for r in [
    "[1] Gilmore, P. C. y Gomory, R. E. (1961). A linear programming approach to the cutting-stock problem. "
    "<i>Operations Research</i>, 9(6), 849-859.",
    "[2] Gilmore, P. C. y Gomory, R. E. (1965). Multistage cutting stock problems of two and more dimensions. "
    "<i>Operations Research</i>, 13(1), 94-120.",
    "[3] Kirkpatrick, S., Gelatt, C. D. y Vecchi, M. P. (1983). Optimization by simulated annealing. "
    "<i>Science</i>, 220(4598), 671-680.",
    "[4] Goldberg, D. E. (1989). <i>Genetic Algorithms in Search, Optimization, and Machine Learning</i>. Addison-Wesley.",
    "[5] Moscato, P. (1989). <i>On evolution, search, optimization, genetic algorithms and martial arts: Towards "
    "memetic algorithms</i>. Caltech Concurrent Computation Program, reporte C3P 826.",
    "[6] Jylänki, J. (2010). <i>A thousand ways to pack the bin: A practical approach to two-dimensional rectangle "
    "bin packing</i>. Reporte técnico.",
    "[7] Lodi, A., Martello, S. y Monaci, M. (2002). Two-dimensional packing problems: A survey. "
    "<i>European Journal of Operational Research</i>, 141(2), 241-252.",
    "[8] Schrimpf, G., Schneider, J., Stamm-Wilbrandt, H. y Dueck, G. (2000). Record breaking optimization results "
    "using the ruin and recreate principle. <i>Journal of Computational Physics</i>, 159(2), 139-171.",
    "[9] SprintWindow (s. f.). <i>Especificación de Requerimientos de Software (ERS) v1.0: Sistema de Optimización "
    "de Corte y Planeación de Producción (Nesting 2D)</i>. Documento del proyecto.",
    "[10] You, E. y colaboradores de Vue (2024). <i>Vue.js: The Progressive JavaScript Framework</i>, versión 3.4. "
    "https://vuejs.org",
    "[11] Hipp, D. R. y otros (2024). <i>SQLite</i>. https://www.sqlite.org"]:
    p(r, REF)


def cover(c, d):
    c.saveState()
    c.setFillColor(NAVY); c.rect(0, letter[1] - 0.9 * cm, letter[0], 0.9 * cm, stroke=0, fill=1)
    c.setFillColor(BLUE); c.rect(0, 0, letter[0], 0.5 * cm, stroke=0, fill=1)
    c.restoreState()


def page(c, d):
    c.saveState()
    c.setFont("UI", 7.5); c.setFillColor(MUTED)
    c.drawString(2 * cm, letter[1] - 1.3 * cm, UNI)
    c.drawRightString(letter[0] - 2 * cm, letter[1] - 1.3 * cm, "SprintWindow · Reporte técnico final")
    c.setStrokeColor(NAVY); c.setLineWidth(0.6)
    c.line(2 * cm, letter[1] - 1.45 * cm, letter[0] - 2 * cm, letter[1] - 1.45 * cm)
    c.line(2 * cm, 1.55 * cm, letter[0] - 2 * cm, 1.55 * cm)
    c.drawString(2 * cm, 1.1 * cm, MATERIA)
    c.drawRightString(letter[0] - 2 * cm, 1.1 * cm, f"Página {d.page}")
    c.restoreState()


class Doc(SimpleDocTemplate):
    def afterFlowable(self, f):  # alimenta el índice con los títulos
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
            txt = f.getPlainText()
            key = f"s{id(f)}"
            self.canv.bookmarkPage(key)
            self.notify("TOCEntry", (0 if f.style.name == "h1" else 1, txt, self.page, key))


doc = Doc(OUT, pagesize=letter, leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2.2 * cm,
          bottomMargin=2.2 * cm, title="SprintWindow - Reporte técnico final", author=", ".join(INTEGRANTES),
          subject=f"{MATERIA}, {UNI}")
doc.multiBuild(story, onFirstPage=cover, onLaterPages=page)
print("ok", OUT)
