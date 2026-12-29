def allocate(amount_minor, ratios):
    total = sum(ratios)
    return [round(amount_minor * r / total) for r in ratios]
