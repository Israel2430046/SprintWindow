"""Casos de prueba comunes a ambas versiones, expresados como órdenes/lotes de la API."""
import random

# Cotas inferiores de Gilmore-Gomory (m², guillotina, kerf 3, refilado 10) calculadas en la auditoría.
LB = {"real0": 34.34, "real1": 32.74, "real2": 38.70, "real3": 37.24, "real4": 64.04, "real5": 98.51,
      "real6": 40.50, "real7": 30.89, "real8": 19.23}


def lot(i, code, w, h, color, tex, direc, qty, offcut=False):
    return {"id": i, "code": code, "width": w, "height": h, "thickness": 3.0, "color": color,
            "texture": tex, "directional": direc, "quantity": qty, "unit_cost": 1000,
            "is_offcut": offcut, "origin_run": None}


def manual(i, pieces, color="Blanco", tex="Liso", prio="Normal"):
    return {"id": i, "order_number": f"O{i:03d}", "client": "bench", "blind_type": "manual",
            "width": None, "height": None, "quantity": 1, "color": color, "texture": tex,
            "thickness": 3.0, "priority": prio, "queue_pos": i,
            "manual_pieces": [{"nombre": f"P{j}", "ancho": w, "alto": h, "cantidad": q}
                              for j, (w, h, q) in enumerate(pieces)], "cut_pieces": {}}


def typed(i, bt, w, h, q, color="Blanco", tex="Liso", prio="Normal"):
    return {"id": i, "order_number": f"O{i:03d}", "client": "bench", "blind_type": bt, "width": w,
            "height": h, "quantity": q, "color": color, "texture": tex, "thickness": 3.0,
            "priority": prio, "queue_pos": i, "manual_pieces": None, "cut_pieces": {}}


def demo():
    from app.demo import DEMO_LOTS, DEMO_ORDERS
    lots = [{**l, "id": i + 1} for i, l in enumerate(DEMO_LOTS)]
    orders = [{**o, "id": i + 1, "queue_pos": i, "cut_pieces": {}} for i, o in enumerate(DEMO_ORDERS)]
    return orders, lots


def realistic(seed, target, direc=False):
    """Mismo generador de la auditoría (real.py): pedidos con despiece real."""
    from app.despiece import explode
    rng = random.Random(1000 + seed)
    orders, n, o = [], 0, 0
    tex = "Veta" if direc else "Liso"
    while n < target:
        bt = rng.choice(["vertical", "enrollable", "enrollable", "panel_japones", "horizontal"])
        W = rng.randrange(600, 2401, 50); H = rng.randrange(800, 2301, 50); q = rng.randint(1, 4)
        if bt == "enrollable": W = min(W, 1150)
        if bt == "vertical": q = 1
        if bt == "horizontal": W = min(W, 1100); H = min(H, 1000); q = 1
        n += sum(p["cantidad"] for p in explode(bt, W, H, q))
        orders.append(typed(o + 1, bt, W, H, q, tex=tex)); o += 1
    if direc:
        lots = [lot(1, "A", 1220, 2440, "Blanco", tex, True, 60), lot(2, "B", 1220, 3000, "Blanco", tex, True, 40)]
    else:
        lots = [lot(1, "A", 1220, 2440, "Blanco", tex, False, 60), lot(2, "B", 1500, 3000, "Blanco", tex, False, 40)]
    return orders, lots


def _split(w, h, n, rng, mn):
    if n <= 1: return [(w, h)]
    opts = [a for a, L in ((0, w), (1, h)) if L >= 2 * mn]
    if not opts: return [(w, h)]
    ax = rng.choice(opts) if abs(w - h) < 200 else (0 if w > h and 0 in opts else (1 if 1 in opts else opts[0]))
    L = w if ax == 0 else h
    c = rng.randint(mn, L - mn); n1 = max(1, min(n - 1, round(n * c / L)))
    if ax == 0: return _split(c, h, n1, rng, mn) + _split(w - c, h, n - n1, rng, mn)
    return _split(w, c, n1, rng, mn) + _split(w, h - c, n - n1, rng, mn)


def perfect(seed, N, per, k, t):
    """N hojas 1220x2440 partidas por completo (guillotina): el óptimo son N hojas.
    Con kerf: las piezas se separan exactamente un kerf y respetan refilado+kerf al borde."""
    rng = random.Random(seed)
    dims = []
    for _ in range(N):
        dims += [(w - k, h - k) for w, h in _split(1220 - 2 * t - k, 2440 - 2 * t - k, per, rng, 83 + k)]
    dims = [(h, w) if rng.random() < .5 else (w, h) for w, h in dims]
    rng.shuffle(dims)
    orders = [manual(i + 1, [(float(w), float(h), 1)]) for i, (w, h) in enumerate(dims)]
    return orders, [lot(1, "A", 1220, 2440, "Blanco", "Liso", False, N + 10)]


def special():
    out = {}
    out["merma0_mixto"] = ([typed(1, "enrollable", 650, 1350, 1, tex="M0"), typed(2, "vertical", 790, 1240, 1, tex="M0"),
                            typed(3, "panel_japones", 1150, 1235, 1, tex="M0"), typed(4, "horizontal", 1230, 1302, 1, tex="M0"),
                            typed(5, "enrollable", 650, 470, 1, tex="M0")],
                           [lot(1, "M0", 1220, 2440, "Blanco", "M0", False, 5)], 0, 0)
    out["dibujo_P"] = ([typed(1, "enrollable", 640, 750, 2, tex="D"), typed(2, "panel_japones", 1170, 995, 1, tex="D"),
                        typed(3, "horizontal", 1230, 336, 1, tex="D")],
                       [lot(1, "D", 1220, 2440, "Blanco", "D", False, 3)], 0, 0)
    out["kerf_real_R"] = ([typed(1, "enrollable", 1224, 774, 1, tex="R"), typed(2, "panel_japones", 1141, 915, 1, tex="R"),
                           typed(3, "horizontal", 1204, 336, 1, tex="R")],
                          [lot(1, "R", 1220, 2440, "Blanco", "R", False, 3)], 3, 10)
    out["OP1007"] = ([manual(1, [(1600, 150, 2), (120, 300, 4)], tex="P")],
                     [lot(1, "P", 1220, 2440, "Blanco", "P", False, 3)], 3, 10)
    return out


def all_cases():
    """(nombre, orders, lots, kerf, trim, cota) — se construye dentro del proceso de cada versión."""
    c = []
    o, l = demo(); c.append(("demo", o, l, 3, 10, None))
    for s in range(9):
        o, l = realistic(s, [60, 120, 200][s % 3], direc=s >= 6); c.append((f"real{s}", o, l, 3, 10, LB.get(f"real{s}")))
    for s in range(20, 28):
        o, l = realistic(s, [60, 120, 200][s % 3], direc=s >= 26); c.append((f"real{s}", o, l, 3, 10, None))
    for s in (5, 6):
        for N, per in ((1, 10), (1, 20), (2, 8), (4, 6), (4, 12), (8, 8)):
            o, l = perfect(s, N, per, 0, 0); c.append((f"perf_k0_s{s}_N{N}p{per}", o, l, 0, 0, N))
        for N, per in ((1, 10), (4, 8), (8, 8)):
            o, l = perfect(s, N, per, 3, 10); c.append((f"perf_k3_s{s}_N{N}p{per}", o, l, 3, 10, N))
    for name, (o, l, k, t) in special().items():
        c.append((name, o, l, k, t, None))
    return c
