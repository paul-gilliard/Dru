"""Équivalences de repas (bodybuilding) : un couple / trio d'aliments, macros du repas calées."""
from __future__ import annotations

import re
from typing import Any, Iterable

from app.food_equivalents import fold_food_text, portion_macros


TOP_N = 8
MAX_OPTIONS = 8
MAX_ITEMS = 4

# Tolérances repas : protéines prioritaires, lipides un peu plus souples.
ABS_TOL = {
    'proteins': 5.0,
    'carbs': 8.0,
    'lipids': 4.0,
    'kcals': 40.0,
}
REL_TOL = {
    'proteins': 0.15,
    'carbs': 0.20,
    'lipids': 0.30,
    'kcals': 0.12,
}

_COMPOSED = (
    'salade', 'sandwich', 'pizza', 'gratin', 'soupe', 'dessert', 'gateau',
    'biscuit', 'chips', 'nugget', 'pane', 'taboule', 'paella', 'ravioli',
    'tortellini', 'cannelloni', 'lasagne', 'kebab', 'cordon bleu', 'burger',
    'tarte', 'muesli', 'barre', 'boisson', 'smoothie', 'plat ', 'cuisin',
    'nems', 'quiche', 'wrap', 'hot dog', 'croque', 'brick', 'samoussa',
    'puree de pomme de terre a la', 'aligot', 'gnocchi', 'cracker',
    'petit pot', 'nectar', 'jus de', 'sirop', 'confiture', 'chocolat',
    'viennoiserie', 'croissant', 'brioche', 'cereales chocolatees',
    'specialite fromagere fondante', 'fromage blanc fondu', 'fromage blanc ou specialite laitiere, sur lit',
    'fromage blanc ou specialite laitiere, aromatise', 'fromage blanc ou specialite laitiere, aux fruits',
    'cacahuete caramelisee', 'cacahuete enrobee', 'baklava', 'florentin',
    'huile de saumon', "huile d'avocat", 'huile ou beurre de cacao',
    'foie', 'coeur', 'sang', 'langue', 'rognon', 'cervelle',
    'brochette', 'anchois', 'sardine',
)

