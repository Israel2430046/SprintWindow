# Comparación de versiones del optimizador

Scripts que generaron las cifras de [docs/Reporte_final_SprintWindow.pdf](../../docs/Reporte_final_SprintWindow.pdf).
No forman parte de la aplicación. La versión alternativa (solo AG) está en la rama `algoritmo-genetico`. En los scripts, `mio`
es esta versión y `ag` la alternativa.

| Script | Qué hace |
|---|---|
| `cases.py` | Los 40 casos: demo, 17 realistas (`real0`–`8`, `real20`–`27`), 18 con óptimo conocido (`perf_*`) y 4 especiales. |
| `run_bench.py` | Corre `optimize()` de una versión sobre todos los casos y guarda métricas y hojas en `.jsonl`. |
| `analyze.py` | Valida cada hoja con los validadores de ambas versiones y imprime la tabla por caso. |
| `totals.py` | Totales por modo: m², óptimos alcanzados, comparación con FIFO. |
| `charts.py` | Figuras `fig_m2.png`, `fig_trampa.png`, `fig_perf.png`. |
| `plans.py` | Planos del caso `kerf_real_R` (`plan_*.png`). |
| `build_report.py` | Arma el PDF con reportlab. Usa Segoe UI si está instalada (Windows) y si no DejaVu, que viene con matplotlib. |
| `cota/lb.py`, `cota/real.py` | Cota inferior de Gilmore-Gomory (generación de columnas + DP guillotina). |

## Reproducir

Todo se corre desde una carpeta de trabajo **fuera del repositorio** (por ejemplo `C:\temp\bench`). Desde la raíz del repo:

```powershell
$W = "C:\temp\bench"
New-Item -ItemType Directory -Force $W\mio, $W\ag | Out-Null
git archive memetico-merma | tar -x -C $W\mio
git archive origin/algoritmo-genetico | tar -x -C $W\ag
pip install -r requirements.txt reportlab matplotlib pypdf
```

En Linux/macOS:

```bash
W=/tmp/bench
mkdir -p $W/mio $W/ag
git archive memetico-merma | tar -x -C $W/mio
git archive origin/algoritmo-genetico | tar -x -C $W/ag
pip install -r requirements.txt reportlab matplotlib pypdf
B=$PWD/tools/benchmark
cd $W   # después, los mismos comandos de abajo con $B/...
```

Corridas (25 s por caso y 6 procesos, que se cambian con `T` y `W`). `g` = guillotina con semillas 1,2,3 y `l` = libre con semillas 1,2:

```powershell
cd $W
$B = "<ruta del repo>\tools\benchmark"
python $B\run_bench.py mio\backend  g_mio.jsonl  guillotina 1,2,3
python $B\run_bench.py ag\backend  g_ag.jsonl   guillotina 1,2,3
python $B\run_bench.py mio\backend  l_mio.jsonl  libre 1,2
python $B\run_bench.py ag\backend  l_ag.jsonl   libre 1,2
```

Cada corrida completa tarda ~10 min por versión y modo. Evitar que el equipo se suspenda: invalida los tiempos.

Análisis, figuras y PDF (desde `$W`):

```powershell
python $B\analyze.py g l
python $B\totals.py
python $B\charts.py
python $B\plans.py
python $B\build_report.py Reporte.pdf
python $B\build_report.py Reporte_doctor.pdf --doctor   # identifica la rama comparada
```

## Cota inferior

`cota/lb.py` necesita `numpy`, `numba` y `scipy`, y tarda hasta 15 min por caso. Sus instancias (`cota/real.py`) coinciden con `cases.py` solo en `real0`–`real5`, por eso el reporte usa la cota únicamente en esos seis casos. Los valores ya calculados están en `cases.py` (`LB`).

```powershell
python tools\benchmark\cota\lb.py
```

## Notas

- Los resultados dependen del tiempo de CPU: en otra máquina las cifras exactas cambian, la comparación no debería.
- `build_report.py` contiene el texto del reporte con las cifras escritas a mano. Si cambian los resultados hay que actualizarlo.
