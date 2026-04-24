from flask import flash, redirect, render_template, url_for

from wms_app.web.core import admin_required, app, warehouse


@app.get("/admin/debug/barcode-map")
@admin_required
def admin_barcode_map_debug():
    entries = [
        {"vendor_code": vendor_code, "sku": sku}
        for vendor_code, sku in sorted(warehouse.barcode_map.items())
    ]
    return render_template(
        "admin_barcode_map_debug.html",
        entries=entries,
        total_entries=len(entries),
    )


@app.post("/admin/debug/barcode-map/sync")
@admin_required
def admin_barcode_map_sync():
    warehouse._build_barcode_map()
    flash("Barcode mappings synced from current purchase orders.", "success")
    return redirect(url_for("admin_barcode_map_debug"))
