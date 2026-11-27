from flask import Blueprint, g, jsonify, request

from auth import login_required
from db import get_db

bp = Blueprint("customers", __name__, url_prefix="/api/customers")


@bp.get("")
@login_required
def list_customers():
    rows = get_db().execute(
        "SELECT id, name, email, phone FROM customers WHERE owner_id = ? ORDER BY name",
        (g.user_id,),
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.post("")
@login_required
def create_customer():
    data = request.get_json(force=True)
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    if not name:
        return jsonify(error="Name is required"), 400
    if "@" not in email:
        return jsonify(error="Invalid email address"), 400
    db = get_db()
    cur = db.execute(
        "INSERT INTO customers (owner_id, name, email, phone) VALUES (?, ?, ?, ?)",
        (g.user_id, name, email, (data.get("phone") or "").strip() or None),
    )
    db.commit()
    return jsonify(id=cur.lastrowid), 201


@bp.delete("/<int:customer_id>")
@login_required
def delete_customer(customer_id):
    db = get_db()
    db.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
    db.commit()
    return "", 204
