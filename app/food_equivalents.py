"""Matching d'aliments équivalents (kcal calées + macros ±20 %)."""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable


REL_TOL = 0.20
# Plancher absolu par macro (g) — lipids trop larges → vinaigre ≈ riz
ABS_MIN = {
    'proteins': 3.0,
    'carbs': 5.0,
    'lipids': 1.0,
    'kcals': 15.0,
}
MIN_G = 10.0
MAX_G = 500.0
TOP_N = 20
STAPLE_SLOTS = 6

_FOLD_RE = re.compile(r'[^a-z0-9]+')


def fold_food_text(value: str) -> str:
    raw = unicodedata.normalize('NFD', str(value or '').lower())
    stripped = ''.join(ch for ch in raw if unicodedata.category(ch) != 'Mn')
    return stripped


def staple_family(name: str) -> str | None:
    """Famille d'usage cuisine (riz / pâtes / blé / pomme de terre…), hors plats composés."""
    n = fold_food_text(name)
    if not n:
        return None
    if any(tok in n for tok in (
        'salade', 'gratin', 'soupe', 'dessert', 'gateau', 'biscuit', 'chips',
        'chips', 'bouchee', 'nugget', 'pane', 'pizza', 'sandwich', 'taboule',
        'paella', 'ravioli', 'tortellini', 'cannelloni', 'lasagne',
    )):
        return None
    if re.search(r'\briz\b', n) and 'boisson' not in n and 'lait' not in n:
        return 'rice'
    if (
        n.startswith('pates ')
        or n.startswith('pate ')
        or ' pates ' in f' {n} '
        or 'nouille' in n
        or 'spaghetti' in n
        or 'penne' in n
        or 'tagliatelle' in n
    ) and 'pate a ' not in n and 'pate de ' not in n and "pate d" not in n:
        return 'pasta'
    if any(tok in n for tok in (
        'ble dur', 'semoule de ble', 'boulgour', 'grain de couscous',
        'graine de couscous', 'couscous, cuit', 'frik',
    )):
        return 'wheat'
    if 'pomme de terre' in n or 'patate douce' in n:
        return 'potato'
    if 'quinoa' in n:
        return 'quinoa'
    if 'polenta' in n or 'semoule de mais' in n:
        return 'corn'
    return None


