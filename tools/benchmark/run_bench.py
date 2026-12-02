"""Uso: python run_bench.py <ruta backend> <salida.jsonl> <modo> <semillas> [filtro]
Corre optimize() de una versión sobre todos los casos y guarda métricas + hojas."""
import copy, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor

BK = sys.argv[1]
sys.path.insert(0, BK)
sys.path.insert(1, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True


def job(arg):
    i, mode, seed, T = arg
    from cases import all_cases
    from app.db import DEFAULT_SETTINGS
    from app.engine.optimizer import optimize
    name, orders, lots, k, t, ref = all_cases()[i]
    st = copy.deepcopy(DEFAULT_SETTINGS)
    st["proceso"].update(kerf_mm=k, refilado_mm=t, modo_corte=mode)
    st["ga"].update(tiempo_max_s=T, semilla=seed)
    t0 = time.perf_counter()
    try:
        r = optimize(orders, lots, st, "B")
        err = None
    except Exception as e:                       # p. ej. assert_valid bloqueó un patrón
        return {"case": name, "mode": mode, "seed": seed, "error": f"{type(e).__name__}: {e}"[:300]}
    m = r["metricas"]
    return {"case": name, "mode": mode, "seed": seed, "ref": ref, "kerf": k, "trim": t,
            "hojas": m["hojas"], "area_hojas": m["area_hojas"], "area_piezas": m["area_piezas"],
            "area_retazos": m["area_retazos"], "pend": m["piezas_pendientes"],
            "aprov": m["aprovechamiento"], "merma": m["merma"], "retazo": m["retazo"],
            "base_hojas": r["linea_base"]["hojas"], "base_area": r["linea_base"]["area_hojas"],
            "tiempo": time.perf_counter() - t0, "sheets": r["hojas"]}


if __name__ == "__main__":
    out, mode, seeds = sys.argv[2], sys.argv[3], [int(s) for s in sys.argv[4].split(",")]
    flt = sys.argv[5] if len(sys.argv) > 5 else ""
    T = float(os.environ.get("T", "25"))
    from cases import all_cases
    idx = [i for i, c in enumerate(all_cases()) if flt in c[0]]
    jobs = [(i, mode, s, T) for i in idx for s in seeds]
    with open(out, "w", encoding="utf8") as f, ProcessPoolExecutor(int(os.environ.get("W", "6"))) as ex:
        for r in ex.map(job, jobs):
            f.write(json.dumps(r) + "\n"); f.flush()
            print(r["case"], r["mode"], r["seed"], r.get("error") or
                  f'hojas={r["hojas"]} m2={r["area_hojas"]/1e6:.2f} aprov={r["aprov"]:.4f} merma={r["merma"]:.4f} pend={r["pend"]} t={r["tiempo"]:.1f}',
                  flush=True)
