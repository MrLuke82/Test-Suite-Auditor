"""Calculate an order total using integer cents."""


def order_total(subtotal_cents: int, member: bool = False) -> int:
    if subtotal_cents < 0:
        raise ValueError("Subtotal cannot be negative")

    discount = 0
    if member and subtotal_cents >= 10000:
        discount = subtotal_cents // 10

    shipping = 0 if subtotal_cents >= 5000 else 599
    return subtotal_cents - discount + shipping
