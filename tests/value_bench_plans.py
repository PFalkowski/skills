"""What the tests of the two version comparisons need from a plan. The committed plans change with every declared run."""


def undeclare(adapter):
    """Puts a loaded adapter back to the time before any declaration: the first pool, none spent, no version B."""
    adapter.PLAN.update(pool="first", spent_pools=[])
    adapter.PLAN["calibration"].update(open=True, result=None)
    adapter.VERSIONS["b"] = None
    adapter.SMOKE_ARMS = tuple(arm for arm in adapter.SMOKE_ARMS if arm.endswith("-a"))
