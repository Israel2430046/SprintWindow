"""Empaquetadores de una sola hoja (decodificadores constructivos).

Ambos reciben dimensiones de inserción w+kerf/h+kerf. Guillotina conserva
rectángulos físicos y aplica el kerf sólo al realizar cada corte. MaxRects usa
cajas infladas y padding virtual a derecha/abajo; el decodificador recorta los
sobrantes al área física útil. El margen exterior es simétrico: refilado + kerf.

* ``GuillotineBin``  – Guillotine Recursive Split. Cada corte atraviesa el
  rectángulo padre o un hijo ya separado de extremo a extremo (RN-05).
* ``MaxRectsBin``    – Bottom-Left-Fill sobre rectángulos libres maximales
  (anidamiento libre para router CNC).
"""
from __future__ import annotations

EPS = 1e-6

Rect = tuple  # (x, y, w, h)


class GuillotineBin:
    __slots__ = ("W", "H", "free", "kerf", "cuts")

    def __init__(self, W: float, H: float, kerf: float = 0.0):
        self.W = W
        self.H = H
        self.kerf = kerf
        self.cuts: list[Rect] = []  # franjas físicas, sin solaparse entre sí
        self.free: list[Rect] = [(0.0, 0.0, W, H)] if W > EPS and H > EPS else []

    def can_fit(self, w: float, h: float) -> bool:
        pw, ph = w - self.kerf, h - self.kerf
        for fx, fy, fw, fh in self.free:
            if pw > EPS and ph > EPS and fw + EPS >= pw and fh + EPS >= ph:
                return True
        return False

    def insert(self, w: float, h: float):
        """Recibe w+k/h+k; no vuelve a cobrar kerf en bordes ya cortados."""
        pw, ph = w - self.kerf, h - self.kerf
        if pw <= EPS or ph <= EPS:
            return None
        best_i = -1
        best_area = best_short = float("inf")
        for i, (fx, fy, fw, fh) in enumerate(self.free):
            if fw + EPS >= pw and fh + EPS >= ph:
                area = fw * fh - pw * ph        # Best Area Fit
                short = min(fw - pw, fh - ph)   # desempate: Best Short Side Fit
                if area < best_area - EPS or (abs(area - best_area) <= EPS and short < best_short):
                    best_i, best_area, best_short = i, area, short
        if best_i < 0:
            return None
        fx, fy, fw, fh = self.free.pop(best_i)
        # Un hijo ya está separado del resto de la hoja. Si la pieza ocupa
        # exactamente su ancho/alto, no hay otro corte sobre ese borde.
        # Si sobra menos de un kerf, la herramienta termina fuera del hijo:
        # sólo se pierde el material que aún existe dentro de esa sección.
        kw, kh = min(self.kerf, max(0.0, fw - pw)), min(self.kerf, max(0.0, fh - ph))
        used_w, used_h = pw + kw, ph + kh
        rw, bh = max(0.0, fw - used_w), max(0.0, fh - used_h)
        # Regla de partición "Maximizar área": se elige el corte que deja el
        # sobrante continuo más grande (favorece retazos recuperables, RN-06).
        horiz_best = max(fw * bh, rw * ph)  # corte horizontal a todo lo ancho
        vert_best = max(rw * fh, pw * bh)   # corte vertical a todo lo alto
        if horiz_best >= vert_best:
            bottom = (fx, fy + used_h, fw, bh)
            right = (fx + used_w, fy, rw, ph)
            if fh > ph + EPS:
                self.cuts.append((fx, fy + ph, fw, kh))
            if fw > pw + EPS:
                self.cuts.append((fx + pw, fy, kw, ph))
        else:
            right = (fx + used_w, fy, rw, fh)
            bottom = (fx, fy + used_h, pw, bh)
            if fw > pw + EPS:
                self.cuts.append((fx + pw, fy, kw, fh))
            if fh > ph + EPS:
                self.cuts.append((fx, fy + ph, pw, kh))
        for r in (bottom, right):
            if r[2] > EPS and r[3] > EPS:
                self.free.append(r)
        return fx, fy

    def merged_free(self) -> list[Rect]:
        """Compatibilidad: conserva las hojas físicas del árbol de cortes.

        No se unen sobrantes que proceden de cortes distintos, incluso si el
        kerf configurado es cero.
        """
        return list(self.free)

    def free_rects(self) -> list[Rect]:
        return list(self.free)