def _f(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def portion_macros(food, quantity: float) -> dict[str, float]:
    factor = (quantity or 100) / 100.0
    return {
        'kcals': _f(getattr(food, 'kcal', 0)) * factor,
        'proteins': _f(getattr(food, 'proteins', 0)) * factor,
        'lipids': _f(getattr(food, 'lipids', 0)) * factor,
        'carbs': _f(getattr(food, 'carbs', 0)) * factor,
    }


def suggest_quantity(target_kcals: float, kcal_per_100g: float) -> float | None:
    kcal_per_100g = _f(kcal_per_100g)
    if kcal_per_100g <= 0 or target_kcals <= 0:
        return None
    grams = round(target_kcals / kcal_per_100g * 100.0)
    return float(max(MIN_G, min(MAX_G, grams)))


def _within_tol(target: float, actual: float, *, abs_min: float) -> bool:
    target = abs(target)
    actual = abs(actual)
    tol = max(abs_min, target * REL_TOL)
    return abs(actual - target) <= tol


def _rel_error(target: float, actual: float, *, abs_min: float) -> float:
    target = abs(target)
    if target < abs_min:
        return abs(actual - target) / abs_min
    return abs(actual - target) / target


def candidate_dict(food, quantity: float, target: dict[str, float], score: float) -> dict[str, Any]:
    macros = portion_macros(food, quantity)
    return {
        'food_id': food.id,
        'food_name': food.name,
        'brand': getattr(food, 'brand', None),
        'is_personal': bool(getattr(food, 'owner_id', None)),
        'quantity': quantity,
        'kcals': round(macros['kcals'], 1),
        'proteins': round(macros['proteins'], 1),
        'lipids': round(macros['lipids'], 1),
        'carbs': round(macros['carbs'], 1),
        'delta_kcals': round(macros['kcals'] - target['kcals'], 1),
        'delta_proteins': round(macros['proteins'] - target['proteins'], 1),
        'delta_lipids': round(macros['lipids'] - target['lipids'], 1),
        'delta_carbs': round(macros['carbs'] - target['carbs'], 1),
        'score': round(score, 4),
    }


def _macros_close(target: dict[str, float], macros: dict[str, float], *, staple_relaxed: bool = False) -> bool:
    prot_min = 6.0 if staple_relaxed else ABS_MIN['proteins']
    carb_min = ABS_MIN['carbs']
    lip_min = 2.0 if staple_relaxed else ABS_MIN['lipids']
    prot_rel = 0.50 if staple_relaxed else REL_TOL
    carb_rel = 0.25 if staple_relaxed else REL_TOL
    lip_rel = 0.50 if staple_relaxed else REL_TOL

    def _ok(target_v: float, actual_v: float, abs_min: float, rel: float) -> bool:
        target_v = abs(target_v)
        actual_v = abs(actual_v)
        return abs(actual_v - target_v) <= max(abs_min, target_v * rel)

    if not (
        _within_tol(target['kcals'], macros['kcals'], abs_min=ABS_MIN['kcals'])
        and _ok(target['proteins'], macros['proteins'], prot_min, prot_rel)
        and _ok(target['carbs'], macros['carbs'], carb_min, carb_rel)
        and _ok(target['lipids'], macros['lipids'], lip_min, lip_rel)
    ):
        return False
    t_sum = target['proteins'] + target['carbs'] + target['lipids']
    m_sum = macros['proteins'] + macros['carbs'] + macros['lipids']
    if t_sum >= 10 and m_sum >= 10:
        t_carb_share = target['carbs'] / t_sum
        m_carb_share = macros['carbs'] / m_sum
        share_tol = 0.30 if staple_relaxed else 0.25
        if abs(t_carb_share - m_carb_share) > share_tol:
            return False
    return True


def _score(target: dict[str, float], macros: dict[str, float]) -> float:
    return (
        _rel_error(target['proteins'], macros['proteins'], abs_min=ABS_MIN['proteins'])
        + _rel_error(target['carbs'], macros['carbs'], abs_min=ABS_MIN['carbs'])
        + _rel_error(target['lipids'], macros['lipids'], abs_min=ABS_MIN['lipids'])
        + 0.35 * _rel_error(target['kcals'], macros['kcals'], abs_min=ABS_MIN['kcals'])
    ) / 3.35


def score_food_candidate(
    source_food,
    quantity: float,
    food,
    *,
    require_close: bool = True,
    staple_relaxed: bool = False,
) -> dict[str, Any] | None:
    """Portion calée en kcal. require_close=False pour la searchbar (choix manuel)."""
    qty = float(quantity or 100)
    target = portion_macros(source_food, qty)
    if food is None or getattr(food, 'id', None) == getattr(source_food, 'id', None):
        return None
    g = suggest_quantity(target['kcals'], getattr(food, 'kcal', 0))
    if g is None:
        return None
    macros = portion_macros(food, g)
    close = _macros_close(target, macros, staple_relaxed=staple_relaxed)
    if require_close and not close:
        return None
    item = candidate_dict(food, g, target, _score(target, macros))
    item['within_tol'] = _macros_close(target, macros, staple_relaxed=False)
    return item


def _staple_rep_rank(source_name: str, candidate_name: str, score: float) -> tuple:
    src = fold_food_text(source_name)
    cand = fold_food_text(candidate_name)
    source_cooked = 'cuit' in src
    cand_cooked = 'cuit' in cand
    cook_mismatch = 0 if source_cooked == cand_cooked else 1
    plain = 0
    if 'standard' in cand:
        plain -= 3
    if cand.startswith('pates seches, standard') or cand.startswith('ble dur') or cand.startswith('semoule de ble') or cand.startswith('boulgour'):
        plain -= 3
    if 'sans gluten' in cand or 'complet' in cand:
        plain += 2
    return (cook_mismatch, plain, score, cand)


def _pick_with_staple_siblings(source_name: str, results: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    source_fam = staple_family(source_name)
    if not source_fam or not results:
        return results[:limit]
    best_by_fam: dict[str, dict[str, Any]] = {}
    for row in results:
        fam = staple_family(row.get('food_name') or '')
        if not fam or fam == source_fam:
            continue
        prev = best_by_fam.get(fam)
        rank = _staple_rep_rank(source_name, row.get('food_name') or '', float(row.get('score') or 0))
        if prev is None or rank < _staple_rep_rank(source_name, prev.get('food_name') or '', float(prev.get('score') or 0)):
            best_by_fam[fam] = row
    picked: list[dict[str, Any]] = []
    seen: set[int] = set()
    for fam in ('pasta', 'wheat', 'potato', 'quinoa', 'corn', 'rice'):
        row = best_by_fam.get(fam)
        if not row:
            continue
        picked.append(row)
        seen.add(int(row['food_id']))
        if len(picked) >= STAPLE_SLOTS:
            break
    for row in results:
        fid = int(row['food_id'])
        if fid in seen:
            continue
        picked.append(row)
        seen.add(fid)
        if len(picked) >= limit:
            break
    picked.sort(key=lambda r: (r['score'], abs(r['delta_kcals']), r['food_name'].lower()))
    return picked[:limit]


def find_food_equivalents(
    source_food,
    quantity: float,
    candidates: Iterable,
    *,
    limit: int = TOP_N,
) -> list[dict[str, Any]]:
    """Retourne des candidats scorés (meilleur score = plus proche)."""
    qty = float(quantity or 100)
    source_id = getattr(source_food, 'id', None)
    results: list[dict[str, Any]] = []

    seen_ids: set[int] = set()
    candidate_list = list(candidates)
    for food in candidate_list:
        if food is None or getattr(food, 'id', None) == source_id:
            continue
        item = score_food_candidate(source_food, qty, food, require_close=True)
        if item is None:
            continue
        results.append(item)
        seen_ids.add(int(item['food_id']))

    source_fam = staple_family(getattr(source_food, 'name', '') or '')
    if source_fam:
        for food in candidate_list:
            fid = getattr(food, 'id', None)
            if food is None or fid == source_id or fid in seen_ids:
                continue
            fam = staple_family(getattr(food, 'name', '') or '')
            if not fam or fam == source_fam:
                continue
            item = score_food_candidate(
                source_food, qty, food, require_close=True, staple_relaxed=True,
            )
            if item is None:
                continue
            results.append(item)
            seen_ids.add(int(item['food_id']))

    results.sort(key=lambda r: (r['score'], abs(r['delta_kcals']), r['food_name'].lower()))
    cap = max(1, int(limit or TOP_N))
    return _pick_with_staple_siblings(getattr(source_food, 'name', '') or '', results, cap)
