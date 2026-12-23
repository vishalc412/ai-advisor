"""HTTP layer for the rates service (invented demo code)."""
from app.rates import quote


def handle_quote(params: dict) -> dict:
    cents = quote(params["zone"], int(params["weight_kg"]))
    return {"zone": params["zone"], "price_cents": cents}
