# SprintWindow · Sistema de Optimización de Corte y Planeación de Producción (Nesting 2D)

> **English summary.** SprintWindow plans how to cut PVC sheets of mixed sizes into window-blind parts with as
> little waste as possible (2D heterogeneous bin packing, NP-hard). It is a FastAPI + Vue 3 web app with a
> **memetic optimizer**: a genetic algorithm followed by ruin-and-recreate local search with simulated annealing.
> It enforces saw kerf, edge trim, grain direction, guillotine cuts and a FIFO order queue, and outputs a printable
> cutting plan per sheet. On 18 realistic orders it uses **3.4 % more material than a Gilmore-Gomory lower
> bound**, and 16 % less sheet area than the team's GA-only version, with 0 geometrically invalid sheets out of
> 3,837. Full report (Spanish): [docs/Reporte_final_SprintWindow.pdf](docs/Reporte_final_SprintWindow.pdf).

Implementación del documento **ERS v1.0** (`proyecto_said.pdf`): optimizador de corte de láminas de PVC con
inventario heterogéneo, resuelto con un **algoritmo memético** (algoritmo genético + *ruin & recreate* con
recocido simulado) sobre un decodificador constructivo (Guillotine Recursive Split / Bottom-Left-Fill), con
generación de planos **PNG** para operarios.

**Reporte final:** [docs/Reporte_final_SprintWindow.pdf](docs/Reporte_final_SprintWindow.pdf) (diseño,
arquitectura, pruebas y comparación de versiones).

## Resultados

Comparación con la versión alternativa del equipo (solo AG), con los mismos 40 casos, semillas y límite de 25 s.

| 18 pedidos realistas, corte guillotina | Esta versión | Alternativa |
|---|---|---|
| Lámina consumida | **970 m²** | 1 155 m² |
| Aprovechamiento global | **82.3 %** | 69.2 % |
| Exceso sobre la cota inferior teórica (6 casos) | **+3.4 %** | +21.7 % |
| Casos con óptimo conocido: corridas que lo encuentran | **21 de 54** | 0 de 54 |
| Hojas geométricamente inválidas | 0 | 0 |
| Tiempo medio por corrida | 25 s | **18 s** |

![Lámina consumida por caso](docs/img/fig_m2.png)

Mismo pedido (kerf 3 mm, refilado 10 mm) en ambas versiones: esta versión usa una hoja al 95.5 %, mientras que la alternativa
abre una segunda hoja que queda al 6 %.

| Esta versión | Alternativa, hoja 1 | Alternativa, hoja 2 |
|---|---|---|
| ![](docs/img/plan_elegida.png) | ![](docs/img/plan_alternativa_1.png) | ![](docs/img/plan_alternativa_2.png) |

Los scripts que generan estas cifras están en [tools/benchmark](tools/benchmark).

## Equipo

Proyecto de la materia Fundamentos de Inteligencia Artificial (Dr. Said Polanco Martagón), Ingeniería en
Tecnologías de la Información e Innovación Digital, Universidad Politécnica de Victoria.

* Israel Eliseo Cisneros Salas
* Jesús Juárez Ramírez
* Barbie Viridiana Lumbreras Olvera
* José Emiliano Puga Saucedo
* Osvaldo Fabián Ramiro Balboa

**Aportación de Osvaldo Fabián Ramiro Balboa:** optimizador memético (*ruin & recreate*, bloques sin desperdicio,
recocido simulado), auditoría y corrección de la función de aptitud, banco de pruebas y comparación de versiones.

## Arranque rápido

```bash
./run.sh                 # crea .venv, instala dependencias y levanta http://localhost:8000
```

Abra `http://localhost:8000` y pulse **«Cargar datos de demostración»** (o importe los CSV de `muestras/`).

Flujo de 3 clics (RNF-03): **+ Agregar a la cola** → **⚡ Optimizar** → **⬇ Descargar planos (.zip)**.

Junto a **⚡ Optimizar** hay un selector de algoritmo: **Memético** (AG + *ruin & recreate*, `backend/app/engine/`)
o **Genético puro** (la versión de la rama `algoritmo-genetico`, copiada sin cambios en `backend/app/engine_ag/`).

Pruebas automatizadas:

```bash
cd backend && ../.venv/bin/python -m pytest -q
```

## Estructura

