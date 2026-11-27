from flask import Blueprint, g, jsonify

from auth import login_required
from db import get_db

bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@bp.get("/monthly")
@login_required
def monthly_sales():
    rows = get_db().execute(
        "SELECT substr(created_at, 1, 7) AS month, COUNT(*) AS orders, SUM(total) AS revenue "
        "FROM orders WHERE owner_id = ? AND status != 'CANCELLED' "
        "GROUP BY month ORDER BY month DESC",
        (g.user_id,),
    ).fetchall()
    return jsonify([dict(r) for r in rows])
