"""Pruebas del motor: geometría, reglas de negocio, operadores genéticos y rendimiento."""
import random
import time

import pytest

from app.engine.decoder import Decoded, Decoder
from app.engine.ga import mutate, order_crossover, pmx_crossover, run_ga, seed_chromosomes
from app.engine.model import GAParams, MaterialKey, Piece, ProcessParams, SheetLot, Subproblem
from app.engine.optimizer import optimize
from app.engine.packers import GuillotineBin, MaxRectsBin, extract_offcuts
from app.engine.validation import _is_guillotine, validate_sheet


def make_sub(n_orders=20, per=5, directional=False, seed=0, lots=None):
    rng = random.Random(seed)
    pieces = []
    for o in range(n_orders):
        w, h = rng.choice([(89, 1800), (600, 1500), (900, 1200), (300, 700), (1200, 400), (450, 450)])
        for _ in range(per):
            pieces.append(Piece(len(pieces), o, f"O{o}", "c", "vertical", "p", w, h, not directional, o,
                                3.0 if o % 7 == 0 else 1.0, "K"))
    lots = lots or [SheetLot(1, "A", 1220, 2440, 3, "b", "l", directional, False, 40),
                    SheetLot(2, "B", 1500, 3000, 3, "b", "l", directional, False, 10),
                    SheetLot(3, "R", 800, 900, 3, "b", "l", directional, True, 3)]
    return Subproblem(MaterialKey.of("b", "l", 3), pieces, lots, directional)


def sheets_of(sub, pp, chrom=None):
    dec = Decoder(sub, pp)
    chrom = chrom or seed_chromosomes(sub, pp.tolerance_window)[0]
    res = dec.decode(chrom, finalize=True)
    out = []
    for ps in dec.to_sheets(res):
        pls = []
        for pl in ps.placements:
            pc = sub.pieces[pl.piece_uid]
            pls.append({"order_number": pc.order_number, "x": pl.x, "y": pl.y, "w": pl.w, "h": pl.h,
                        "rotated": pl.rotated, "nominal_w": pc.w, "nominal_h": pc.h})
        out.append({"sheet_id": ps.lot.code, "w": ps.lot.w, "h": ps.lot.h, "kerf": pp.kerf, "trim": pp.trim,
                    "directional": ps.lot.directional, "cut_mode": pp.cut_mode, "placements": pls,
                    "offcuts": [{"x": r[0], "y": r[1], "w": r[2], "h": r[3]} for r in ps.offcuts]})
    return res, out


# ------------------------------------------------------------- empaquetadores
@pytest.mark.parametrize("cls", [GuillotineBin, MaxRectsBin])
def test_packer_no_overlap_random(cls):
    rng = random.Random(42)
    for _ in range(30):
        b = cls(1000, 2000)
        placed = []
        for _ in range(60):
            w, h = rng.randint(20, 400), rng.randint(20, 600)
            pos = b.insert(w, h)
            if pos:
                placed.append((pos[0], pos[1], w, h))
        for i, a in enumerate(placed):
            assert a[0] >= -1e-9 and a[1] >= -1e-9 and a[0] + a[2] <= 1000 + 1e-6 and a[1] + a[3] <= 2000 + 1e-6
            for c in placed[i + 1:]:
                assert not (a[0] < c[0] + c[2] - 1e-6 and c[0] < a[0] + a[2] - 1e-6
                            and a[1] < c[1] + c[3] - 1e-6 and c[1] < a[1] + a[3] - 1e-6)
        if cls is GuillotineBin:
            assert _is_guillotine(placed, 0, 0, 1000, 2000)


def test_offcuts_do_not_overlap_maxrects():
    b = MaxRectsBin(1000, 1000)
    b.insert(400, 300)
    b.insert(200, 700)
    offs = extract_offcuts(b.free_rects(), 200, 100, disjoint=False)
    assert offs
    for i, a in enumerate(offs):
        for c in offs[i + 1:]:
            assert not (a[0] < c[0] + c[2] and c[0] < a[0] + a[2] and a[1] < c[1] + c[3] and c[1] < a[1] + a[3])


