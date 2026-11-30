"""RN-03: refilado más un kerf, simétricos en los cuatro bordes."""
import copy
import random

import pytest

from app.db import DEFAULT_SETTINGS
from app.engine.decoder import piece_fits_lot
from app.engine.model import ProcessParams, SheetLot
from app.engine.optimizer import optimize
from app.engine.packers import GuillotineBin
from app.engine.validation import validate_sheet


def one_piece(mode, kerf=3, width=400, height=300, quantity=1):
    order = dict(id=1, order_number="BORDE", client="", blind_type="manual", quantity=1,
                 color="Blanco", texture="Liso", thickness=3, priority="Normal", queue_pos=0,
                 cut_pieces={}, manual_pieces=[dict(nombre="P", ancho=width, alto=height, cantidad=quantity)])
    lot = dict(id=1, code="HOJA", width=1000, height=1000, thickness=3, color="Blanco", texture="Liso",
               directional=True, is_offcut=False, quantity=1, unit_cost=None)
    settings = copy.deepcopy(DEFAULT_SETTINGS)
    settings["proceso"].update(modo_corte=mode, kerf_mm=kerf, refilado_mm=10,
                               retazo_min_largo_mm=20, retazo_min_ancho_mm=20)
    return optimize([order], [lot], settings, "BORDE", use_ga=False)


@pytest.mark.parametrize("mode", ["libre", "guillotina"])
@pytest.mark.parametrize("kerf", [0, 0.5, 3, 5])
def test_pieces_and_offcuts_use_the_same_four_edge_limits(mode, kerf):
    sheet = one_piece(mode, kerf)["hojas"][0]
    assert sheet["offcuts"]
    margin = 10 + kerf
    for r in sheet["placements"] + sheet["offcuts"]:
        gaps = [r["x"], r["y"], sheet["w"] - r["x"] - r["w"], sheet["h"] - r["y"] - r["h"]]
        assert min(gaps) >= margin - 1e-6
    # Si existen retazos que alcanzan un borde, llegan exactamente al límite.
    assert max(r["x"] + r["w"] for r in sheet["offcuts"]) == pytest.approx(1000 - margin)
    assert max(r["y"] + r["h"] for r in sheet["offcuts"]) == pytest.approx(1000 - margin)


@pytest.mark.parametrize("side", ["izquierda", "derecha", "arriba", "abajo"])
def test_validator_rejects_the_same_border_intrusion_on_all_sides(side):
    sheet = one_piece("libre")["hojas"][0]
    rectangles = {
        "izquierda": dict(x=10, y=500, w=100, h=100),
        "derecha": dict(x=890, y=500, w=100, h=100),
        "arriba": dict(x=500, y=10, w=100, h=100),
        "abajo": dict(x=500, y=890, w=100, h=100),
    }
    sheet["offcuts"] = [rectangles[side]]
    assert any("retazo 1 fuera del área útil" in e for e in validate_sheet(sheet))


@pytest.mark.parametrize("mode", ["libre", "guillotina"])
def test_full_usable_piece_fits_without_a_third_border_kerf(mode):
    # 1000 - 2*(10+3) = 974. No se debe descontar un tercer kerf.
    m = one_piece(mode, width=974, height=974)["metricas"]
    assert m["piezas_colocadas"] == 1 and m["piezas_pendientes"] == 0
    assert m["area_retazos"] == 0
    assert m["merma"] == pytest.approx(1 - 974 * 974 / 1000000)


def test_piece_fit_limit_is_exact_and_symmetric_in_width_and_height():
    lot = SheetLot(1, "HOJA", 1220, 2440, 3, "Blanco", "Liso", True, False, 1)
    pp = ProcessParams(kerf=3, trim=10)
    assert piece_fits_lot(1194, 2414, lot, pp)
    assert not piece_fits_lot(1194.1, 2414, lot, pp)
    assert not piece_fits_lot(1194, 2414.1, lot, pp)


def test_guillotine_exact_children_do_not_need_another_border_kerf():
    # Área útil 974x974: dos piezas de 485.5 más un único corte de 3 mm
    # por eje. Las cuatro deben caber, aunque los hijos ya tengan bordes cortados.
    m = one_piece("guillotina", width=485.5, height=485.5, quantity=4)["metricas"]
    assert m["piezas_colocadas"] == 4 and m["piezas_pendientes"] == 0
    assert m["area_retazos"] == 0
    assert m["merma"] == pytest.approx(1 - 4 * 485.5 * 485.5 / 1000000)


def replay_guillotine_cuts(W, H, cuts, kerf):
    """Ejecutor independiente: cada franja debe atravesar una sección completa."""
    sections = [(0.0, 0.0, W, H)]
    for cx, cy, cw, ch in cuts:
        for i, (x, y, w, h) in enumerate(sections):
            horizontal = (abs(cx-x) < 1e-6 and abs(cw-w) < 1e-6
                          and cy > y + 1e-6 and cy + ch <= y + h + 1e-6)
            vertical = (abs(cy-y) < 1e-6 and abs(ch-h) < 1e-6
                        and cx > x + 1e-6 and cx + cw <= x + w + 1e-6)
            if horizontal:
                assert 0 <= ch <= kerf + 1e-6
                children = [(x, y, w, cy-y), (x, cy+ch, w, y+h-cy-ch)]
            elif vertical:
                assert 0 <= cw <= kerf + 1e-6
                children = [(x, y, cx-x, h), (cx+cw, y, x+w-cx-cw, h)]
            else:
                continue
            sections.pop(i)
            sections.extend(r for r in children if r[2] > 1e-6 and r[3] > 1e-6)
            break
        else:
            pytest.fail(f"Corte que no atraviesa una sección disponible: {(cx,cy,cw,ch)}")
    return sections


@pytest.mark.parametrize("kerf", [0, 0.5, 3, 5])
def test_guillotine_cut_sequence_and_area_conservation(kerf):
    rng = random.Random(720)
    b = GuillotineBin(974, 1974, kerf=kerf)
    placed = []
    for _ in range(80):
        w, h = rng.randint(30, 600) / 2, rng.randint(30, 900) / 2
        pos = b.insert(w + kerf, h + kerf)
        if pos is not None:
            placed.append((*pos, w, h))
    sections = replay_guillotine_cuts(b.W, b.H, b.cuts, kerf)
    normalize = lambda rs: sorted(tuple(round(v, 6) for v in r) for r in rs)
    assert normalize(sections) == normalize(placed + b.free_rects())
    nonempty_cuts = [r for r in b.cuts if r[2] > 1e-6 and r[3] > 1e-6]
    regions = placed + b.free_rects() + nonempty_cuts
    assert sum(r[2] * r[3] for r in regions) == pytest.approx(b.W * b.H)
    for i, a in enumerate(regions):
        for c in regions[i+1:]:
            assert not (a[0] < c[0]+c[2]-1e-6 and c[0] < a[0]+a[2]-1e-6
                        and a[1] < c[1]+c[3]-1e-6 and c[1] < a[1]+a[3]-1e-6)


def test_guillotine_small_edge_remainder_is_not_charged_twice():
    b = GuillotineBin(100, 100, kerf=3)
    assert b.insert(98+3, 95+3) == (0, 0)
    # La franja vertical consume sólo los 2 mm aún existentes, sin inventar área.
    assert sum(w*h for _, _, w, h in b.cuts) + 98*95 + sum(w*h for _, _, w, h in b.free) == 10000
    replay_guillotine_cuts(100, 100, b.cuts, 3)
