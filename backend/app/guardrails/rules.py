"""Food safety rules. Plain code, so no prompt or description can override them."""

HIGH_VALUE_LIMIT = 2000
DIETS = {"veg", "jain", "eggetarian", "nonveg"}
UNCERTAIN = ("unknown", "may contain", "not specified", "trace")


class GuardrailError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code


TRACKED = {"dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"}  # in the dataset
ALIASES = {"milk": "dairy", "lactose": "dairy", "wheat": "gluten", "soya": "soy",
           "prawn": "shellfish", "shrimp": "shellfish", "crab": "shellfish", "seafood": "shellfish",
           "cashew": "tree_nut", "almond": "tree_nut", "walnut": "tree_nut", "groundnut": "peanut"}


def normalize_allergen(name: str) -> str:
    name = name.strip().lower().replace(" ", "_").replace("-", "_")
    name = name[:-1] if name.endswith("s") else name  # peanuts -> peanut
    return ALIASES.get(name, name)


def blocked_allergens(names) -> set[str]:
    blocked = {normalize_allergen(a) for a in names}
    if "nut" in blocked:  # "nuts" means both kinds
        blocked = (blocked - {"nut"}) | {"peanut", "tree_nut"}
    return blocked


def check_dish(user: dict, dish: dict) -> None:
    """Raise unless this dish is safe for this user.

    Expected dish fields: diet ('veg' | 'egg' | 'nonveg'), jain (bool),
    allergens (list, or None when unknown).
    """
    diet, kind = user["diet"], dish.get("diet")
    allowed = {
        "veg": kind == "veg",
        "jain": kind == "veg" and dish.get("jain") is True,
        "eggetarian": kind in ("veg", "egg"),
        "nonveg": kind in ("veg", "egg", "nonveg"),
    }.get(diet, False)
    if not allowed:
        raise GuardrailError("DIET_VIOLATION", f"{dish['name']} is not allowed for a {diet} diet")

    blocked = blocked_allergens(user.get("allergens", []))
    if not blocked:
        return
    found = dish.get("allergens")
    if found is None or any(word in a.lower() for a in found for word in UNCERTAIN):
        raise GuardrailError("ALLERGEN_UNCERTAIN", f"Allergen data for {dish['name']} is incomplete")
    if blocked - TRACKED:  # the data cannot tell us about this allergen
        raise GuardrailError("ALLERGEN_UNCERTAIN",
                             f"No data for allergen: {', '.join(sorted(blocked - TRACKED))}")
    hits = blocked & {normalize_allergen(a) for a in found}
    if hits:
        raise GuardrailError("ALLERGEN_VIOLATION", f"{dish['name']} contains {', '.join(sorted(hits))}")


def is_safe(user: dict, dish: dict) -> bool:
    try:
        check_dish(user, dish)
        return True
    except GuardrailError:
        return False
