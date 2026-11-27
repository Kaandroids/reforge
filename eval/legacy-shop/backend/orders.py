import datetime

from flask import Blueprint, g, jsonify, request

import config
from auth import login_required
from db import get_db

bp = Blueprint("orders", __name__, url_prefix="/api/orders")

STATUSES = ("PENDING", "SHIPPED", "CANCELLED", "REFUNDED")


def order_total(items):
    subtotal = sum(i["quantity"] * i["unit_price"] for i in items)
    if subtotal > config.DISCOUNT_THRESHOLD:
        subtotal = subtotal * (1 - config.DISCOUNT_RATE)
    return round(subtotal, 2)


@bp.get("")
@login_required
def list_orders():
    rows = get_db().execute(
        "SELECT o.id, o.status, o.total, o.created_at, c.name AS customer "
        "FROM orders o JOIN customers c ON c.id = o.customer_id "
        "WHERE o.owner_id = ? ORDER BY o.created_at DESC",
        (g.user_id,),
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("")
@login_required
def create_order():
    data = request.get_json(force=True)
    items = data.get("items") or []
    if not items:
        return jsonify(error="An order needs at least one item"), 400
    for item in items:
        if not item.get("product"):
            return jsonify(error="Every item needs a product"), 400
    db = get_db()
    cur = db.execute(
        "INSERT INTO orders (owner_id, customer_id, status, total, created_at) "
        "VALUES (?, ?, 'PENDING', ?, ?)",
        (g.user_id, data.get("customer_id"), order_total(items),
         datetime.datetime.utcnow().isoformat()),
    )
    for item in items:
        db.execute(
            "INSERT INTO order_items (order_id, product, quantity, unit_price) VALUES (?, ?, ?, ?)",
            (cur.lastrowid, item["product"], int(item["quantity"]), float(item["unit_price"])),
        )
    db.commit()
    return jsonify(id=cur.lastrowid, total=order_total(items)), 201


def _own_order(order_id):
    return get_db().execute(
        "SELECT * FROM orders WHERE id = ? AND owner_id = ?", (order_id, g.user_id)
    ).fetchone()


@bp.post("/<int:order_id>/cancel")
@login_required
def cancel_order(order_id):
    order = _own_order(order_id)
    if order is None:
        return jsonify(error="Order not found"), 404
    if order["status"] != "PENDING":
        return jsonify(error="Only pending orders can be cancelled"), 409
    db = get_db()
    db.execute("UPDATE orders SET status = 'CANCELLED' WHERE id = ?", (order_id,))
    db.commit()
    return jsonify(ok=True)


@bp.post("/<int:order_id>/ship")
@login_required
def ship_order(order_id):
    order = _own_order(order_id)
    if order is None:
        return jsonify(error="Order not found"), 404
    if order["status"] != "PENDING":
        return jsonify(error="Only pending orders can be shipped"), 409
    db = get_db()
    db.execute("UPDATE orders SET status = 'SHIPPED' WHERE id = ?", (order_id,))
    db.commit()
    return jsonify(ok=True)
