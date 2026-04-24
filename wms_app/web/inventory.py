from flask import flash, redirect, render_template, request, url_for

from wms_app.services.warehouse import Item

from wms_app.web.core import admin_required, app, login_required, warehouse


@app.get("/inventory")
@login_required
def inventory():
    items = sorted(warehouse.list_items(), key=lambda i: i.item_id)
    return render_template("inventory.html", items=items)


@app.post("/inventory/add")
@admin_required
def add_inventory_item():
    item_id = request.form.get("item_id", "").strip().upper()
    name = request.form.get("name", "").strip()
    location = request.form.get("location", "").strip()

    try:
        quantity = int(request.form.get("quantity", "0"))
    except ValueError:
        flash("Quantity must be a number.", "error")
        return redirect(url_for("inventory"))

    if not item_id or not name or not location:
        flash("Item ID, name, quantity, and location are required.", "error")
        return redirect(url_for("inventory"))

    warehouse.add_item(Item(item_id=item_id, name=name, quantity=quantity, location=location))
    flash(f"Item {item_id} saved.", "success")
    return redirect(url_for("inventory"))


@app.post("/inventory/<item_id>/update")
@admin_required
def update_inventory_item(item_id: str):
    item = warehouse.get_item(item_id)
    if not item:
        flash("Item not found.", "error")
        return redirect(url_for("inventory"))

    name = request.form.get("name", item.name).strip()
    location = request.form.get("location", item.location).strip()

    try:
        quantity = int(request.form.get("quantity", item.quantity))
    except ValueError:
        flash("Quantity must be a number.", "error")
        return redirect(url_for("inventory"))

    if quantity < 0:
        flash("Quantity cannot be negative.", "error")
        return redirect(url_for("inventory"))

    if not warehouse.update_item_details(item_id, name=name, location=location):
        flash("Name and location cannot be blank.", "error")
        return redirect(url_for("inventory"))

    warehouse.update_item_quantity(
        item_id,
        quantity,
        "quick_edit",
        "web",
        f"Web edit to {quantity}",
    )
    flash(f"Updated item {item_id}.", "success")
    return redirect(url_for("inventory"))


@app.post("/inventory/<item_id>/delete")
@admin_required
def delete_inventory_item(item_id: str):
    item = warehouse.get_item(item_id)
    if not item:
        flash("Item not found.", "error")
        return redirect(url_for("inventory"))

    if warehouse.delete_item(item_id):
        flash(f"Deleted item {item_id}.", "success")
    else:
        flash(f"Failed to delete item {item_id}.", "error")
    return redirect(url_for("inventory"))
