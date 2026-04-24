from flask import render_template

from wms_app.web.core import app, login_required, warehouse


@app.get("/dashboard")
@login_required
def dashboard():
    shipments = warehouse.list_shipments()
    po_list = warehouse.po_db.list_pos()
    po_total_value = 0.0
    for po in po_list:
        for po_item in po.items.values():
            po_total_value += (po_item.unit_price or 0.0) * (po_item.qty_ordered or 0)

    stats = {
        "inventory_items": len(warehouse.list_items()),
        "shipments": len(shipments),
        "purchase_orders": len(po_list),
        "po_total_value": po_total_value,
    }

    return render_template("dashboard.html", stats=stats)
