"""Shipping rates for Northwind Freight (invented demo code)."""

ZONES = {"north": 1200, "south": 1450, "east": 1325, "west": 1580}  # base price in cents


def quote(zone: str, weight_kg: int) -> int:
    """Return the price in cents for one parcel."""
    if zone not in ZONES:
        raise ValueError("unknown zone: %s" % zone)
    return ZONES[zone] + 85 * max(0, weight_kg - 1)
