"""RNF-04: validación geométrica independiente de cada patrón de corte.

Se ejecuta sobre cada hoja antes de entregar un resultado; si detecta una
violación, la corrida se bloquea (excepción) en lugar de emitir un plano
inválido. Verifica:

* piezas dentro del área neta útil (refilado + kerf respecto al borde),
* separación ≥ kerf entre piezas (sin solapamientos),
* suma de áreas ≤ área neta útil,
* rotación prohibida en hojas con veta direccional (RN-02),
* dimensiones colocadas = dimensiones nominales (o permutadas si rotada),
* retazos dentro de la hoja y separados de piezas y otros retazos por el kerf,
* corte en guillotina factible incluyendo los retazos cuando corresponde.
"""
from __future__ import annotations

TOL = 1e-6


class LayoutError(AssertionError):
    pass


def _is_guillotine(rects: list[tuple], x0: float, y0: float, x1: float, y1: float,
                   depth: int = 0, kerf: float = 0.0) -> bool:
    if len(rects) <= 1:
        return True
    if depth > 400:
        return False
    for axis in (0, 1):
        # cortes candidatos: bordes finales de cada pieza (los cortes pasan por el kerf)
        edges = sorted({r[axis] + r[axis + 2] for r in rects})
        for c in edges:
            lo = [r for r in rects if r[axis] + r[axis + 2] <= c + TOL]
            hi = [r for r in rects if r[axis] >= c + kerf - TOL]
            if lo and hi and len(lo) + len(hi) == len(rects):
                if axis == 0:
                    valid = (_is_guillotine(lo, x0, y0, c, y1, depth + 1, kerf)
                             and _is_guillotine(hi, c + kerf, y0, x1, y1, depth + 1, kerf))
                else:
                    valid = (_is_guillotine(lo, x0, y0, x1, c, depth + 1, kerf)
                             and _is_guillotine(hi, x0, c + kerf, x1, y1, depth + 1, kerf))
                if valid:
                    return True
    return False


def _separated(a: dict, b: dict, kerf: float) -> bool:
    sep_x = max(b["x"] - (a["x"] + a["w"]), a["x"] - (b["x"] + b["w"]))
    sep_y = max(b["y"] - (a["y"] + a["h"]), a["y"] - (b["y"] + b["h"]))
    return sep_x >= kerf - TOL or sep_y >= kerf - TOL


def validate_sheet(sheet: dict) -> list[str]:
    errs: list[str] = []
    W, H, k, t = sheet["w"], sheet["h"], sheet["kerf"], sheet["trim"]
    lo_x, lo_y, hi_x, hi_y = t + k, t + k, W - t - k, H - t - k
    pls = sheet["placements"]
    total = 0.0
    for i, p in enumerate(pls):
        name = f"pieza {i + 1} ({p['order_number']})"
        if p["w"] <= 0 or p["h"] <= 0:
            errs.append(f"{name} dimensiones no positivas")
        if p["x"] < lo_x - TOL or p["y"] < lo_y - TOL or p["x"] + p["w"] > hi_x + TOL or p["y"] + p["h"] > hi_y + TOL:
            errs.append(f"{name} fuera del área útil")
        nominal = (p["nominal_w"], p["nominal_h"])
        placed = (p["w"], p["h"])
        if p["rotated"]:
            if sheet["directional"]:
                errs.append(f"{name} rotada en hoja con veta direccional (RN-02)")
            if abs(placed[0] - nominal[1]) > TOL or abs(placed[1] - nominal[0]) > TOL:
                errs.append(f"{name} dimensiones rotadas inconsistentes")
        elif abs(placed[0] - nominal[0]) > TOL or abs(placed[1] - nominal[1]) > TOL:
            errs.append(f"{name} dimensiones inconsistentes")
        total += p["w"] * p["h"]
    for i in range(len(pls)):
        a = pls[i]
        for j in range(i + 1, len(pls)):
            b = pls[j]
            if not _separated(a, b, k):
                errs.append(f"piezas {i + 1} y {j + 1} solapadas o sin separación de kerf")
    net = max(0.0, hi_x - lo_x) * max(0.0, hi_y - lo_y)
    if total > net + TOL:
        errs.append("la suma de áreas de piezas excede el área neta útil")
    offcuts = sheet.get("offcuts", [])
    for oi, o in enumerate(offcuts):
        if o["w"] <= 0 or o["h"] <= 0:
            errs.append(f"retazo {oi + 1} dimensiones no positivas")
        if (o["x"] < lo_x - TOL or o["y"] < lo_y - TOL
                or o["x"] + o["w"] > hi_x + TOL or o["y"] + o["h"] > hi_y + TOL):
            errs.append(f"retazo {oi + 1} fuera del área útil")
        for i, p in enumerate(pls):
            if not _separated(o, p, k):
                errs.append(f"retazo {oi + 1} solapa con pieza {i + 1} o sin separación de kerf")
        for oj, other in enumerate(offcuts[oi + 1:], start=oi + 2):
            if not _separated(o, other, k):
                errs.append(f"retazos {oi + 1} y {oj} solapados o sin separación de kerf")
    if total + sum(o["w"] * o["h"] for o in offcuts) > net + TOL:
        errs.append("la suma de áreas de piezas y retazos excede el área neta útil")
    if sheet.get("cut_mode") == "guillotina":
        rects = [(p["x"], p["y"], p["w"], p["h"]) for p in pls + offcuts]
        if not _is_guillotine(rects, 0, 0, W, H, kerf=k):
            errs.append("el patrón no es cortable en guillotina")
    return errs


def assert_valid(sheet: dict) -> None:
    errs = validate_sheet(sheet)
    if errs:
        raise LayoutError(f"Hoja {sheet.get('sheet_id')}: " + "; ".join(errs))
