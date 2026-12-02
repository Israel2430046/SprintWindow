import json, sys, io
sys.path.insert(0, "mio/backend")
from app.render import render_sheet
from PIL import Image
for v in ("mio", "ag"):
    r = next(json.loads(l) for l in open(f"g_{v}.jsonl") if '"kerf_real_R"' in l and '"seed": 1' in l)
    for s in r["sheets"]:
        for p in s["placements"]: p.setdefault("blind_label", p.get("blind_type", ""))
        png = render_sheet(s, {"mio": "ELEGIDA", "ag": "ALTERNATIVA"}[v] + "-kerf_real", {o: i for i, o in enumerate(sorted({p["order_id"] for p in s["placements"]}))})
        im = Image.open(io.BytesIO(png)); im.thumbnail((1400, 1000)); im.save(f"plan_{v}_{s['seq']}.png")
        print(v, s["seq"], s["metrics"])
