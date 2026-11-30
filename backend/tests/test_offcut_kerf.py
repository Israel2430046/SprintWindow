"""Regresión: un retazo debe poder separarse con el ancho de corte real."""
import copy

import pytest
from fastapi.testclient import TestClient

from app.db import DB, DEFAULT_SETTINGS
from app.engine.decoder import Decoder
from app.engine.model import MaterialKey, Piece, ProcessParams, SheetLot, Subproblem
from app.engine.optimizer import optimize
from app.engine.packers import GuillotineBin
from app.engine.validation import validate_sheet


def reference_case():
    order = dict(id=1, order_number="OP-1007", client="Referencia", blind_type="manual",
                 quantity=1, color="Blanco", texture="Liso", thickness=3, priority="Normal",
                 queue_pos=0, cut_pieces={}, manual_pieces=[
                     dict(nombre="T", ancho=120, alto=300, cantidad=4),
                     dict(nombre="C", ancho=150, alto=1600, cantidad=2)])
    lot = dict(id=1, code="PVC", width=1220, height=2440, thickness=3, color="Blanco",
               texture="Liso", directional=False, is_offcut=False, quantity=1, unit_cost=None)
    return order, lot


@pytest.mark.parametrize("mode", ["guillotina", "libre"])
@pytest.mark.parametrize("kerf", [0, 3, 5])
def test_recoverable_rectangles_have_cut_clearance(mode, kerf):
    order, lot = reference_case()
    settings = copy.deepcopy(DEFAULT_SETTINGS)
    settings["proceso"].update(modo_corte=mode, kerf_mm=kerf)
    result = optimize([order], [lot], settings, "REGRESION", use_ga=False)
    assert result["metricas"]["piezas_colocadas"] == 6
    assert result["metricas"]["piezas_pendientes"] == 0
    for sheet in result["hojas"]:
        assert validate_sheet(sheet) == []
        rects = sheet["placements"] + sheet["offcuts"]
        # Comprobación independiente: cada par conserva una franja de corte.
        for i, a in enumerate(rects):
            for b in rects[i + 1:]:
                gaps = [b["x"] - a["x"] - a["w"], a["x"] - b["x"] - b["w"],
                        b["y"] - a["y"] - a["h"], a["y"] - b["y"] - b["h"]]
                assert max(gaps) >= kerf - 1e-6
    m = result["metricas"]
    assert m["merma"] == pytest.approx((m["area_hojas"] - 624000 - m["area_retazos"]) / m["area_hojas"])


def test_cnc_reference_accounts_for_both_offcut_separation_cuts():
    # Mismas posiciones que la corrida original: C, C, T, T, T, T.
    sizes = [(150, 1600)] * 2 + [(120, 300)] * 4
    pieces = [Piece(i, 1, "OP-1007", "", "manual", "P", w, h, False, 0, 1, "P")
              for i, (w, h) in enumerate(sizes)]
    lot = SheetLot(1, "PVC", 1220, 2440, 3, "Blanco", "Liso", False, False, 1)
    dec = Decoder(Subproblem(MaterialKey.of("Blanco", "Liso", 3), pieces, [lot], False),
                  ProcessParams(cut_mode="libre"))
    result = dec.decode([(i, False) for i in range(6)])
    sheet = dec.to_sheets(result)[0]
    assert sorted((r[2], r[3]) for r in sheet.offcuts) == [(303, 811), (396, 300), (888, 2111)]
    # Además de separar retazos, se excluyen los 3 mm de kerf del borde
    # derecho e inferior, igual que en los bordes izquierdo y superior.
    assert sheet.offcut_area() == 888 * 2111 + 303 * 811 + 396 * 300 == 2239101
    assert (sheet.area - sheet.used_area() - sheet.offcut_area()) / sheet.area == pytest.approx(113699 / 2976800)


@pytest.mark.parametrize("W,H,pw,ph", [(100, 100, 20, 40), (100, 100, 40, 20)])
def test_guillotine_free_leaves_exclude_full_cut_strips(W, H, pw, ph):
    b = GuillotineBin(W, H, kerf=3)
    assert b.insert(pw + 3, ph + 3) == (0, 0)
    # Dos cortes completos, con el segundo sobre el hijo ya separado.
    if b.free[0][2] == W:
        cut_area = W * 3 + ph * 3
    else:
        cut_area = H * 3 + pw * 3
    assert sum(w * h for _, _, w, h in b.free) == W * H - pw * ph - cut_area


@pytest.mark.parametrize("mode", ["guillotina", "libre"])
def test_zero_kerf_exact_fill_still_has_zero_waste(mode):
    order, lot = reference_case()
    order["manual_pieces"] = [dict(nombre="P", ancho=500, alto=500, cantidad=4)]
    lot.update(width=1000, height=1000)
    settings = copy.deepcopy(DEFAULT_SETTINGS)
    settings["proceso"].update(modo_corte=mode, kerf_mm=0, refilado_mm=0)
    m = optimize([order], [lot], settings, "CERO", use_ga=False)["metricas"]
    assert m["piezas_colocadas"] == 4 and m["hojas"] == 1
    assert m["merma"] == 0 and m["aprovechamiento"] == 1


def test_validator_and_confirmation_reject_touching_offcuts(tmp_path, monkeypatch):
    import app.main as main
    database = DB(str(tmp_path / "regresion.db"))
    monkeypatch.setattr(main, "db", database)
    order, lot = reference_case()
    result = optimize([order], [lot], copy.deepcopy(DEFAULT_SETTINGS), "ANTIGUA", use_ga=False)
    sheet = result["hojas"][0]
    # Rectángulos válidos individualmente, pero imposibles de separar con 3 mm.
    sheet["offcuts"] = [dict(x=13, y=2000, w=300, h=200), dict(x=313, y=2000, w=300, h=200)]
    assert any("retazos 1 y 2" in e for e in validate_sheet(sheet))
    database.create_run("ANTIGUA")
    database.update_run("ANTIGUA", "simulada", result)
    with TestClient(main.app) as client:
        response = client.post("/api/runs/ANTIGUA/confirm")
    assert response.status_code == 409
    assert "vuelva a optimizar" in response.json()["detail"]
    assert database.get_run("ANTIGUA")["status"] == "simulada"
    assert database.list_lots() == []
