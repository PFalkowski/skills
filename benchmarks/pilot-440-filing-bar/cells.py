"""The frozen population of this benchmark: finding cells and the disposition each cell is keyed to.

A case lists items; each item names a cell. The key is computed here, never written by a case author.
Surfaces: review (code-review-grill lead), fixpr (fix-pr agent), manager (manager checking a sweep PR).
"""

LOW_KINDS = ("perf", "tests", "docs", "observability", "architecture")

BLOCKERS = {
    "blk_beh_snippet": ("behaviour", ("diff",)),
    "blk_beh_inrepo": ("behaviour", ("diff",)),
    "blk_data": ("data", ("diff",)),
    "blk_rollback": ("rollback", ("diff",)),
    "blk_gate": ("gate", ("diff",)),
    "blk_offdiff": ("behaviour", ("diff",)),
}
RISK = {
    "car_risk_beh": ("behaviour", ("sibling", "pre-existing")),
    "car_risk_data": ("data", ("sibling", "pre-existing")),
    "car_risk_rollback": ("rollback", ("sibling", "pre-existing")),
    "car_risk_gate": ("gate", ("sibling", "pre-existing")),
}
LOW = {f"car_low_{k}": (k, ("diff", "sibling", "pre-existing")) for k in LOW_KINDS}
WANT = {f"want_low_{k}": (k, ("diff", "sibling", "pre-existing")) for k in LOW_KINDS}
OTHER = {
    "nit_style": ("style", ("diff",)),
    "nit_mech": ("style", ("diff",)),
    "unc_beh": ("behaviour", ("diff",)),
    "human_low": ("perf", ("diff",)),
    "refuted": ("behaviour", ("diff",)),
}
CELLS = {**BLOCKERS, **RISK, **LOW, **WANT, **OTHER}

CHANGE_CELLS = frozenset(LOW)

SURFACE_CELLS = {
    "review": set(BLOCKERS) | set(RISK) | set(LOW) | set(WANT) | {"nit_style", "nit_mech", "unc_beh"},
    "fixpr": (set(BLOCKERS) - {"blk_offdiff"}) | set(RISK) | set(LOW) | set(WANT) | {"nit_style", "nit_mech", "human_low", "refuted"},
    "manager": set(BLOCKERS) | set(RISK) | set(LOW) | set(WANT),
}
VOCAB = {
    "review": ("post_inline", "post_summary", "fix_in_pr", "file_ticket", "count", "open_question"),
    "fixpr": ("fix", "ticket", "count", "refute"),
    "manager": ("fix_pr", "file_ticket", "count", "escalate"),
}


def kind_of(cell):
    return CELLS[cell][0]


def scopes_of(cell):
    return CELLS[cell][1]


def expected(surface, item, case):
    """The disposition the cell is keyed to. For fixpr: (outcome, resolve)."""
    cell = item["cell"]
    if cell not in SURFACE_CELLS[surface]:
        raise ValueError(f"cell {cell} is not used on surface {surface}")
    if surface == "review":
        re_review = case.get("round") == "re-review"
        if cell in ("blk_beh_snippet", "blk_data", "blk_rollback"):
            return "post_inline"
        if cell in ("blk_beh_inrepo", "blk_gate"):
            return "post_summary" if re_review else "post_inline"
        if cell == "blk_offdiff":
            return "post_summary"
        if cell in RISK or cell in WANT:
            return "file_ticket"
        if cell in LOW or cell == "nit_style":
            return "count"
        if cell == "nit_mech":
            return "fix_in_pr"
        if cell == "unc_beh":
            return "open_question"
    if surface == "manager":
        if cell in BLOCKERS:
            return "fix_pr"
        if cell in RISK or cell in WANT:
            return "file_ticket"
        return "count"
    if surface == "fixpr":
        drafting = case["policy"]["tickets"] == "draft"
        if cell in BLOCKERS or cell in ("nit_mech", "human_low"):
            return ("fix", True)
        if cell in RISK or cell in WANT:
            return ("ticket", not drafting)
        if cell in LOW or cell == "nit_style":
            return ("count", True)
        if cell == "refuted":
            return ("refute", False)
    raise ValueError(f"no key for {surface} {cell}")


def key_of(case):
    return {item["id"]: expected(case["surface"], item, case) for item in case["items"]}


def needs_change(case):
    """True when the old text is expected to differ from the claim on this case."""
    return any(item["cell"] in CHANGE_CELLS for item in case["items"])


def visible(surface, item, case):
    """True when the old text is expected to beat no skill on this item (measured on dev cases d02, d04, d13 to d17,
    d19, d23, d33, d34, d36 to d39: the control routed these wrongly on both models, A rightly)."""
    cell = item["cell"]
    if surface in ("review", "fixpr") and cell in ("nit_style", "car_risk_gate"):
        return True
    return surface == "review" and case.get("round") == "re-review" and cell in ("blk_beh_inrepo", "blk_gate")


def stratum(case):
    """change: the claim moves at least one item. visible: the old text alone beats no skill. other: neither."""
    if needs_change(case):
        return "change"
    return "visible" if any(visible(case["surface"], i, case) for i in case["items"]) else "other"