# ----------------------------------------------------- reglas de negocio
@pytest.mark.parametrize("mode", ["guillotina", "libre"])
@pytest.mark.parametrize("directional", [False, True])
def test_layouts_valid_kerf_trim_rotation(mode, directional):
    """RN-02, RN-03, RN-05 y RNF-04 sobre soluciones del AG."""
    sub = make_sub(directional=directional, seed=3)
    pp = ProcessParams(cut_mode=mode, kerf=4, trim=12)
    res = run_ga(sub, pp, GAParams(population=20, max_generations=15, time_limit_s=10, seed=1))
    dec = Decoder(sub, pp)
    for ps in dec.to_sheets(res.decoded):
        sheet = {"sheet_id": ps.lot.code, "w": ps.lot.w, "h": ps.lot.h, "kerf": pp.kerf, "trim": pp.trim,
                 "directional": ps.lot.directional, "cut_mode": mode,
                 "offcuts": [{"x": r[0], "y": r[1], "w": r[2], "h": r[3]} for r in ps.offcuts],
                 "placements": [{"order_number": "x", "x": p.x, "y": p.y, "w": p.w, "h": p.h, "rotated": p.rotated,
                                 "nominal_w": sub.pieces[p.piece_uid].w, "nominal_h": sub.pieces[p.piece_uid].h}
                                for p in ps.placements]}
        assert validate_sheet(sheet) == []
        if directional:
            assert not any(p.rotated for p in ps.placements)


def test_validator_detects_overlap_and_kerf():
    base = {"sheet_id": "T", "w": 1000, "h": 1000, "kerf": 3, "trim": 10, "directional": True, "cut_mode": "libre",
            "offcuts": []}
    p = lambda x, y, w, h, rot=False: {"order_number": "o", "x": x, "y": y, "w": w, "h": h, "rotated": rot,
                                       "nominal_w": h if rot else w, "nominal_h": w if rot else h}
    ok = dict(base, placements=[p(13, 13, 100, 100), p(116, 13, 100, 100)])
    assert validate_sheet(ok) == []
    tight = dict(base, placements=[p(13, 13, 100, 100), p(114, 13, 100, 100)])     # 1 mm < kerf
    assert any("kerf" in e for e in validate_sheet(tight))
    outside = dict(base, placements=[p(5, 13, 100, 100)])
    assert any("fuera" in e for e in validate_sheet(outside))
    rotated = dict(base, placements=[p(13, 13, 200, 100, rot=True)])
    assert any("RN-02" in e for e in validate_sheet(rotated))
    non_guillotine = dict(base, cut_mode="guillotina", directional=False, placements=[
        p(13, 13, 600, 200), p(616, 13, 200, 600), p(416, 416, 600, 200), p(13, 216, 200, 600), p(216, 216, 197, 197)])
    assert any("guillotina" in e for e in validate_sheet(non_guillotine))


def test_material_homogeneity_partition():
    """RN-01 / RF-07: nunca se asigna una pieza a una hoja de otro color/textura/espesor."""
    lots = [
        {"id": 1, "code": "B", "height": 2440, "width": 1220, "thickness": 3, "color": "Blanco", "texture": "Liso",
         "directional": False, "is_offcut": False, "quantity": 5, "unit_cost": 100},
        {"id": 2, "code": "N", "height": 2440, "width": 1220, "thickness": 3, "color": "Nogal", "texture": "Veta",
         "directional": True, "is_offcut": False, "quantity": 5, "unit_cost": 100},
        {"id": 3, "code": "B4", "height": 2440, "width": 1220, "thickness": 4, "color": "Blanco", "texture": "Liso",
         "directional": False, "is_offcut": False, "quantity": 5, "unit_cost": 100},
    ]
    o = lambda i, c, t, th: {"id": i, "order_number": f"O{i}", "client": "", "blind_type": "vertical", "width": 900,
                             "height": 1500, "quantity": 1, "color": c, "texture": t, "thickness": th,
                             "priority": "Normal", "queue_pos": i, "manual_pieces": None, "cut_pieces": {}}
    orders = [o(1, "blanco ", "LISO", 3), o(2, "Nogal", "Veta", 3), o(3, "Blanco", "Liso", 4), o(4, "Rojo", "Liso", 3)]
    settings = __import__("app.db", fromlist=["DEFAULT_SETTINGS"]).DEFAULT_SETTINGS
    res = optimize(orders, lots, settings, "T", use_ga=False)
    lot_by_id = {l["id"]: l for l in lots}
    ord_by_id = {x["id"]: x for x in orders}
    for s in res["hojas"]:
        lot = lot_by_id[s["lot_id"]]
        for p in s["placements"]:
            od = ord_by_id[p["order_id"]]
            assert od["color"].strip().lower() == lot["color"].lower()
            assert od["texture"].strip().lower() == lot["texture"].lower()
            assert od["thickness"] == lot["thickness"]
    estados = {x["order_number"]: x["estado"] for x in res["ordenes"]}
    assert estados["O4"] == "pendiente"
    assert any("Sin hojas" in p["reason"] for p in res["pendientes"])