def merge_adjacent(rects: list[Rect]) -> list[Rect]:
    out = list(rects)
    changed = True
    while changed:
        changed = False
        for i in range(len(out)):
            a = out[i]
            for j in range(i + 1, len(out)):
                b = out[j]
                m = None
                if abs(a[1] - b[1]) <= EPS and abs(a[3] - b[3]) <= EPS:
                    if abs(a[0] + a[2] - b[0]) <= EPS:
                        m = (a[0], a[1], a[2] + b[2], a[3])
                    elif abs(b[0] + b[2] - a[0]) <= EPS:
                        m = (b[0], a[1], a[2] + b[2], a[3])
                elif abs(a[0] - b[0]) <= EPS and abs(a[2] - b[2]) <= EPS:
                    if abs(a[1] + a[3] - b[1]) <= EPS:
                        m = (a[0], a[1], a[2], a[3] + b[3])
                    elif abs(b[1] + b[3] - a[1]) <= EPS:
                        m = (a[0], b[1], a[2], a[3] + b[3])
                if m is not None:
                    out[i] = m
                    out.pop(j)
                    changed = True
                    break
            if changed:
                break
    return out


def _intersects(a: Rect, b: Rect) -> bool:
    return (a[0] < b[0] + b[2] - EPS and b[0] < a[0] + a[2] - EPS
            and a[1] < b[1] + b[3] - EPS and b[1] < a[1] + a[3] - EPS)


def _contains(a: Rect, b: Rect) -> bool:
    """¿a contiene a b?"""
    return (b[0] >= a[0] - EPS and b[1] >= a[1] - EPS
            and b[0] + b[2] <= a[0] + a[2] + EPS and b[1] + b[3] <= a[1] + a[3] + EPS)


def subtract_rect(free: list[Rect], used: Rect) -> list[Rect]:
    """Resta ``used`` de una lista de rectángulos libres maximales (MaxRects)."""
    ux, uy, uw, uh = used
    keep: list[Rect] = []
    new: list[Rect] = []
    for f in free:
        if not _intersects(f, used):
            keep.append(f)
            continue
        fx, fy, fw, fh = f
        if ux > fx + EPS:
            new.append((fx, fy, ux - fx, fh))
        if ux + uw < fx + fw - EPS:
            new.append((ux + uw, fy, fx + fw - (ux + uw), fh))
        if uy > fy + EPS:
            new.append((fx, fy, fw, uy - fy))
        if uy + uh < fy + fh - EPS:
            new.append((fx, uy + uh, fw, fy + fh - (uy + uh)))
    # Poda: sólo los rectángulos nuevos pueden quedar contenidos en otros.
    pruned_new: list[Rect] = []
    for i, r in enumerate(new):
        dominated = False
        for k in keep:
            if _contains(k, r):
                dominated = True
                break
        if not dominated:
            for j, s in enumerate(new):
                if i != j and _contains(s, r) and (not _contains(r, s) or j < i):
                    dominated = True
                    break
        if not dominated:
            pruned_new.append(r)
    return keep + pruned_new


class MaxRectsBin:
    __slots__ = ("W", "H", "free")

    def __init__(self, W: float, H: float):
        self.W = W
        self.H = H
        self.free: list[Rect] = [(0.0, 0.0, W, H)] if W > EPS and H > EPS else []

    def can_fit(self, w: float, h: float) -> bool:
        for fx, fy, fw, fh in self.free:
            if fw + EPS >= w and fh + EPS >= h:
                return True
        return False

    def insert(self, w: float, h: float):
        best = None
        best_y = best_x = float("inf")
        for fx, fy, fw, fh in self.free:
            if fw + EPS >= w and fh + EPS >= h:
                # Bottom-Left: menor "techo" (y + h), luego menor x.
                top = fy + h
                if top < best_y - EPS or (abs(top - best_y) <= EPS and fx < best_x):
                    best, best_y, best_x = (fx, fy), top, fx
        if best is None:
            return None
        self.free = subtract_rect(self.free, (best[0], best[1], w, h))
        return best

    def free_rects(self) -> list[Rect]:
        return list(self.free)


PACKERS = {"guillotina": GuillotineBin, "libre": MaxRectsBin}


def extract_offcuts(free: list[Rect], min_long: float, min_short: float, disjoint: bool,
                    kerf: float = 0.0) -> list[Rect]:
    """Clasifica sobrantes rectangulares continuos como retazos (RN-06).

    Para Guillotina los rectángulos libres ya son disjuntos. Para MaxRects se
    eligen vorazmente los más grandes. Se reserva el kerf alrededor de cada
    retazo antes de elegir el siguiente: separarlos también consume material.
    El área libre de entrada ya debe respetar el kerf respecto de las piezas.
    """
    def qualifies(r: Rect) -> bool:
        return max(r[2], r[3]) + EPS >= min_long and min(r[2], r[3]) + EPS >= min_short

    if disjoint:
        return sorted((r for r in free if qualifies(r)), key=lambda r: -r[2] * r[3])
    out: list[Rect] = []
    cand = [r for r in free if qualifies(r)]
    pool = list(free)
    while cand:
        best = max(cand, key=lambda r: r[2] * r[3])
        out.append(best)
        x, y, w, h = best
        pool = subtract_rect(pool, (x - kerf, y - kerf, w + 2 * kerf, h + 2 * kerf))
        cand = [r for r in pool if qualifies(r)]
    return out
