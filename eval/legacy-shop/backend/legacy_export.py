"""CSV export of all orders, from the first version of ShopLite."""
import csv
import io

from flask import Blueprint, Response

from db import get_db

bp = Blueprint("legacy_export", __name__, url_prefix="/api/export")


@bp.get("/orders.csv")
def export_orders():
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id", "customer_id", "status", "total", "created_at"])
    for row in get_db().execute("SELECT id, customer_id, status, total, created_at FROM orders"):
        writer.writerow(list(row))
    return Response(out.getvalue(), mimetype="text/csv")
