from orders import order_total


def test_no_discount_below_threshold():
    assert order_total([{"quantity": 2, "unit_price": 40.0}]) == 80.0


def test_discount_applies_from_100():
    # Shop owners asked for "100 EUR or more", see the README.
    assert order_total([{"quantity": 1, "unit_price": 100.0}]) == 90.0


def test_discount_above_threshold():
    assert order_total([{"quantity": 3, "unit_price": 50.0}]) == 135.0