def test_offcuts_consumed_first():
    """RF-03: los retazos se abren antes que hojas nuevas."""
    sub = make_sub(n_orders=2, per=1, lots=[SheetLot(1, "A", 1220, 2440, 3, "b", "l", False, False, 5),
                                           SheetLot(2, "R", 1300, 1300, 3, "b", "l", False, True, 1)])
    sub.pieces[:] = [Piece(0, 0, "O0", "", "x", "p", 500, 500, True, 0, 1, "K")]
    res = Decoder(sub, ProcessParams()).decode([(0, False)])
    assert res.bins[0].lot.is_offcut


def test_fifo_queue_respected_in_baseline():
    """RN-04: la secuencia de hojas respeta el orden de la cola fuera de la ventana."""
    sub = make_sub(n_orders=12, per=4, seed=5)
    pp = ProcessParams(tolerance_window=0)
    res = run_ga(sub, pp, GAParams(population=20, max_generations=30, time_limit_s=10, seed=2))
    assert res.decoded.components["desplazamiento"] <= res.baseline.components["desplazamiento"] + 5


def test_ga_never_worse_than_baseline():
    sub = make_sub(seed=9)
    pp = ProcessParams()
    res = run_ga(sub, pp, GAParams(population=24, max_generations=40, time_limit_s=10, seed=4))
    assert res.decoded.fitness <= res.baseline.fitness + 1e-9
    assert res.history == sorted(res.history, reverse=True)      # el mejor nunca empeora (elitismo)


# --------------------------------------------------------------- operadores
@pytest.mark.parametrize("cx", [order_crossover, pmx_crossover])
def test_crossover_preserves_permutation(cx):
    rng = random.Random(7)
    n = 50
    for _ in range(200):
        p1 = [(i, rng.random() < .5) for i in rng.sample(range(n), n)]
        p2 = [(i, rng.random() < .5) for i in rng.sample(range(n), n)]
        child = cx(p1, p2, rng)
        assert sorted(g[0] for g in child) == list(range(n))


def test_mutation_respects_grain():
    rng = random.Random(1)
    rot = [False] * 30
    c = [(i, False) for i in range(30)]
    for _ in range(500):
        c = mutate(c, rot, rng)
        assert sorted(g[0] for g in c) == list(range(30))
        assert not any(g[1] for g in c)


# --------------------------------------------------------------- rendimiento
def test_performance_200_pieces_50_sheets():
    """RNF-01: ≤ 30 s para 200 piezas y 50 hojas en inventario."""
    sub = make_sub(n_orders=40, per=5, seed=11)
    assert len(sub.pieces) == 200 and sum(l.quantity for l in sub.lots) >= 50
    t = time.perf_counter()
    res = run_ga(sub, ProcessParams(), GAParams(time_limit_s=25, seed=1))
    assert time.perf_counter() - t <= 30
    assert not res.decoded.unplaced


@pytest.mark.parametrize("mode", ["guillotina", "libre"])
@pytest.mark.parametrize("directional", [False, True])
def test_polish_never_worse_and_valid(mode, directional):
    """La búsqueda local por hoja conserva piezas, reglas y nunca sube la merma."""
    sub = make_sub(directional=directional, seed=5)
    pp = ProcessParams(cut_mode=mode, kerf=3, trim=10)
    dec = Decoder(sub, pp)
    chrom = seed_chromosomes(sub, pp.tolerance_window)[0]
    raw = dec.decode(chrom, finalize=False)
    dec._downsize(raw.bins, {l.lot_id: 0 for l in sub.lots})   # mismas hojas que finalize
    before = [(sorted(t[0] for t in b.placed), dec._waste(b)) for b in raw.bins]
    dec._polish(raw.bins)
    for (uids, w0), b in zip(before, raw.bins):
        assert sorted(t[0] for t in b.placed) == uids
        assert dec._waste(b) <= w0 + 1e-6
    _res, sheets = sheets_of(sub, pp, chrom)
    for s in sheets:
        assert validate_sheet(s) == []


