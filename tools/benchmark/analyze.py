"""Valida todas las hojas con ambos validadores y resume resultados por versión."""
import importlib.util, json, os, statistics as st, sys
from collections import defaultdict

S = os.getcwd()  # carpeta de trabajo con mio/, ag/ y los .jsonl


def load_validator(v):
    spec = importlib.util.spec_from_file_location(f"val_{v}", os.path.join(S, v, "backend", "app", "engine", "validation.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


VAL = {v: load_validator(v) for v in ("mio", "ag")}


def rows(prefix):
    out = {}
    for v in ("mio", "ag"):
        p = os.path.join(S, f"{prefix}_{v}.jsonl")
        out[v] = [json.loads(l) for l in open(p, encoding="utf8")] if os.path.exists(p) else []
    return out


def summarize(prefix):
    data = rows(prefix)
    report = {}
    for v, rs in data.items():
        errs = [r for r in rs if "error" in r]
        ok = [r for r in rs if "error" not in r]
        inval = {w: 0 for w in VAL}
        examples = defaultdict(list)
        nsheets = 0
        for r in ok:
            for s in r["sheets"]:
                nsheets += 1
                for w, mod in VAL.items():
                    e = mod.validate_sheet(s)
                    if e:
                        inval[w] += 1
                        if len(examples[w]) < 3: examples[w].append((r["case"], e[:2]))
        report[v] = {"runs": len(rs), "errores": [(r["case"], r["error"]) for r in errs], "hojas": nsheets,
                     "invalidas_segun": inval, "ejemplos": dict(examples)}
    by = defaultdict(lambda: defaultdict(list))
    for v, rs in data.items():
        for r in rs:
            if "error" not in r: by[r["case"]][v].append(r)
    table = []
    for case, d in by.items():
        if not all(d.get(v) for v in ("mio", "ag")): continue
        row = {"case": case, "ref": d["mio"][0]["ref"]}
        for v in ("mio", "ag"):
            rr = d[v]
            row[v] = {k: st.mean(x[k] for x in rr) for k in ("hojas", "area_hojas", "aprov", "merma", "retazo", "pend", "tiempo", "base_area")}
            row[v]["best_area"] = min(x["area_hojas"] for x in rr if x["pend"] == min(y["pend"] for y in rr))
            row[v]["min_hojas"] = min(x["hojas"] for x in rr)
            row[v]["n"] = len(rr)
        table.append(row)
    return report, table


if __name__ == "__main__":
    for prefix in sys.argv[1:]:
        rep, table = summarize(prefix)
        print("=====", prefix)
        print(json.dumps(rep, ensure_ascii=False, indent=1)[:3000])
        tot = defaultdict(float)
        print(f'{"caso":24s} | {"mio m2":>7s} {"hojas":>5s} {"aprov":>6s} {"merma":>6s} {"pend":>4s} {"t":>5s} | {"ag m2":>7s} {"hojas":>5s} {"aprov":>6s} {"merma":>6s} {"pend":>4s} {"t":>5s} | ref')
        for r in table:
            a, b = r["mio"], r["ag"]
            print(f'{r["case"]:24s} | {a["area_hojas"]/1e6:7.2f} {a["hojas"]:5.1f} {a["aprov"]:6.3f} {a["merma"]:6.3f} {a["pend"]:4.1f} {a["tiempo"]:5.1f} | '
                  f'{b["area_hojas"]/1e6:7.2f} {b["hojas"]:5.1f} {b["aprov"]:6.3f} {b["merma"]:6.3f} {b["pend"]:4.1f} {b["tiempo"]:5.1f} | {r["ref"]}')
            grp = "real" if r["case"].startswith(("real", "demo")) else ("perf" if r["case"].startswith("perf") else "esp")
            for v in ("mio", "ag"):
                tot[(grp, v, "m2")] += r[v]["area_hojas"] / 1e6
                tot[(grp, v, "pend")] += r[v]["pend"]
                if grp == "perf":
                    tot[(grp, v, "opt")] += sum(1 for _ in [0] if r[v]["hojas"] <= r["ref"] + 1e-9)
                    tot[(grp, v, "hojas")] += r[v]["hojas"]; tot[(grp, "ideal", "hojas")] += r["ref"] / 2
            if r["ref"] and grp == "real":
                for v in ("mio", "ag"):
                    tot[("lb", v, "m2")] += r[v]["area_hojas"] / 1e6
                tot[("lb", "cota", "m2")] += r["ref"]
        for k in sorted(tot): print(k, round(tot[k], 3))