# (famille, rôle, mots requis, mots interdits, bornes g)
_FAMILIES: tuple[dict[str, Any], ...] = (
    {
        'id': 'whey', 'role': 'protein', 'label': 'Whey',
        'need_any': ('whey', 'isolat de whey', 'proteine whey', 'whey isolate', 'whey concentree'),
        'min_g': 20, 'max_g': 80, 'round': 1,
    },
    {
        'id': 'protein_powder', 'role': 'protein', 'label': 'Protéine en poudre',
        'need_any': ('proteine en poudre', 'isolat de proteine', 'caseine', 'caséine'),
        'min_g': 20, 'max_g': 80, 'round': 1,
    },
    {
        'id': 'egg_white', 'role': 'protein', 'label': 'Blanc d’œuf',
        'need_any': ("blanc d'oeuf", 'blanc d oeuf', "blanc (blanc d'oeuf)"),
        'ban': ('poudre', 'jaune'),
        'min_g': 80, 'max_g': 400, 'round': 5,
    },
    {
        'id': 'egg_white_powder', 'role': 'protein', 'label': 'Blanc d’œuf en poudre',
        'need_any': ("blanc d'oeuf",),
        'need_all': ('poudre',),
        'min_g': 15, 'max_g': 50, 'round': 1,
    },
    {
        'id': 'chicken', 'role': 'protein', 'label': 'Poulet',
        'need_any': ('poulet',),
        'need_all_any': (('filet', 'escalope', 'blanc de poulet', 'poitrine'),),
        'ban': ('viande et peau', 'cuisse', 'aile', 'nugget', 'cordon', 'jambon de poulet'),
        'min_g': 80, 'max_g': 350, 'round': 5,
    },
    {
        'id': 'turkey', 'role': 'protein', 'label': 'Dinde',
        'need_any': ('dinde',),
        'need_all_any': (('escalope', 'blanc de dinde', 'filet'),),
        'ban': ('peau', 'jambon de dinde'),
        'min_g': 80, 'max_g': 350, 'round': 5,
    },
    {
        'id': 'beef', 'role': 'protein', 'label': 'Bœuf',
        'need_any': ('boeuf', 'bœuf', 'steak hache', 'steak haché'),
        'need_all_any': (('tende', 'filet', 'rumsteck', 'faux-filet', 'faux filet', 'bavette', 'steak', '5%', '5 %'),),
        'ban': ('joue', 'plat de cote', 'paleron', 'bourguignon', 'collier', 'jarret', 'cote crue'),
        'min_g': 80, 'max_g': 300, 'round': 5,
    },
    {
        'id': 'tuna', 'role': 'protein', 'label': 'Thon',
        'need_any': ('thon',),
        'ban': ('huile', 'salade'),
        'min_g': 80, 'max_g': 250, 'round': 5,
    },
    {
        'id': 'white_fish', 'role': 'protein', 'label': 'Poisson blanc',
        'need_any': ('cabillaud', 'colin', 'merlu', 'lieu jaune', 'lieu noir', 'lieu ou colin'),
        'ban': ('oeufs de', 'fume', 'pane'),
        'min_g': 100, 'max_g': 350, 'round': 5,
    },
    {
        'id': 'salmon', 'role': 'protein', 'label': 'Saumon',
        'need_any': ('saumon',),
        'ban': ('fume', 'huile de saumon'),
        'min_g': 80, 'max_g': 250, 'round': 5,
    },
    {
        'id': 'egg', 'role': 'protein', 'label': 'Œufs',
        'need_any': ('oeuf dur', 'oeuf poche', 'oeuf a la coque', 'oeuf au plat'),
        'ban': ('blanc', 'jaune', 'poudre'),
        'min_g': 50, 'max_g': 250, 'round': 5,
    },
    {
        'id': 'dairy_lean', 'role': 'protein', 'label': 'Fromage blanc / skyr',
        'need_any': ('fromage blanc, nature', 'skyr', 'specialite laitiere riche en proteines, nature'),
        'ban': ('sucre', 'aromatise', 'fruit', 'fondu'),
        'min_g': 100, 'max_g': 450, 'round': 10,
    },
    {
        'id': 'cheese', 'role': 'protein', 'label': 'Fromage',
        'need_any': (
            'emmental', 'emmenthal', 'comte', 'comté', 'cantal', 'cheddar', 'mozzarella',
            'chevre', 'chèvre', 'feta', 'camembert', 'brie',
        ),
        'ban': ('rape', 'sandwich'),
        'min_g': 20, 'max_g': 80, 'round': 5,
    },
    {
        'id': 'oats', 'role': 'carb', 'label': 'Avoine',
        'need_any': ("flocons d'avoine", 'flocons d avoine', 'avoine'),
        'ban': ('bouilli', 'cuit', 'lait', 'boisson', 'son d'),
        'min_g': 30, 'max_g': 160, 'round': 5,
    },
    {
        'id': 'rice', 'role': 'carb', 'label': 'Riz',
        'need_any': ('riz blanc', 'riz, cuit', 'riz basmati', 'riz tha'),
        'ban': ('complet', 'lait', 'boisson', 'galette'),
        'min_g': 40, 'max_g': 400, 'round': 5,
    },
    {
        'id': 'pasta', 'role': 'carb', 'label': 'Pâtes',
        'need_any': ('pates seches', 'pates, ', 'pates cuites', 'spaghetti', 'penne', 'tagliatelle'),
        'ban': ('oeufs', 'complete', 'sans gluten'),
        'min_g': 40, 'max_g': 400, 'round': 5,
    },
    {
        'id': 'bread', 'role': 'carb', 'label': 'Pain',
        'need_any': ('pain blanc', 'baguette', 'pain de mie blanc', 'pain, baguette'),
        'ban': ('sandwich', 'grille', 'precuit', 'sans gluten', 'brioch', 'sans croute'),
        'min_g': 40, 'max_g': 160, 'round': 5,
    },
    {
        'id': 'potato', 'role': 'carb', 'label': 'Pomme de terre',
        'need_any': ('pomme de terre', 'patate douce'),
        'ban': ('chips', 'flocon', 'biscuit', 'cracker', 'gnocchi', 'aligot', 'salade', 'puree'),
        'min_g': 150, 'max_g': 500, 'round': 10,
    },
    {
        'id': 'banana', 'role': 'carb', 'label': 'Banane',
        'need_any': ('banane',),
        'ban': ('seche', 'plantain', 'nectar', 'petit pot'),
        'min_g': 80, 'max_g': 250, 'round': 5,
    },
    {
        'id': 'peanut_butter', 'role': 'fat', 'label': 'Beurre de cacahuète',
        'need_any': ('beurre de cacahuete', "pate d'arachide", 'pate d arachide', 'peanut butter', 'peanutbutter'),
        'min_g': 10, 'max_g': 40, 'round': 1,
    },
    {
        'id': 'olive_oil', 'role': 'fat', 'label': 'Huile d’olive',
        'need_any': ("huile d'olive vierge", "huile d'olive"),
        'need_prefix': ("huile d'olive",),
        'ban': ('combinee', 'mélange', 'melange'),
        'min_g': 5, 'max_g': 25, 'round': 1,
    },
    {
        'id': 'almond', 'role': 'fat', 'label': 'Amandes',
        'need_any': ('amande, emondee', 'amande,'),
        'ban': ('grille', 'salee', 'fume', 'biscuit', 'baklava'),
        'min_g': 10, 'max_g': 40, 'round': 1,
    },
)

