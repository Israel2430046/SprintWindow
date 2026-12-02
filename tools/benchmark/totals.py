import json,statistics as st
from collections import defaultdict
LB={"real0":34.34,"real1":32.74,"real2":38.70,"real3":37.24,"real4":64.04,"real5":98.51}
for pre in ("g","l"):
    R={v:[json.loads(l) for l in open(f"{pre}_{v}.jsonl")] for v in ("mio","ag")}
    print("=== modo",pre)
    for v,rs in R.items():
        real=[r for r in rs if r["case"].startswith(("real","demo"))]
        perf=[r for r in rs if r["case"].startswith("perf")]
        esp=[r for r in rs if not r["case"].startswith(("real","demo","perf"))]
        ns=len({r["seed"] for r in rs})
        m2=sum(r["area_hojas"] for r in real)/1e6/ns
        pz=sum(r["area_piezas"] for r in real)/1e6/ns
        lbm=sum(r["area_hojas"] for r in real if r["case"] in LB)/1e6/ns
        opt=sum(r["hojas"]<=r["ref"] for r in perf); 
        z=sum(r["hojas"]<=r["ref"] and r["kerf"]==0 and r["merma"]<1e-9 for r in perf)
        hj=sum(r["hojas"] for r in perf)/ns; ideal=sum(r["ref"] for r in perf)/ns
        tm=st.mean(r["tiempo"] for r in real)
        worse=sum(1 for c in {r["case"] for r in real} if st.mean(x["area_hojas"] for x in real if x["case"]==c) > st.mean(x["base_area"] for x in real if x["case"]==c)+1)
        mvar=defaultdict(list)
        for r in real: mvar[r["case"]].append(r["area_hojas"])
        spread=st.mean((max(v)-min(v))/min(v) for v in mvar.values())
        print(f"{v:5s} real: m2={m2:.2f} aprov_global={pz/m2:.4f} merma_media={st.mean(r['merma'] for r in real):.4f} pend={sum(r['pend'] for r in real)/ns:.0f} t={tm:.1f}s dispersion_semillas={spread*100:.1f}% | LB0-5: {lbm:.2f} vs {sum(LB.values()):.2f} (+{(lbm/sum(LB.values())-1)*100:.1f}%) | perf: optimos {opt}/{len(perf)} merma0 {z} hojas {hj:.0f}/{ideal:.0f} | esp m2={sum(r['area_hojas'] for r in esp)/1e6/ns:.2f}")