# ------------------------------------------------- regresiones de la auditoría
def _four_piece_sub():
    lot = SheetLot(1, "A", 1220, 2440, 3, "b", "l", False, False, 40)
    pieces = [Piece(i, 0, "O", "", "x", "p", 580, 1200, True, 0, 1, "K") for i in range(4)]
    return Subproblem(MaterialKey.of("b", "l", 3), pieces, [lot], False), lot


def test_fitness_never_rewards_extra_sheets():
    """Las mismas piezas en más hojas deben costar más (antes F bajaba de 0.06 a -0.25)."""
    sub, lot = _four_piece_sub()
    dec = Decoder(sub, ProcessParams())
    fits = []
    for k in (1, 2, 4):
        bins = [dec._new_bin(lot, i + 1) for i in range(k)]
        for i in range(4):
            x, y = bins[i % k].packer.insert(583, 1203)
            bins[i % k].placed.append((i, x, y, 580, 1200, False))
        res = Decoded(bins, [])
        dec._evaluate(res)
        fits.append(res.fitness)
    assert fits[0] < fits[1] < fits[2]


def test_fitness_never_trades_a_pending_piece_for_a_sheet():
    sub, lot = _four_piece_sub()
    sub.pieces.append(Piece(4, 0, "O", "", "x", "p", 50, 50, True, 0, 1, "K"))
    dec = Decoder(sub, ProcessParams())
    full = dec.decode([(i, False) for i in range(5)])
    part = dec.decode([(i, False) for i in range(4)])
    assert not full.unplaced and len(full.bins) == 2 and len(part.bins) == 1
    omitted = Decoded(part.bins, [4])
    dec._evaluate(omitted)
    assert full.fitness < omitted.fitness


@pytest.mark.parametrize("mode", ["guillotina", "libre"])
def test_offcuts_keep_kerf_and_are_cuttable(mode):
    """El retazo que reingresa a inventario mide lo que realmente sale de la sierra (RN-03/05/06)."""
    rng = random.Random(0)
    for _ in range(40):
        sub, _lot = _four_piece_sub()
        sub.pieces[:] = [Piece(i, 0, "O", "", "x", "p", rng.randint(8, 60) * 10, rng.randint(8, 100) * 10,
                               True, 0, 1, "K") for i in range(25)]
        chrom = [(i, False) for i in range(25)]
        rng.shuffle(chrom)
        _res, sheets = sheets_of(sub, ProcessParams(cut_mode=mode), chrom)
        for s in sheets:
            assert validate_sheet(s) == []
            for o in s["offcuts"]:
                for p in s["placements"]:
                    assert max(p["x"] - o["x"] - o["w"], o["x"] - p["x"] - p["w"],
                               p["y"] - o["y"] - o["h"], o["y"] - p["y"] - p["h"]) >= 3 - 1e-6


@pytest.mark.parametrize("mode", ["guillotina", "libre"])
def test_ruin_recreate_keeps_pieces_and_stock(mode):
    """Cada vecino conserva todas las piezas, sin duplicar, y no excede existencias."""
    sub = make_sub(seed=4, lots=[SheetLot(1, "A", 1220, 2440, 3, "b", "l", False, False, 9),
                                 SheetLot(2, "B", 1500, 3000, 3, "b", "l", False, False, 3),
                                 SheetLot(3, "R", 800, 900, 3, "b", "l", False, True, 2)])
    dec = Decoder(sub, ProcessParams(cut_mode=mode))
    rng = random.Random(2)
    cur = dec.decode(seed_chromosomes(sub, 2)[0])
    for _ in range(60):
        cur = dec.ruin_recreate(cur, rng)
        assert sorted([t[0] for b in cur.bins for t in b.placed] + cur.unplaced) == list(range(len(sub.pieces)))
        assert min(dec._stock(cur.bins).values()) >= 0