# Plats muscu classiques : protéine + glucide [+ lipide]
TEMPLATES: tuple[tuple[str, str | None, str | None, str], ...] = (
    ('whey', 'oats', 'peanut_butter', 'Avoine, whey, beurre de cacahuète'),
    ('protein_powder', 'oats', 'peanut_butter', 'Avoine, protéine, beurre de cacahuète'),
    ('egg_white_powder', 'oats', 'peanut_butter', 'Avoine, blanc d’œuf, beurre de cacahuète'),
    ('whey', 'banana', 'peanut_butter', 'Banane, whey, beurre de cacahuète'),
    ('whey', 'oats', None, 'Avoine et whey'),
    ('dairy_lean', 'oats', None, 'Fromage blanc et avoine'),
    ('dairy_lean', 'oats', 'peanut_butter', 'Fromage blanc, avoine, beurre de cacahuète'),
    ('dairy_lean', 'bread', None, 'Fromage blanc et pain'),
    ('dairy_lean', 'banana', None, 'Fromage blanc et banane'),
    ('chicken', 'rice', 'olive_oil', 'Poulet, riz, huile d’olive'),
    ('chicken', 'rice', None, 'Poulet et riz'),
    ('chicken', 'pasta', None, 'Poulet et pâtes'),
    ('chicken', 'potato', 'olive_oil', 'Poulet, pomme de terre, huile d’olive'),
    ('chicken', 'bread', None, 'Poulet et pain'),
    ('turkey', 'rice', None, 'Dinde et riz'),
    ('turkey', 'pasta', None, 'Dinde et pâtes'),
    ('turkey', 'potato', None, 'Dinde et pomme de terre'),
    ('tuna', 'rice', None, 'Thon et riz'),
    ('tuna', 'pasta', None, 'Thon et pâtes'),
    ('tuna', 'bread', None, 'Thon et pain'),
    ('tuna', 'potato', None, 'Thon et pomme de terre'),
    ('white_fish', 'rice', 'olive_oil', 'Poisson blanc, riz, huile d’olive'),
    ('white_fish', 'potato', 'olive_oil', 'Poisson blanc, pomme de terre, huile d’olive'),
    ('white_fish', 'pasta', None, 'Poisson blanc et pâtes'),
    ('beef', 'rice', None, 'Bœuf et riz'),
    ('beef', 'potato', None, 'Bœuf et pomme de terre'),
    ('beef', 'pasta', None, 'Bœuf et pâtes'),
    ('egg', 'bread', None, 'Œufs et pain'),
    ('egg', 'oats', None, 'Œufs et avoine'),
    ('egg', 'potato', None, 'Œufs et pomme de terre'),
    ('egg_white', 'oats', 'peanut_butter', 'Blancs d’œufs, avoine, beurre de cacahuète'),
    ('egg_white', 'bread', None, 'Blancs d’œufs et pain'),
    ('salmon', 'rice', None, 'Saumon et riz'),
    ('salmon', 'potato', None, 'Saumon et pomme de terre'),
    ('cheese', 'bread', None, 'Pain et fromage'),
    ('cheese', 'oats', None, 'Avoine et fromage'),
)

# Collations / repas très peu protéinés : on cale surtout les glucides.
CARB_SNACKS: tuple[tuple[str, str | None, str], ...] = (
    ('oats', None, 'Avoine'),
    ('rice', None, 'Riz'),
    ('pasta', None, 'Pâtes'),
    ('bread', None, 'Pain'),
    ('potato', None, 'Pomme de terre'),
    ('banana', None, 'Banane'),
    ('oats', 'peanut_butter', 'Avoine et beurre de cacahuète'),
    ('bread', 'peanut_butter', 'Pain et beurre de cacahuète'),
    ('banana', 'peanut_butter', 'Banane et beurre de cacahuète'),
)