```
backend/app/
  main.py               API REST (FastAPI) + servidor del frontend
  db.py                 Persistencia SQLite (data/sprintwindow.db) y parámetros por defecto
  despiece.py           RF-06 explosión de materiales por tipo de persiana
  importer.py           RF-02 carga masiva .csv/.xlsx con validación todo-o-nada
  render.py             RF-11/12 planos PNG A4 300 DPI + ZIP con lista de corte
  demo.py               datos de demostración
  engine/
    model.py            estructuras (Piece, SheetLot, parámetros)
    packers.py          GuillotineBin (seccionadora) y MaxRectsBin-BL (CNC), retazos
    decoder.py          cromosoma → patrón multi-hoja y función de aptitud F(x)
    ga.py               AG: torneo k=3, elitismo 5 %, OX/PMX, mutaciones, criterios de parada
    optimizer.py        RF-07 partición por material, RF-10 métricas y comparativa
    validation.py       RNF-04 validador geométrico independiente (bloquea patrones inválidos)
backend/tests/          41 pruebas (geometría, reglas de negocio, operadores, rendimiento, API, PNG)
frontend/               SPA Vue 3 (vendorizado, funciona sin internet)
muestras/               CSV de ejemplo para inventario y órdenes
docs/                   reporte final (PDF) y figuras
tools/benchmark/        scripts de comparación de versiones y cota inferior
```

## Matriz de trazabilidad

| ID | Requerimiento | Implementación |
|----|---------------|----------------|
| RN-01 | Homogeneidad de material | Partición por (color, textura, espesor) normalizados — `optimizer.build_subproblems`. Prueba `test_material_homogeneity_partition` |
| RN-02 | Rotación por textura | `Piece.rotatable = not direccional`. El decodificador y la mutación nunca rotan piezas de veta. Validador lo verifica |
| RN-03 | Kerf | Piezas infladas `w+kerf, h+kerf` en área interna `W − 2·refilado − kerf`. Separación ≥ kerf entre piezas y con el refilado |
| RN-04 | Cola FIFO / ventana | Término `w2·Σ Pᵢ·ΔTᵢ` con ΔTᵢ = retraso de la orden en posiciones menos la ventana de tolerancia. Semillas FIFO. Urgentes se insertan tras la última urgente |
| RN-05 | Guillotina / libre | `modo_corte`: `GuillotineBin` (cada corte de borde a borde) o `MaxRectsBin` BLF. Verificación recursiva de guillotina en `validation.py` |
| RN-06 | Retazos recuperables | Rectángulos libres (fusionados) ≥ Lₘᵢₙ × Aₘᵢₙ → «Retazo recuperable» (rayado verde). Al confirmar reingresan al inventario |
| RF-01 | Alta/edición de hojas | Pestaña Inventario. `POST/PUT /api/lots` |
| RF-02 | Carga masiva | `POST /api/lots/import` (.csv/.xlsx, alias de encabezados, validación por fila, todo-o-nada) |
| RF-03 | Retazos primero | El decodificador abre retazos (el menor que contenga la pieza) antes que hojas vírgenes |
| RF-04 | Captura de órdenes | Formulario con tipo de persiana, medidas, cantidad, color, textura, espesor y prioridad. Importación CSV |
| RF-05 | Reordenamiento | Arrastrar y soltar + botones ▲▼. Recalcula impacto con `POST /api/plan/preview` |
| RF-06 | Despiece | `despiece.py` (enrollable, vertical, panel japonés, horizontal, manual) con holguras editables |
| RF-07 | Agrupamiento | Subproblemas independientes por material. Presupuesto de tiempo proporcional a piezas |
| RF-08 | AG | `ga.py` + `decoder.py` |
| RF-09 | Parámetros | Pestaña Configuración: kerf, refilado, retazo mínimo, pesos w₁ w₂ w₃, parámetros del AG, holguras |
| RF-10 | Simulación y comparativa | Métricas proyectadas (hojas, aprovechamiento, merma neta, retazo, costo, órdenes cubiertas/parciales/pendientes) vs. línea base FIFO sin optimizar. Confirmar o descartar |
| RF-11 | PNG por hoja / ZIP | `GET /api/runs/{id}/sheets/{n}.png`, `GET /api/runs/{id}/zip` (incluye `lista_de_corte.csv` y `resumen.txt`) |
| RF-12 | Contenido del plano | Encabezado (corrida, hoja, W×H, color, textura, flecha de veta), hoja a escala con kerf visible, etiqueta por pieza (orden, tipo, medidas, ↻ rotada), color por orden, retazo verde, merma gris, pie con % aprovechamiento, % merma y total de piezas |
| §4 | Especificación del AG | Genes `(id_pieza, rotada)`. F(x) de la ERS. Torneo determinístico k=3. Elitismo 5 %. OX o PMX. Swap/inversión/rotación. Parada por Gₘₐₓ, estancamiento X o Tₘₐₓ |
| RNF-01 | ≤ 30 s (200 piezas, 50 hojas) | Corte por T_max (25 s). `test_performance_200_pieces_50_sheets` |
| RNF-02 | PNG ≥ 1920×1080, 150–300 DPI | 3508×2480 px a 300 DPI (A4 horizontal) |
| RNF-03 | ≤ 3 clics | Agregar → Optimizar (botón fijo en la barra) → Descargar ZIP |
| RNF-04 | Integridad geométrica | `validation.assert_valid` se ejecuta en cada hoja antes de entregar el resultado + pruebas unitarias |
| RNF-05 | Arquitectura desacoplada | Frontend Vue / backend Python (FastAPI, Pillow) vía API REST |

