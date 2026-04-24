from flask import flash, jsonify, redirect, render_template, request, url_for

from wms_app.web.core import app, checkin_status_display, login_required, warehouse


@app.get("/shipments")
@login_required
def shipments():
    shipment_rows = []
    for shipment in sorted(warehouse.list_shipments(), key=lambda s: s.shipment_id):
        shipment_rows.append(
            {
                "shipment": shipment,
                "status_label": checkin_status_display(shipment),
                "expected_units": sum(shipment.expected_items.values()),
                "scanned_units": sum(shipment.scanned_items.values()),
            }
        )
    return render_template("shipments.html", shipment_rows=shipment_rows)


def _checkin_item_rows(shipment):
    """Build the item rows list for the check-in detail view."""
    all_skus = sorted(set(shipment.expected_items) | set(shipment.scanned_items))
    rows = []
    for sku in all_skus:
        expected = shipment.expected_items.get(sku, 0)
        scanned = shipment.scanned_items.get(sku, 0)
        rows.append({"sku": sku, "expected": expected, "scanned": scanned, "diff": scanned - expected})
    return rows


@app.get("/checkin/<shipment_id>")
@login_required
def checkin_detail(shipment_id: str):
    shipment = warehouse.shipments.get(shipment_id)
    if shipment is None:
        flash(f"Shipment '{shipment_id}' not found.", "error")
        return redirect(url_for("shipments"))
    is_done = shipment.status in ("checked_in", "discrepancies")
    return render_template(
        "checkin_detail.html",
        shipment=shipment,
        status_label=checkin_status_display(shipment),
        item_rows=_checkin_item_rows(shipment),
        is_done=is_done,
    )


@app.post("/checkin/<shipment_id>/scan")
@login_required
def checkin_scan(shipment_id: str):
    shipment = warehouse.shipments.get(shipment_id)
    if shipment is None:
        return jsonify({"ok": False, "error": "Shipment not found"}), 404
    if shipment.status in ("checked_in", "discrepancies"):
        return jsonify({"ok": False, "error": "Check-in already finalised"}), 400

    sku = (request.form.get("sku") or "").strip().upper()
    if not sku:
        return jsonify({"ok": False, "error": "SKU is required"}), 400
    original_scan = sku
    sku = warehouse.barcode_map.get(sku, sku)
    try:
        qty = max(1, int(request.form.get("qty", 1)))
    except ValueError:
        qty = 1

    if sku in shipment.expected_items:
        shipment.scanned_items[sku] = shipment.scanned_items.get(sku, 0) + qty
    else:
        shipment.unexpected_items[sku] = shipment.unexpected_items.get(sku, 0) + qty

    if shipment.status == "pending":
        shipment.status = "in_progress"
    warehouse.save_shipments()

    # If request came from a browser form (non-fetch), redirect back
    if request.accept_mimetypes.accept_json and not request.accept_mimetypes.accept_html:
        return jsonify(
            {
                "ok": True,
                "scanned": shipment.scanned_items.get(sku, 0),
                "item_rows": _checkin_item_rows(shipment),
                "unexpected_items": shipment.unexpected_items,
            }
        )
    if original_scan != sku:
        flash(f"Scanned {qty}x {original_scan} -> matched to {sku}.", "success")
    else:
        flash(f"Scanned {qty}x {sku}.", "success")
    return redirect(url_for("checkin_detail", shipment_id=shipment_id))


@app.post("/checkin/<shipment_id>/finish")
@login_required
def checkin_finish(shipment_id: str):
    shipment = warehouse.shipments.get(shipment_id)
    if shipment is None:
        flash(f"Shipment '{shipment_id}' not found.", "error")
        return redirect(url_for("shipments"))

    all_skus = set(shipment.expected_items) | set(shipment.scanned_items)
    has_discrepancy = any(
        shipment.scanned_items.get(s, 0) != shipment.expected_items.get(s, 0)
        for s in all_skus
    ) or bool(shipment.unexpected_items)

    for sku, qty in shipment.scanned_items.items():
        warehouse.receive_inventory(sku, qty, source=f"shipment:{shipment_id}")

    shipment.status = "discrepancies" if has_discrepancy else "checked_in"
    warehouse.save_shipments()
    flash(
        f"Check-in complete - status: {checkin_status_display(shipment)}",
        "success" if not has_discrepancy else "warning",
    )
    return redirect(url_for("checkin_detail", shipment_id=shipment_id))