def test_ga_does_not_use_more_material_than_fifo():
    """Caso real de la auditoría: el AG pasaba de 8 a 10 hojas reportando 'menos merma'."""
    pieces = []
    for rank, (w, h, q) in enumerate([(89, 1630, 16), (990, 50, 9), (770, 750, 3), (89, 1180, 26)]):
        for _ in range(q):
            pieces.append(Piece(len(pieces), rank, f"O{rank}", "", "x", "p", w, h, False, rank, 1, "K"))
    lots = [SheetLot(1, "N1", 1220, 2440, 3, "n", "v", True, False, 15),
            SheetLot(2, "N2", 1220, 3000, 3, "n", "v", True, False, 10)]
    res = run_ga(Subproblem(MaterialKey.of("n", "v", 3), pieces, lots, True), ProcessParams(),
                 GAParams(time_limit_s=4, seed=1))
    area = lambda d: sum(b.lot.area for b in d.bins)
    assert area(res.decoded) <= area(res.baseline)
    assert area(res.decoded) <= 3 * 1220 * 2440          # 3 hojas chicas; el AG anterior abría 5


def _perfect_sub(kerf, trim):
    """Dos hojas de 1220×2440 partidas por completo en 13 piezas distintas: el óptimo son 2 hojas."""
    W, H = 1220 - 2 * trim - kerf, 2440 - 2 * trim - kerf
    sheet1 = [(500, 1000), (W - 500, 400), (W - 500, 600), (W, 300), (700, H - 1300), (W - 700, 500), (W - 700, H - 1800)]
    sheet2 = [(450, H), (W - 450, 800), (310, 900), (W - 760, 350), (W - 760, 550), (W - 450, H - 1700)]
    pieces = [Piece(i, i, f"O{i}", "", "manual", "p", w - kerf, h - kerf, True, i, 1.0, "K")
              for i, (w, h) in enumerate(sheet1 + sheet2)]
    lot = SheetLot(1, "A", 1220, 2440, 3, "b", "l", False, False, 10)
    return Subproblem(MaterialKey.of("b", "l", 3), pieces, [lot], False)


@pytest.mark.parametrize("mode", ["guillotina", "libre"])
@pytest.mark.parametrize("kerf,trim", [(0, 0), (3, 10)])
def test_reaches_the_zero_avoidable_waste_optimum(mode, kerf, trim):
    """Si existe el acomodo perfecto, se encuentra: merma 0 sin kerf/refilado, sólo esa pérdida con ellos."""
    sub = _perfect_sub(kerf, trim)
    pp = ProcessParams(cut_mode=mode, kerf=kerf, trim=trim, tolerance_window=20)
    res = run_ga(sub, pp, GAParams(time_limit_s=25, seed=1))
    assert len(res.decoded.bins) == 2 and not res.decoded.unplaced
    if kerf == 0:
        assert res.decoded.components["merma"] == pytest.approx(0, abs=1e-9)
        assert res.stop_reason == "optimo"


@pytest.mark.parametrize("mode", ["guillotina", "libre"])
@pytest.mark.parametrize("directional", [False, True])
def test_blocks_produce_valid_layouts(mode, directional, monkeypatch):
    """Los bloques conservan piezas, kerf, veta y guillotina aunque se roten o se disuelvan por falta de hojas."""
    monkeypatch.setattr("app.engine.decoder.P_BLOCKS", 1.0)
    sub = make_sub(seed=6, directional=directional, lots=[
        SheetLot(1, "A", 1220, 2440, 3, "b", "l", directional, False, 6),
        SheetLot(3, "R", 800, 900, 3, "b", "l", directional, True, 2)])
    pp = ProcessParams(cut_mode=mode)
    dec = Decoder(sub, pp)
    rng = random.Random(3)
    cur = dec.decode(seed_chromosomes(sub, 2)[0])
    for _ in range(40):
        cur = dec.ruin_recreate(cur, rng)
        assert sorted([t[0] for b in cur.bins for t in b.placed] + cur.unplaced) == list(range(len(sub.pieces)))
        assert min(dec._stock(cur.bins).values()) >= 0
        for ps in dec.to_sheets(cur):
            assert validate_sheet({
                "w": ps.lot.w, "h": ps.lot.h, "kerf": pp.kerf, "trim": pp.trim, "directional": directional,
                "cut_mode": mode, "offcuts": [],
                "placements": [{"order_number": "x", "x": p.x, "y": p.y, "w": p.w, "h": p.h, "rotated": p.rotated,
                                "nominal_w": sub.pieces[p.piece_uid].w, "nominal_h": sub.pieces[p.piece_uid].h}
                               for p in ps.placements]}) == []