def _f(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _macros_of(food) -> dict[str, float]:
    return {
        'kcals': _f(getattr(food, 'kcal', 0)),
        'proteins': _f(getattr(food, 'proteins', 0)),
        'carbs': _f(getattr(food, 'carbs', 0)),
        'lipids': _f(getattr(food, 'lipids', 0)),
    }


def empty_macros() -> dict[str, float]:
    return {'kcals': 0.0, 'proteins': 0.0, 'carbs': 0.0, 'lipids': 0.0}


def add_macros(a: dict[str, float], b: dict[str, float]) -> dict[str, float]:
    return {
        'kcals': a['kcals'] + b['kcals'],
        'proteins': a['proteins'] + b['proteins'],
        'carbs': a['carbs'] + b['carbs'],
        'lipids': a['lipids'] + b['lipids'],
    }


def meal_target_from_entries(entries: Iterable) -> dict[str, float]:
    totals = empty_macros()
    for entry in entries or []:
        food = getattr(entry, 'food', None)
        if food is None:
            continue
        totals = add_macros(totals, portion_macros(food, _f(getattr(entry, 'quantity', 100) or 100)))
    return totals


def meal_target_from_items(items: Iterable[dict[str, Any]], foods_by_id: dict[int, Any]) -> dict[str, float]:
    totals = empty_macros()
    for raw in items or []:
        try:
            food_id = int(raw.get('food_id'))
        except (TypeError, ValueError, AttributeError):
            continue
        food = foods_by_id.get(food_id)
        if food is None:
            continue
        totals = add_macros(totals, portion_macros(food, _f(raw.get('quantity') or 100)))
    return totals


def _is_composed(name: str) -> bool:
    n = fold_food_text(name)
    return any(tok in n for tok in _COMPOSED)


def _haystack(food) -> str:
    name = fold_food_text(getattr(food, 'name', '') or '')
    brand = fold_food_text(getattr(food, 'brand', '') or '')
    return f'{name} {brand}'.strip()


def classify_food(food) -> dict[str, Any] | None:
    """Famille muscu d'un aliment de banque, hors plats composés."""
    if food is None:
        return None
    name = getattr(food, 'name', '') or ''
    if _is_composed(name):
        return None
    hay = _haystack(food)
    if not hay:
        return None
    for fam in _FAMILIES:
        need_any = fam.get('need_any') or ()
        if need_any and not any(tok in hay for tok in need_any):
            continue
        need_all = fam.get('need_all') or ()
        if need_all and not all(tok in hay for tok in need_all):
            continue
        groups = fam.get('need_all_any') or ()
        if groups and not all(any(tok in hay for tok in group) for group in groups):
            continue
        ban = fam.get('ban') or ()
        if any(tok in hay for tok in ban):
            continue
        prefix = fam.get('need_prefix') or ()
        name_fold = fold_food_text(name)
        if prefix and not any(name_fold.startswith(tok) for tok in prefix):
            continue
        return fam
    return None


def _rep_rank(food, fam: dict[str, Any]) -> tuple:
    n = fold_food_text(getattr(food, 'name', '') or '')
    cooked = 0 if ('cuit' in n or 'grille' in n or 'roti' in n or 'poele' in n or 'dur' in n or 'appertis' in n) else 1
    # Féculents secs / crus d'usage (avoine, pâtes sèches, riz cru) : le cru est normal.
    if fam['id'] in ('oats', 'pasta', 'peanut_butter', 'olive_oil', 'almond', 'whey', 'protein_powder', 'egg_white_powder', 'bread', 'banana', 'cheese', 'dairy_lean'):
        cooked = 0
    if fam['id'] == 'rice' and 'cuit' in n:
        cooked = 0
    if fam['id'] == 'potato' and 'cuit' in n:
        cooked = 0
    raw_penalty = 1 if (' cru' in f' {n}' or n.endswith(' cru') or ', cru' in n) and fam['role'] == 'protein' else 0
    plain = 0
    if 'sans sel' in n:
        plain -= 2
    if 'sans peau' in n or 'filet' in n or 'escalope' in n:
        plain -= 3
    if 'standard' in n:
        plain -= 2
    if 'nature' in n:
        plain -= 1
    if '0%' in n or '0 %' in n:
        plain -= 2
    if 'bio' in n:
        plain += 1
    if 'complet' in n:
        plain += 2
    if fam['id'] == 'oats' and 'flocon' in n:
        plain -= 4
    if fam['id'] == 'rice' and 'riz blanc' in n:
        plain -= 4
    if fam['id'] == 'bread' and 'baguette' in n:
        plain -= 3
    if fam['id'] == 'cheese' and n.startswith('emmental ou'):
        plain -= 3
    if fam['id'] == 'dairy_lean' and 'enrichi' in n:
        plain += 2
    if fam['id'] == 'pasta' and 'cuit' in n:
        plain -= 2
    prot = -_f(getattr(food, 'proteins', 0)) if fam['role'] == 'protein' else 0
    personal = 0 if getattr(food, 'owner_id', None) else 1
    # Whey perso : prioritaire sur un fallback banque.
    if fam['id'] in ('whey', 'protein_powder'):
        personal = 0 if getattr(food, 'owner_id', None) or 'whey' in n else 1
    return (raw_penalty, cooked, personal, plain, prot, len(n), n)


def index_staples(foods: Iterable) -> dict[str, list]:
    buckets: dict[str, list] = {}
    for food in foods or []:
        fam = classify_food(food)
        if not fam:
            continue
        if _f(getattr(food, 'kcal', 0)) <= 0:
            continue
        buckets.setdefault(fam['id'], []).append(food)
    for fam_id, rows in buckets.items():
        fam = next(f for f in _FAMILIES if f['id'] == fam_id)
        rows.sort(key=lambda food: _rep_rank(food, fam))
    return buckets


def pick_staple(index: dict[str, list], family_id: str, exclude_ids: set[int] | None = None):
    rows = pick_staple_candidates(index, family_id, exclude_ids=exclude_ids, limit=1)
    return rows[0] if rows else None


def pick_staple_candidates(
    index: dict[str, list],
    family_id: str,
    *,
    exclude_ids: set[int] | None = None,
    limit: int = 3,
):
    exclude_ids = exclude_ids or set()
    rows = []
    for food in index.get(family_id) or []:
        fid = getattr(food, 'id', None)
        if fid in exclude_ids:
            continue
        rows.append(food)
    fam = _family_by_id(family_id)
    if fam and fam.get('role') == 'protein':
        cooked = []
        for food in rows:
            name = f" {fold_food_text(getattr(food, 'name', '') or '')} "
            raw = ' cru ' in name or name.endswith(' cru ') or ' cru,' in name
            if not raw:
                cooked.append(food)
        if cooked:
            rows = cooked
    if family_id in ('rice', 'pasta') and len(rows) > 1:
        cooked, dry = [], []
        for food in rows:
            name = fold_food_text(getattr(food, 'name', '') or '')
            (cooked if ('cuit' in name or 'cuite' in name) else dry).append(food)
        mixed = []
        for i in range(max(len(cooked), len(dry))):
            if i < len(cooked):
                mixed.append(cooked[i])
            if i < len(dry):
                mixed.append(dry[i])
        rows = mixed
    return rows[: max(1, int(limit or 1))]


def _family_by_id(family_id: str) -> dict[str, Any] | None:
    for fam in _FAMILIES:
        if fam['id'] == family_id:
            return fam
    return None


def _food_bounds(food) -> tuple[float, float, float]:
    fam = classify_food(food)
    if fam is None:
        return 5.0, 600.0, 5.0
    min_g = float(fam.get('min_g') or 5)
    max_g = float(fam.get('max_g') or 500)
    step = float(fam.get('round') or 5)
    name = fold_food_text(getattr(food, 'name', '') or '')
    cooked = 'cuit' in name or 'cuite' in name
    if fam['id'] == 'rice':
        min_g, max_g = (40.0, 520.0) if cooked else (30.0, 200.0)
    elif fam['id'] == 'pasta':
        min_g, max_g = (40.0, 520.0) if cooked else (30.0, 220.0)
    elif fam['id'] == 'potato' and cooked:
        max_g = 600.0
    return min_g, max_g, step


def round_portion(grams: float, food, *, relax_bounds: bool = False) -> float:
    min_g, max_g, step = _food_bounds(food)
    if relax_bounds:
        min_g = max(5.0, min_g * 0.5)
        max_g = max_g * 1.25
        step = 1.0
    if grams <= 0:
        return 0.0
    rounded = round(grams / step) * step
    if rounded <= 0:
        rounded = step
    return float(max(min_g, min(max_g, rounded)))


def _in_bounds(grams: float, food, *, slack: float = 0.0) -> bool:
    min_g, max_g, _step = _food_bounds(food)
    min_g *= (1 - slack)
    max_g *= (1 + slack)
    return min_g <= grams <= max_g


def _solve_linear(matrix: list[list[float]], vector: list[float]) -> list[float] | None:
    n = len(vector)
    a = [row[:] + [vector[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = col
        for r in range(col + 1, n):
            if abs(a[r][col]) > abs(a[pivot][col]):
                pivot = r
        if abs(a[pivot][col]) < 1e-10:
            return None
        if pivot != col:
            a[col], a[pivot] = a[pivot], a[col]
        div = a[col][col]
        for c in range(col, n + 1):
            a[col][c] /= div
        for r in range(n):
            if r == col:
                continue
            factor = a[r][col]
            for c in range(col, n + 1):
                a[r][c] -= factor * a[col][c]
    return [a[i][n] for i in range(n)]


def _least_squares(foods: list, target: dict[str, float]) -> list[float] | None:
    """Grammages qui collent P/G/L (protéines pondérées)."""
    n = len(foods)
    if n == 0:
        return None
    # Colonnes : macros par gramme
    cols = []
    for food in foods:
        m = _macros_of(food)
        cols.append([m['proteins'] / 100.0, m['carbs'] / 100.0, m['lipids'] / 100.0])
    weights = (2.4, 1.3, 1.1)
    # Normal equations (A^T W A) x = A^T W b
    ata = [[0.0] * n for _ in range(n)]
    atb = [0.0] * n
    b = [target['proteins'], target['carbs'], target['lipids']]
    for i in range(n):
        for j in range(n):
            ata[i][j] = sum(weights[k] * cols[i][k] * cols[j][k] for k in range(3))
        atb[i] = sum(weights[k] * cols[i][k] * b[k] for k in range(3))
    grams = _solve_linear(ata, atb)
    if grams is None:
        return None
    if any(g < 1 for g in grams):
        return None
    return grams


def _exact_three(foods: list, target: dict[str, float]) -> list[float] | None:
    matrix = []
    for key in ('proteins', 'carbs', 'lipids'):
        matrix.append([_macros_of(food)[key] / 100.0 for food in foods])
    grams = _solve_linear(matrix, [target['proteins'], target['carbs'], target['lipids']])
    if grams is None or any(g < 1 for g in grams):
        return None
    return grams


def _portion_macros_sum(foods: list, grams: list[float]) -> dict[str, float]:
    totals = empty_macros()
    for food, g in zip(foods, grams):
        totals = add_macros(totals, portion_macros(food, g))
    return totals


def _rel_err(target: float, actual: float, key: str) -> float:
    abs_min = ABS_TOL[key]
    t = abs(target)
    if t < abs_min:
        return abs(actual - target) / abs_min
    return abs(actual - target) / t


def _portion_penalty(foods: list, grams: list[float]) -> float:
    """Pénalise les assiettes trop volumineuses (riz/pâtes cuits, PDT)."""
    penalty = 0.0
    for food, grams_i in zip(foods, grams):
        fam = classify_food(food)
        if not fam or fam.get('role') != 'carb':
            continue
        name = fold_food_text(getattr(food, 'name', '') or '')
        cooked = 'cuit' in name or 'cuite' in name
        if fam['id'] in ('rice', 'pasta') and cooked and grams_i > 350:
            penalty += (grams_i - 350) / 200.0
        if fam['id'] == 'potato' and grams_i > 500:
            penalty += (grams_i - 500) / 150.0
    return penalty


def meal_score(target: dict[str, float], actual: dict[str, float]) -> float:
    return (
        1.15 * _rel_err(target['proteins'], actual['proteins'], 'proteins')
        + 0.80 * _rel_err(target['carbs'], actual['carbs'], 'carbs')
        + 0.70 * _rel_err(target['lipids'], actual['lipids'], 'lipids')
        + 0.45 * _rel_err(target['kcals'], actual['kcals'], 'kcals')
    ) / 3.10


def macros_close(target: dict[str, float], actual: dict[str, float]) -> bool:
    for key in ('proteins', 'carbs', 'lipids', 'kcals'):
        tol = max(ABS_TOL[key], abs(target[key]) * REL_TOL[key])
        if abs(actual[key] - target[key]) > tol:
            return False
    return True


def _item_dict(food, quantity: float) -> dict[str, Any]:
    macros = portion_macros(food, quantity)
    return {
        'food_id': getattr(food, 'id', None),
        'food_name': getattr(food, 'name', '') or '',
        'brand': getattr(food, 'brand', None),
        'is_personal': bool(getattr(food, 'owner_id', None)),
        'quantity': quantity,
        'kcals': round(macros['kcals'], 1),
        'proteins': round(macros['proteins'], 1),
        'lipids': round(macros['lipids'], 1),
        'carbs': round(macros['carbs'], 1),
    }


def _combo_payload(
    foods: list,
    grams: list[float],
    target: dict[str, float],
    *,
    label: str,
    families: list[str],
) -> dict[str, Any]:
    actual = _portion_macros_sum(foods, grams)
    items = [_item_dict(food, g) for food, g in zip(foods, grams)]
    return {
        'label': label,
        'families': families,
        'items': items,
        'kcals': round(actual['kcals'], 1),
        'proteins': round(actual['proteins'], 1),
        'lipids': round(actual['lipids'], 1),
        'carbs': round(actual['carbs'], 1),
        'delta_kcals': round(actual['kcals'] - target['kcals'], 1),
        'delta_proteins': round(actual['proteins'] - target['proteins'], 1),
        'delta_lipids': round(actual['lipids'] - target['lipids'], 1),
        'delta_carbs': round(actual['carbs'] - target['carbs'], 1),
        'score': round(meal_score(target, actual), 4),
        'within_tol': macros_close(target, actual),
    }


def solve_meal_foods(foods: list, target: dict[str, float], *, relax_bounds: bool = False) -> dict[str, Any] | None:
    """Cale 1 à 4 aliments sur les macros du repas."""
    foods = [f for f in foods if f is not None]
    if not foods or target.get('kcals', 0) <= 0:
        return None
    raw = None
    if len(foods) == 1:
        kcal = _f(getattr(foods[0], 'kcal', 0))
        if kcal <= 0:
            return None
        raw = [target['kcals'] / kcal * 100.0]
    elif len(foods) == 3:
        raw = _exact_three(foods, target) or _least_squares(foods, target)
    else:
        raw = _least_squares(foods, target)
    if not raw:
        return None
    grams = [round_portion(g, food, relax_bounds=relax_bounds) for g, food in zip(raw, foods)]
    if any(g <= 0 for g in grams):
        return None
    slack = 0.50 if relax_bounds else 0.15
    if not all(_in_bounds(g, food, slack=slack) for g, food in zip(grams, foods)):
        grams = [float(max(5, min(600, round(g)))) for g in raw]
        if not all(_in_bounds(g, food, slack=0.55 if relax_bounds else 0.45) for g, food in zip(grams, foods)):
            return None
    families = []
    labels = []
    for food in foods:
        fam = classify_food(food)
        families.append((fam or {}).get('id') or 'custom')
        labels.append((fam or {}).get('label') or (getattr(food, 'name', '') or 'Aliment'))
    label = ' + '.join(labels)
    return _combo_payload(foods, grams, target, label=label, families=families)


def solve_carb_snack(foods: list, target: dict[str, float]) -> dict[str, Any] | None:
    """Collation : 1 féculent calé sur les glucides, éventuellement + un lipide."""
    foods = [f for f in foods if f is not None]
    if not foods:
        return None
    if len(foods) >= 2:
        return solve_meal_foods(foods, target)
    food = foods[0]
    carbs = _f(getattr(food, 'carbs', 0))
    if carbs <= 0 or target.get('carbs', 0) <= 0:
        return solve_meal_foods(foods, target)
    raw = target['carbs'] / carbs * 100.0
    grams = [round_portion(raw, food)]
    if grams[0] <= 0 or not _in_bounds(grams[0], food, slack=0.15):
        grams = [float(max(5, min(600, round(raw))))]
        if not _in_bounds(grams[0], food, slack=0.45):
            return None
    fam = classify_food(food)
    label = (fam or {}).get('label') or (getattr(food, 'name', '') or 'Aliment')
    families = [(fam or {}).get('id') or 'custom']
    return _combo_payload(foods, grams, target, label=label, families=families)


def _meal_food_ids(entries: Iterable) -> set[int]:
    ids: set[int] = set()
    for entry in entries or []:
        fid = getattr(entry, 'food_id', None)
        if fid is None:
            food = getattr(entry, 'food', None)
            fid = getattr(food, 'id', None)
        if fid is not None:
            ids.add(int(fid))
    return ids


def _meal_families(entries: Iterable) -> set[str]:
    fams: set[str] = set()
    for entry in entries or []:
        food = getattr(entry, 'food', None)
        fam = classify_food(food) if food is not None else None
        if fam:
            fams.add(fam['id'])
    return fams


def find_meal_equivalents(
    entries: Iterable,
    foods: Iterable,
    *,
    limit: int = TOP_N,
) -> list[dict[str, Any]]:
    """Propose des repas muscu dont les macros collent au repas prévu."""
    entry_list = list(entries or [])
    target = meal_target_from_entries(entry_list)
    if target['kcals'] < 80 or (target['proteins'] + target['carbs'] + target['lipids']) < 8:
        return []
    index = index_staples(foods)
    original_ids = _meal_food_ids(entry_list)
    original_fams = _meal_families(entry_list)
    results: list[dict[str, Any]] = []
    seen_keys: set[tuple] = set()

    orig_proteins = {f for f in original_fams if (_family_by_id(f) or {}).get('role') == 'protein'}
    orig_carbs = {f for f in original_fams if (_family_by_id(f) or {}).get('role') == 'carb'}

    def _consider(foods_combo, families, label, solved):
        if solved is None or not solved.get('within_tol'):
            return
        combo_ids = tuple(sorted(int(getattr(f, 'id')) for f in foods_combo))
        if combo_ids in seen_keys:
            return
        combo_protein = next((f for f in families if (_family_by_id(f) or {}).get('role') == 'protein'), None)
        combo_carb = next((f for f in families if (_family_by_id(f) or {}).get('role') == 'carb'), None)
        if combo_protein and combo_carb and combo_protein in orig_proteins and combo_carb in orig_carbs:
            return
        if not combo_protein and combo_carb and combo_carb in orig_carbs:
            return
        if original_fams and set(families) <= original_fams and len(families) >= 2:
            return
        if set(int(getattr(f, 'id')) for f in foods_combo) <= original_ids:
            return
        solved['label'] = label
        solved['families'] = families
        results.append(solved)
        seen_keys.add(combo_ids)

    for protein_id, carb_id, fat_id, label in TEMPLATES:
        proteins = pick_staple_candidates(index, protein_id, limit=3)
        carbs = pick_staple_candidates(index, carb_id, limit=4) if carb_id else [None]
        fats = pick_staple_candidates(index, fat_id, limit=2) if fat_id else [None]
        if not proteins or (carb_id and not carbs) or (fat_id and not fats):
            continue
        best = None
        best_combo = None
        best_families = None
        best_rank = None
        for protein in proteins:
            for carb in carbs:
                for fat in fats:
                    foods_combo = [protein]
                    families = [classify_food(protein)['id'] if classify_food(protein) else protein_id]
                    if carb is not None:
                        foods_combo.append(carb)
                        families.append(carb_id)
                    if fat is not None:
                        foods_combo.append(fat)
                        families.append(fat_id)
                    solved = solve_meal_foods(foods_combo, target)
                    if solved is None or not solved['within_tol']:
                        continue
                    grams = [item['quantity'] for item in solved['items']]
                    rank = solved['score'] + 0.25 * _portion_penalty(foods_combo, grams)
                    if best is None or rank < best_rank or (
                        rank == best_rank and abs(solved['delta_kcals']) < abs(best['delta_kcals'])
                    ):
                        best = solved
                        best_combo = foods_combo
                        best_families = families
                        best_rank = rank
        if best is not None:
            _consider(best_combo, best_families, label, best)

    if target['proteins'] < 12 or len(results) < 3:
        for carb_id, fat_id, label in CARB_SNACKS:
            carbs = pick_staple_candidates(index, carb_id, limit=3)
            fats = pick_staple_candidates(index, fat_id, limit=2) if fat_id else [None]
            if not carbs or (fat_id and not fats):
                continue
            best = None
            best_combo = None
            best_families = None
            for carb in carbs:
                for fat in fats:
                    foods_combo = [carb]
                    families = [carb_id]
                    if fat is not None:
                        foods_combo.append(fat)
                        families.append(fat_id)
                    solved = solve_carb_snack(foods_combo, target) if fat is None else solve_meal_foods(foods_combo, target)
                    if solved is None or not solved['within_tol']:
                        continue
                    if best is None or solved['score'] < best['score']:
                        best = solved
                        best_combo = foods_combo
                        best_families = families
            if best is not None:
                _consider(best_combo, best_families, label, best)

    results.sort(key=lambda r: (r['score'], abs(r['delta_kcals']), r['label']))

    # Diversité : un représentant par (protéine, glucide)
    picked: list[dict[str, Any]] = []
    seen_pair: set[tuple[str, str]] = set()
    for row in results:
        fams = row.get('families') or []
        protein = next((f for f in fams if (_family_by_id(f) or {}).get('role') == 'protein'), fams[0] if fams else '')
        carb = next((f for f in fams if (_family_by_id(f) or {}).get('role') == 'carb'), '')
        key = (protein, carb)
        if key in seen_pair:
            continue
        seen_pair.add(key)
        picked.append(row)
        if len(picked) >= max(1, int(limit or TOP_N)):
            break
    kcal_cap = max(55.0, abs(target['kcals']) * 0.08)
    close = [row for row in picked if abs(row.get('delta_kcals') or 0) <= kcal_cap]
    return close if len(close) >= 3 else picked


def option_signature(items: Iterable[dict[str, Any]]) -> tuple:
    rows = []
    for raw in items or []:
        try:
            rows.append((int(raw.get('food_id')), round(float(raw.get('quantity') or 0), 1)))
        except (TypeError, ValueError, AttributeError):
            continue
    return tuple(sorted(rows))
