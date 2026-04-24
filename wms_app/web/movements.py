from flask import render_template, request

from wms_app.web.core import app, login_required, warehouse


@app.get("/movements")
@login_required
def movements():
    try:
        page = max(1, int(request.args.get("page", "1")))
    except ValueError:
        page = 1

    page_size = 20
    sorted_movements = sorted(warehouse.stock_movements, key=lambda m: m.timestamp, reverse=True)
    total = len(sorted_movements)
    start = (page - 1) * page_size
    end = start + page_size
    rows = sorted_movements[start:end]

    return render_template(
        "movements.html",
        rows=rows,
        page=page,
        has_prev=page > 1,
        has_next=end < total,
        total=total,
    )
