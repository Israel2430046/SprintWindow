"""Gráficas del reporte (modo guillotina, promedio de 3 semillas)."""
import json, statistics as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, ORANGE, GRAY, INK, MUTED, SURF = "#2a78d6", "#eb6834", "#8a8983", "#0b0b0b", "#52514e", "#ffffff"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": "#c9c8c2",
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False})
LB = {"real0": 34.34, "real1": 32.74, "real2": 38.70, "real3": 37.24, "real4": 64.04, "real5": 98.51}
R = {v: [json.loads(l) for l in open(f"g_{v}.jsonl")] for v in ("mio", "ag")}


def mean(v, case, key):
    return st.mean(r[key] for r in R[v] if r["case"] == case)


cases = [c for c in dict.fromkeys(r["case"] for r in R["mio"]) if c.startswith(("real", "demo"))]

# 1) Dumbbell: m² usados por caso
fig, ax = plt.subplots(figsize=(6.6, 5.2), dpi=200)
ys = range(len(cases))[::-1]
for y, c in zip(ys, cases):
    a, b = mean("mio", c, "area_hojas") / 1e6, mean("ag", c, "area_hojas") / 1e6
    ax.plot([a, b], [y, y], color="#d9d8d2", lw=2, zorder=1, solid_capstyle="round")
    ax.scatter([b], [y], s=34, color=ORANGE, zorder=3, edgecolor=SURF, linewidth=1.5)
    ax.scatter([a], [y], s=34, color=BLUE, zorder=3, edgecolor=SURF, linewidth=1.5)
    if c in LB:
        ax.scatter([LB[c]], [y], marker="|", s=90, color=INK, zorder=2)
    ax.text(max(a, b) * 1.03 + 1, y, f"+{(b / a - 1) * 100:.0f} %", va="center", fontsize=8, color=MUTED)
ax.set_yticks(list(ys), cases)
ax.set_xscale("log")
ax.set_xticks([5, 10, 20, 50, 100, 200], ["5", "10", "20", "50", "100", "200"])
ax.set_xlabel("m² de lámina consumidos (escala logarítmica)")
ax.grid(axis="x", color="#ecebe6", lw=0.8)
ax.set_axisbelow(True)
h = [plt.Line2D([], [], marker="o", ls="", color=BLUE, label="Versión elegida (memetico-merma)"),
     plt.Line2D([], [], marker="o", ls="", color=ORANGE, label="Versión alternativa"),
     plt.Line2D([], [], marker="|", ls="", color=INK, markersize=9, label="Cota inferior teórica")]
ax.legend(handles=h, loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=3, frameon=False, fontsize=8)
fig.tight_layout(); fig.savefig("fig_m2.png"); plt.close(fig)

# 2) La trampa de la merma neta: dos paneles, mismo orden de barras
tot = {}
for v in ("mio", "ag"):
    rr = [json.loads(l) for l in open(f"l_{v}.jsonl")]
    rr = [r for r in rr if r["case"].startswith(("real", "demo"))]
    tot[v] = (st.mean(r["merma"] for r in rr) * 100, sum(r["area_hojas"] for r in rr) / 1e6 / 2,
              sum(r["area_piezas"] for r in rr) / sum(r["area_hojas"] for r in rr) * 100)
fig, axs = plt.subplots(1, 3, figsize=(6.6, 2.3), dpi=200)
titles = ["Merma neta reportada (%)", "Lámina consumida (m²)", "Aprovechamiento real (%)"]
for i, ax in enumerate(axs):
    vals = [tot["mio"][i], tot["ag"][i]]
    bars = ax.bar([0, 1], vals, color=[BLUE, ORANGE], width=0.6)
    for x, v in zip([0, 1], vals):
        ax.text(x, v * 1.02, f"{v:.1f}" if i != 1 else f"{v:.0f}", ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_xticks([0, 1], ["Elegida", "Alternativa"])
    ax.set_title(titles[i], fontsize=8.5, color=INK, loc="left")
    ax.set_yticks([]); ax.spines["left"].set_visible(False)
    ax.set_ylim(0, max(vals) * 1.2)
fig.tight_layout(); fig.savefig("fig_trampa.png"); plt.close(fig)

# 3) Casos con óptimo conocido: hojas usadas / óptimas
perf = [c for c in dict.fromkeys(r["case"] for r in R["mio"]) if c.startswith("perf")]
ideal = sum(st.mean(r["ref"] for r in R["mio"] if r["case"] == c) for c in perf)
hm = sum(mean("mio", c, "hojas") for c in perf)
hp = sum(mean("ag", c, "hojas") for c in perf)
fig, ax = plt.subplots(figsize=(6.6, 1.6), dpi=200)
for y, (lab, v, col) in enumerate([("Alternativa", hp, ORANGE), ("Elegida", hm, BLUE), ("Óptimo", ideal, GRAY)]):
    ax.barh(y, v, color=col, height=0.6)
    ax.text(v + 1, y, f"{v:.0f} hojas", va="center", fontsize=8, color=INK)
ax.set_yticks([0, 1, 2], ["Alternativa", "Elegida", "Óptimo"])
ax.set_xticks([]); ax.spines["bottom"].set_visible(False)
ax.set_xlim(0, hp * 1.18)
ax.set_title("18 casos con solución perfecta conocida: hojas usadas (promedio de 3 semillas)", fontsize=8.5, color=INK, loc="left")
fig.tight_layout(); fig.savefig("fig_perf.png"); plt.close(fig)
print(tot, hm, hp, ideal)
