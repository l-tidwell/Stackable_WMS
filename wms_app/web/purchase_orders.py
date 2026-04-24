import os
from pathlib import Path
import tempfile

from flask import flash, redirect, render_template, request, url_for

from wms_app.web.core import admin_required, app, login_required, warehouse


@app.get("/purchase-orders")
@login_required
def purchase_orders():
    pos = sorted(warehouse.po_db.list_pos(), key=lambda po: po.po_number)
    po_totals = []
    total_across_pos = 0.0

    for po in pos:
        po_total = 0.0
        for po_item in po.items.values():
            po_total += (po_item.unit_price or 0.0) * (po_item.qty_ordered or 0)
        total_across_pos += po_total
        po_totals.append({"po": po, "po_total": po_total})

    return render_template(
        "purchase_orders.html",
        po_totals=po_totals,
        total_across_pos=total_across_pos,
    )


@app.post("/purchase-orders/import")
@admin_required
def import_purchase_orders():
    uploaded = request.files.get("po_file")
    duplicate_mode = request.form.get("duplicate_mode", "skip")

    if not uploaded or not uploaded.filename:
        flash("Please select a CSV or JSON file.", "error")
        return redirect(url_for("purchase_orders"))

    suffix = Path(uploaded.filename).suffix.lower()
    if suffix not in {".csv", ".json"}:
        flash("File must be CSV or JSON.", "error")
        return redirect(url_for("purchase_orders"))

    if duplicate_mode not in {"skip", "update", "overwrite"}:
        duplicate_mode = "skip"

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        uploaded.save(tmp.name)
        tmp_path = tmp.name

    existing_keys = set(warehouse.po_db.orders.keys())

    try:
        if suffix == ".csv":
            changed = warehouse.po_db.import_csv(tmp_path, duplicate_mode=duplicate_mode)
        else:
            changed = warehouse.po_db.import_json(tmp_path, duplicate_mode=duplicate_mode)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    warehouse._build_barcode_map()
    new_keys = [k for k in warehouse.po_db.orders.keys() if k not in existing_keys]
    flash(
        f"Imported/updated {changed} PO(s). Duplicate mode: {duplicate_mode}. New POs: {len(new_keys)}.",
        "success",
    )
    return redirect(url_for("purchase_orders"))
