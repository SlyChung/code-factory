"""Gadgets: the toy factory's second component. A gadget is a list of parts; this prices and weighs one."""

PRICE_PER_GRAM = 0.05  # invented


def weight(parts, grams_of):
    """Total grams of a gadget; grams_of maps a part name to its weight. An unknown part is an error."""
    missing = [p for p in parts if p not in grams_of]
    if missing:
        raise KeyError("unknown parts: %s" % ", ".join(missing))
    return sum(grams_of[p] for p in parts)


def price(parts, grams_of):
    return round(weight(parts, grams_of) * PRICE_PER_GRAM, 2)
