def allocate(amount_minor, ratios):
    if not ratios or any(r < 0 for r in ratios) or not any(ratios):
        raise ValueError("ratios must be non-empty, non-negative and not all zero")
    total = sum(ratios)
    magnitude = abs(amount_minor)
    shares = [magnitude * r // total for r in ratios]
    remainders = [magnitude * r % total for r in ratios]
    leftover = magnitude - sum(shares)
    order = sorted(range(len(ratios)), key=lambda i: (-remainders[i], i))
    for i in order[:leftover]:
        shares[i] += 1
    sign = -1 if amount_minor < 0 else 1
    return [sign * s for s in shares]