## Convenciones y decisiones de diseño

* **Ejes**: *ancho* (W) = eje X de la hoja y *alto* (H) = eje Y = **sentido de la veta**. Una pieza con veta
  conserva su alto paralelo al alto de la hoja. Origen de coordenadas: esquina superior izquierda.
* **Función de aptitud** (minimizar):
  `F = w₁·Σ(A_merma,j / A_ref) + w₂·Σ Pᵢ·ΔTᵢ − w₃·ΣA_retazo / A_ref + w_p·pendientes`.
  `A_merma` es toda el área no cortada (glosario ERS) y el retazo se acredita una sola vez, en w₃ (debe
  cumplirse w₃ < w₁, y la API lo valida). `A_ref` es la hoja mayor del grupo: la ERS divide entre `A_hoja,j`,
  pero con hojas heterogéneas eso no ordena por m² consumidos (comparado en casos 1-3: 76.0/79.9/78.2 % vs 72.5/75.5/76.8 %, demo 70.5 vs 71.1 %
  de aprovechamiento). `pendientes` cuenta piezas sin hoja, ponderadas por prioridad.
* **Selección de hoja** en inventario heterogéneo: retazos primero y luego se simula el llenado de cada lote
  virgen con 4 reglas de partición y se abre el de mayor aprovechamiento.
* **Intensificación memética**: el 10 % inicial de T_max es del AG. Después, *ruin & recreate* deshace 1-3
  hojas (de preferencia las más vacías) y las reempaca con recocido simulado. Uno de cada cinco intentos une
  antes, en bloques sin desperdicio, las piezas que comparten un lado exacto. Se detiene por T_max,
  20·X·población intentos sin mejora, u óptimo demostrado (F = 0).
* **Búsqueda local por hoja** (al finalizar): sustituye cada hoja por otra menor que contenga las mismas piezas
  y la re-acomoda con 5 órdenes de inserción × reglas de ajuste × reglas de partición, para concentrar el
  sobrante en retazos. Nunca empeora una hoja.
* **Retazos**: miden lo que sale de la sierra (ceden un kerf como cualquier pieza) y el validador exige kerf
  y cortabilidad en guillotina también para ellos.
* **Auditoría (2026-11-23)**: la F anterior descontaba el retazo dos veces y lo normalizaba por ΣA_hoja, así
  que *premiaba abrir hojas de más*: bajaba la «merma neta» y subía el consumo. Promedio de 2 semillas,
  25 s, guillotina (casos = 200 piezas aleatorias, los 7-10 no se usaron para ajustar):

  | Caso | Aprovechamiento antes | ahora | m² de hoja antes | ahora |
  |------|------|------|------|------|
  | Demo | 68.2 % | 75.0 % | 90.2 | 82.0 |
  | Casos 1-3 | 66.2 % | 83.8 % | 46.4 | 36.7 |
  | Casos 7-10 | 64.6 % | 83.3 % | 44.8 | 34.7 |

* **Segunda auditoría (2026-11-24)**, 25 s por caso:

  | Prueba | Antes | Ahora |
  |------|------|------|
  | 52 casos nuevos con acomodo perfecto conocido: óptimos hallados | 10 | 21 |
  | Esos mismos casos: hojas usadas (ideal 240) | 283 | 271 |
  | 8 pedidos realistas nuevos × 2 semillas: m² de hoja | 864.7 | 858.7 |
  | 7 pedidos realistas de calibración × 5 semillas: exceso sobre la cota de Gilmore-Gomory | 5.3 % | 4.4 % |

  La cota es teórica (permite fracciones de hoja y sobreproducción): parte del exceso restante es inevitable.
* **Merma 0 %**: con kerf o refilado > 0 siempre se pierde ese material (≈ 4 % o más). Con ambos en 0 y medidas que
  llenan la hoja, el motor llega a 0.0 %: importe `muestras/merma0_inventario.csv` y `muestras/merma0_ordenes.csv`,
  ponga kerf y refilado en 0 y optimice (2 hojas, 100 %). En la demo, 82.0 m² está a lo sumo 0.1 m² sobre la cota.
  Las palancas restantes son de proceso: refilado, anchos de hoja a comprar y acumular más órdenes por corrida.
* **Garantía**: el AG nunca entrega una solución peor que la línea base FIFO (se compara al final).
* **Confirmación de corrida**: descuenta hojas, da de alta los retazos como lotes nuevos (con costo
  proporcional), registra las piezas cortadas por orden (órdenes *cortadas* o *parciales*) y marca como
  *obsoletas* las demás simulaciones.
* **Supuestos** (ajustables en Configuración): las holguras de despiece son valores de referencia y deben
  calibrarse con Ingeniería de Procesos de SprintWindow. Los KPIs de la sección 6 (reducción de merma
  12–18 %, cero defectos, adherencia > 95 %) se validan en el piloto de 2 semanas — el sistema entrega la
  comparativa contra la línea base para apoyar esa medición.
