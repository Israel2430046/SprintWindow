"""Decodificador cromosoma -> patrón de corte multi-hoja y función de aptitud.

Un cromosoma es una permutación de genes ``(id_pieza, rotada)``. El decodificador
llena las hojas una por una (equivale a *first-fit*): la primera pieza pendiente
abre la hoja y las demás la completan en el orden del cromosoma.

1. Primero retazos (RF-03), el más pequeño que contenga la pieza.
2. Después hojas vírgenes: se simula el llenado de cada lote con cada regla de
   ``packer.FAST`` y se abre el que logra mayor aprovechamiento.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .model import PackedSheet, Piece, Placement, ProcessParams, SheetLot, Subproblem
from .packers import EPS, PACKERS, extract_offcuts
from .validation import _is_guillotine

Gene = tuple  # (piece_uid, rotated: bool)

# Ruin & recreate: probabilidades calibradas contra casos de óptimo conocido (ver README).
P_BLOCKS = 0.2       # empacar con bloques sin desperdicio
P_ALL = 0.05         # ...deshaciendo todas las hojas
P_EMPTIEST = 0.5     # incluir la más vacía de 3 hojas al azar


@dataclass
class _Bin:
    lot: SheetLot
    instance: int
    packer: object
    placed: list = field(default_factory=list)  # (uid, x, y, w, h, rot) coords internas
    off: list | None = None                     # retazos (memo: una hoja no cambia tras empacarse)


@dataclass(frozen=True, eq=False)
class _Block:
    """Piezas unidas por un lado idéntico (cero desperdicio interno): se coloca como una sola."""
    w: float                 # sin el kerf final, igual que una pieza
    h: float
    rotatable: bool
    area: float              # suma de áreas de piezas
    members: list            # [(uid, x, y, w, h, rot)] coords del bloque


@dataclass
class Decoded:
    bins: list
    unplaced: list
    fitness: float = 0.0
    components: dict = field(default_factory=dict)


def inner_size(lot: SheetLot, pp: ProcessParams) -> tuple[float, float]:
    """Área interna donde se insertan las piezas infladas por el kerf."""
    return (lot.w - 2 * pp.trim - pp.kerf, lot.h - 2 * pp.trim - pp.kerf)


def piece_fits_lot(w: float, h: float, lot: SheetLot, pp: ProcessParams) -> bool:
    iw, ih = inner_size(lot, pp)
    return w + pp.kerf <= iw + EPS and h + pp.kerf <= ih + EPS


def _orients(p: Piece, rot: bool) -> tuple:
    if not p.rotatable:
        return (False,)
    return (rot, not rot)


def _dims(p: Piece, rot: bool) -> tuple[float, float]:
    return (p.h, p.w) if rot else (p.w, p.h)


def _turn(members: list) -> list:
    """Transpone (rota 90°) las piezas de un bloque."""
    return [(u, y, x, h, w, not r) for u, x, y, w, h, r in members]


class Decoder:
    def __init__(self, sub: Subproblem, pp: ProcessParams):
        self.sub = sub
        self.pp = pp
        self.pieces = sub.pieces
        self.packer_cls = PACKERS[pp.cut_mode]
        self.offcut_lots = sorted((l for l in sub.lots if l.is_offcut), key=lambda l: l.area)
        self.virgin_lots = sorted((l for l in sub.lots if not l.is_offcut), key=lambda l: l.area)
        self.ref = max((l.area for l in sub.lots), default=1.0)   # hoja de referencia de F(x)
        self.total_piece_area = sum(p.area for p in self.pieces) or 1.0
        # Posición de cada orden en la cola del grupo
        self.order_rank: dict[int, int] = {}
        self.order_weight: dict[int, float] = {}
        for p in self.pieces:
            self.order_rank[p.order_id] = p.queue_rank
            self.order_weight[p.order_id] = p.priority_weight

    # ------------------------------------------------------------------ decode
    def _new_bin(self, lot: SheetLot, instance: int, variant=None) -> _Bin:
        iw, ih = inner_size(lot, self.pp)
        packer = self.packer_cls(iw, ih) if variant is None else self.packer_cls(iw, ih, *variant)
        return _Bin(lot, instance, packer)

    def _candidate_lots(self, p: Piece, remaining: dict) -> list:
        """Lotes con existencia que admiten la pieza: el retazo más pequeño (RF-03)
        o, si ninguno la admite, todos los lotes vírgenes."""
        def fits(lot):
            return remaining[lot.lot_id] > 0 and any(
                piece_fits_lot(*_dims(p, r), lot, self.pp) for r in _orients(p, False))

        for lot in self.offcut_lots:
            if fits(lot):
                return [lot]
        return [lot for lot in self.virgin_lots if fits(lot)]

    def _runs(self, chrom: list) -> list:
        """Agrupa genes consecutivos idénticos: [(pieza, rotada, [uids])]."""
        runs = []
        prev = None
        for uid, rot in chrom:
            p = self.pieces[uid]
            key = (p.w, p.h, rot)
            if key == prev:
                runs[-1][2].append(uid)
            else:
                runs.append((p, rot, [uid]))
                prev = key
        return runs

    def _fill(self, lot: SheetLot, runs: list, variant) -> tuple:
        """Llena una hoja con la cola, en orden. Devuelve (hoja, cola restante, área colocada)."""
        k = self.pp.kerf
        b = self._new_bin(lot, 0, variant)
        insert, placed = b.packer.insert, b.placed
        rest, failed = [], set()      # el espacio libre sólo se reduce: lo que no cupo ya no cabrá
        used = 0.0
        for run in runs:
            p, rot, uids = run
            i, n = 0, len(uids)
            for r in _orients(p, rot):
                w, h = _dims(p, r)
                if (w, h) in failed:
                    continue
                while i < n:
                    pos = insert(w + k, h + k)
                    if pos is None:
                        failed.add((w, h))
                        break
                    if type(p) is _Block:
                        placed.extend((u, pos[0] + x, pos[1] + y, ww, hh, q)
                                      for u, x, y, ww, hh, q in (_turn(p.members) if r else p.members))
                    else:
                        placed.append((uids[i], pos[0], pos[1], w, h, r))
                    i += 1
                if i == n:
                    break
            used += i * p.area
            if i < n:
                rest.append((p, rot, uids[i:]) if i else run)
        return b, rest, used

    def _pack(self, runs: list, remaining: dict) -> tuple:
        """Abre hojas hasta agotar los genes: cada hoja se llena con todos los lotes y reglas
        candidatos y se conserva la de mayor aprovechamiento. Descuenta ``remaining``."""
        bins: list[_Bin] = []
        unplaced: list[int] = []
        while runs:
            best, best_u = None, 0.0
            for lot in self._candidate_lots(runs[0][0], remaining):
                for v in self.packer_cls.FAST:
                    b, rest, used = self._fill(lot, runs, v)
                    if used / lot.area > best_u + 1e-9:
                        best, best_u = (b, rest), used / lot.area
            if best is None:
                p, _rot, uids = runs.pop(0)
                if type(p) is _Block:        # no queda hoja para el bloque: se intenta pieza por pieza
                    runs[:0] = [(self.pieces[t[0]], t[5], [t[0]]) for t in p.members]
                else:
                    unplaced.extend(uids)
                continue
            b, runs = best
            remaining[b.lot.lot_id] -= 1
            bins.append(b)
        return bins, unplaced

    def _stock(self, bins: list) -> dict:
        remaining = {l.lot_id: l.quantity for l in self.sub.lots}
        for b in bins:
            remaining[b.lot.lot_id] -= 1
        return remaining

    def decode(self, chrom: list, finalize: bool = False) -> Decoded:
        bins, unplaced = self._pack(self._runs(chrom), self._stock([]))
        return self.finalize(bins, unplaced) if finalize else self.result(bins, unplaced)

    def finalize(self, bins: list, unplaced: list) -> Decoded:
        """Búsqueda local por hoja y verificación de retazos. Modifica ``bins``."""
        self._downsize(bins, self._stock(bins))
        self._polish(bins)
        counter: dict[int, int] = {}
        for b in bins:
            counter[b.lot.lot_id] = counter.get(b.lot.lot_id, 0) + 1
            b.instance = counter[b.lot.lot_id]
            # La fusión de sobrantes contiguos puede exigir un corte no guillotinable.
            if self.pp.cut_mode == "guillotina" and not _is_guillotine(
                    [t[1:5] for t in b.placed] + self.bin_offcuts(b), 0, 0, b.packer.W, b.packer.H):
                b.off = self._offcuts(b, merge=False)
        return self.result(bins, unplaced)

    def result(self, bins: list, unplaced: list) -> Decoded:
        res = Decoded(bins, unplaced)
        self._evaluate(res)
        return res

    def ruin_recreate(self, sol: Decoded, rng) -> Decoded:
        """Vecino de ``sol``: deshace 1-3 hojas (o todas) y vuelve a empacar sólo sus piezas (más
        las pendientes), con las familias de piezas idénticas en orden aleatorio o unidas en
        bloques sin desperdicio."""
        n = len(sol.bins)
        out = rng.sample(range(n), min(rng.choice((1, 2, 2, 3)), n))
        blocks = rng.random() < P_BLOCKS
        if blocks and rng.random() < P_ALL:
            out = list(range(n))
        elif rng.random() < P_EMPTIEST:
            low = min(rng.sample(range(n), min(3, n)),
                      key=lambda i: sum(t[3] * t[4] for t in sol.bins[i].placed) / sol.bins[i].lot.area)
            if low not in out:
                out[0] = low
        out.sort()
        genes = [t[0] for i in out for t in sol.bins[i].placed] + sol.unplaced
        if blocks:
            power = 1.0 if rng.random() < 0.7 else 0.0
            shapes = [(rng.uniform(0.5, 1.0) * p.area ** power, p) for p in self._blocks(genes, rng)]
            shapes.sort(key=lambda t: -t[0])
            runs = [(p, False, [None if type(p) is _Block else p.uid]) for _key, p in shapes]
        else:
            prio: dict = {}
            flip: dict = {}
            for u in genes:
                p = self.pieces[u]
                t = (p.w, p.h)
                if t not in prio:
                    prio[t] = rng.random() * (p.area if rng.random() < 0.7 else 1.0)
                    flip[t] = p.rotatable and rng.random() < 0.5
            genes.sort(key=lambda u: (-prio[(self.pieces[u].w, self.pieces[u].h)], self.pieces[u].queue_rank))
            runs = self._runs([(u, flip[(self.pieces[u].w, self.pieces[u].h)]) for u in genes])
        kept = [b for i, b in enumerate(sol.bins) if i not in out]
        new, unplaced = self._pack(runs, self._stock(kept))
        bins = list(kept)
        for i, b in enumerate(new):               # conserva el lugar en la secuencia de corte
            bins.insert(out[i] if i < len(out) else len(bins), b)
        return self.result(bins, unplaced)

    def _blocks(self, genes: list, rng) -> list:
        """Une al azar, de abajo hacia arriba, piezas o bloques que comparten un lado exacto.
        Devuelve piezas sueltas y bloques; cada unión es un corte de borde a borde del bloque."""
        k = self.pp.kerf
        sizes = [inner_size(l, self.pp) for l in self.sub.lots]
        turnable = not self.sub.directional
        items: dict[int, tuple] = {}              # id -> (w, h, piezas), inflados por el kerf
        by_side: dict[float, set] = {}

        def add(i, w, h, members):
            items[i] = (w, h, members)
            for v in (w, h):
                by_side.setdefault(round(v, 3), set()).add(i)

        def join(a, b, side):
            """Une a y b por ``side`` si el resultado cabe en alguna hoja."""
            for ra in (False, True) if turnable else (False,):
                for rb in (False, True) if turnable else (False,):
                    aw, ah, am = (a[1], a[0], _turn(a[2])) if ra else a
                    bw, bh, bm = (b[1], b[0], _turn(b[2])) if rb else b
                    if round(ah, 3) == round(bh, 3) == side:
                        w, h, dx, dy = aw + bw, max(ah, bh), aw, 0.0
                    elif round(aw, 3) == round(bw, 3) == side:
                        w, h, dx, dy = max(aw, bw), ah + bh, 0.0, ah
                    else:
                        continue
                    if any((w <= W + EPS and h <= H + EPS) or (turnable and h <= W + EPS and w <= H + EPS)
                           for W, H in sizes):
                        return w, h, am + [(u, x + dx, y + dy, pw, ph, q) for u, x, y, pw, ph, q in bm]
            return None

        for u in genes:
            p = self.pieces[u]
            add(u, p.w + k, p.h + k, [(u, 0.0, 0.0, p.w, p.h, False)])
        goal = max(1, int(len(genes) * rng.random() * 0.6)) if rng.random() < 0.5 else 1
        # Lados agotados. A veces las tiras de lado completo se dejan sueltas para el empacador.
        dead = {round(v, 3) for wh in sizes for v in wh} if rng.random() < 0.5 else set()
        next_id = len(self.pieces)
        while len(items) > goal:
            sides = [v for v, ids in by_side.items() if len(ids) > 1 and v not in dead]
            if not sides:
                break
            side = max(rng.sample(sides, min(rng.choice((1, 1, 3)), len(sides))))
            i, j = rng.sample(sorted(by_side[side]), 2)
            merged = join(items[i], items[j], side)
            if merged is None:
                dead.add(side)
                continue
            for z in (i, j):
                w, h, _m = items.pop(z)
                by_side[round(w, 3)].discard(z)
                by_side[round(h, 3)].discard(z)
            add(next_id, *merged)
            next_id += 1
        return [self.pieces[m[0][0]] if len(m) == 1 else
                _Block(w - k, h - k, turnable, sum(t[3] * t[4] for t in m), m) for w, h, m in items.values()]

    def _repack(self, lot: SheetLot, placed: list, instance: int, variant=None):
        b = self._new_bin(lot, instance, variant)
        k = self.pp.kerf
        for uid, _x, _y, w, h, r in placed:
            p = self.pieces[uid]
            ok = False
            for rr in _orients(p, r):
                ww, hh = _dims(p, rr)
                pos = b.packer.insert(ww + k, hh + k)
                if pos is not None:
                    b.placed.append((uid, pos[0], pos[1], ww, hh, rr))
                    ok = True
                    break
            if not ok:
                return None
        return b

    def _downsize(self, bins: list, remaining: dict) -> None:
        """Mejora local: sustituye cada hoja virgen por el retazo u hoja más pequeña disponible
        que contenga exactamente las mismas piezas."""
        for i, b in enumerate(bins):
            if b.lot.is_offcut:
                continue
            for lot in self.offcut_lots + self.virgin_lots:
                if lot.area >= b.lot.area - EPS or remaining[lot.lot_id] <= 0:
                    continue
                nb = None
                for order in self._orderings(b.placed):
                    for variant in self.packer_cls.VARIANTS:
                        nb = self._repack(lot, order, 0, variant)
                        if nb is not None:
                            break
                    if nb is not None:
                        break
                if nb is not None:
                    remaining[lot.lot_id] -= 1
                    remaining[b.lot.lot_id] += 1
                    bins[i] = nb
                    break

    def _orderings(self, placed: list) -> list:
        """Órdenes de inserción candidatos para re-acomodar una hoja."""
        dims = lambda t: (t[3], t[4])
        return [
            placed,
            sorted(placed, key=lambda t: (-dims(t)[1], -dims(t)[0])),       # alto desc
            sorted(placed, key=lambda t: (-dims(t)[0], -dims(t)[1])),       # ancho desc
            sorted(placed, key=lambda t: -dims(t)[0] * dims(t)[1]),         # área desc
            sorted(placed, key=lambda t: -max(dims(t))),                    # lado mayor desc
        ]

    def _waste(self, b: _Bin) -> float:
        used = sum(w * h for _u, _x, _y, w, h, _r in b.placed)
        off = sum(r[2] * r[3] for r in self.bin_offcuts(b))
        return b.lot.area - used - off

    def _polish(self, bins: list) -> None:
        """Búsqueda local por hoja: re-acomoda las mismas piezas con varias
        combinaciones (orden de inserción × regla de ajuste × regla de partición)
        y conserva la que deja menos merma neta, es decir, la que concentra el
        sobrante en retazos recuperables (RN-06). Nunca empeora una hoja."""
        for i, b in enumerate(bins):
            best, best_w = b, self._waste(b)
            if best_w <= EPS:
                continue
            for order in self._orderings(b.placed):
                for variant in self.packer_cls.VARIANTS:
                    nb = self._repack(b.lot, order, b.instance, variant)
                    if nb is None:
                        continue
                    w = self._waste(nb)
                    if w < best_w - 1.0:          # mejora de al menos 1 mm²
                        best, best_w = nb, w
            bins[i] = best

    # ---------------------------------------------------------------- fitness
    def bin_offcuts(self, b: _Bin) -> list:
        if b.off is None:
            b.off = self._offcuts(b)
        return b.off

    def _offcuts(self, b: _Bin, merge: bool = True) -> list:
        pp = self.pp
        guillotine = pp.cut_mode == "guillotina"
        free = b.packer.merged_free() if guillotine and merge else b.packer.free_rects()
        return extract_offcuts(free, pp.offcut_min_long, pp.offcut_min_short, disjoint=guillotine, kerf=pp.kerf)

    def _evaluate(self, res: Decoded) -> None:
        """F(x) = w1·Σ(A_merma,j/A_ref) + w2·Σ P_i·ΔT_i − w3·ΣA_retazo/A_ref + w_p·pendientes

        A_merma es toda el área no cortada (glosario ERS): el retazo se acredita una sola vez, en
        w3. Restarlo también de A_merma o normalizarlo por ΣA_hoja premia abrir hojas de más.
        A_ref (hoja mayor del grupo) hace que F ordene por m² consumidos con hojas heterogéneas."""
        pp = self.pp
        pieces = self.pieces
        merma_sum = retazo = 0.0
        completion: dict[int, int] = {}
        for bi, b in enumerate(res.bins):
            used = 0.0
            for uid, _x, _y, w, h, _r in b.placed:
                used += w * h
                oid = pieces[uid].order_id
                if completion.get(oid, -1) < bi:
                    completion[oid] = bi
            off = sum(r[2] * r[3] for r in self.bin_offcuts(b))
            merma_sum += (b.lot.area - used) / self.ref
            retazo += off / self.ref
        pending = 0.0
        never = len(res.bins) + 1
        for uid in res.unplaced:
            p = pieces[uid]
            # Por pieza, no sólo por área: omitir una nunca debe compensar el ahorro de una hoja.
            pending += p.priority_weight * (1 + p.area / self.total_piece_area)
            completion[p.order_id] = never

        # ΔT_i: retraso de la orden i (en posiciones) respecto a su lugar en la
        # cola, descontando la ventana de tolerancia de agrupamiento (RN-04).
        orders = sorted(completion, key=lambda o: (completion[o], self.order_rank[o]))
        delay = 0.0
        for new_rank, oid in enumerate(orders):
            d = new_rank - self.order_rank[oid] - pp.tolerance_window
            if d > 0:
                delay += self.order_weight[oid] * d
        fitness = pp.w1 * merma_sum + pp.w2 * delay - pp.w3 * retazo + pp.w_pending * pending
        res.fitness = fitness
        res.components = {
            "merma": merma_sum, "desplazamiento": delay, "retazo": retazo,
            "pendientes": pending, "hojas": len(res.bins),
        }

    # ------------------------------------------------------------- resultados
    def to_sheets(self, res: Decoded) -> list[PackedSheet]:
        pp = self.pp
        off = pp.trim + pp.kerf
        sheets = []
        for b in res.bins:
            ps = PackedSheet(lot=b.lot, instance=b.instance)
            for uid, x, y, w, h, r in b.placed:
                ps.placements.append(Placement(uid, round(x + off, 3), round(y + off, 3), w, h, bool(r)))
            ps.free = [(x + off, y + off, w, h) for x, y, w, h in b.packer.free_rects()]
            ps.offcuts = [(round(x + off, 3), round(y + off, 3), round(w, 3), round(h, 3))
                          for x, y, w, h in self.bin_offcuts(b)]
            sheets.append(ps)
        return sheets
