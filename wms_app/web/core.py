from __future__ import annotations

from functools import wraps
from pathlib import Path

from flask import Flask, flash, redirect, session, url_for

from wms_app.services.warehouse import Warehouse


PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = PROJECT_ROOT / "templates"
STATIC_DIR = PROJECT_ROOT / "static"


app = Flask(__name__, template_folder=str(TEMPLATES_DIR), static_folder=str(STATIC_DIR))
app.config["SECRET_KEY"] = "change-me-in-production"

warehouse = Warehouse("Main Warehouse", 10000)


@app.context_processor
def inject_globals():
    return {"warehouse": warehouse}


@app.before_request
def load_user_from_session() -> None:
    user_id = session.get("user_id")
    if user_id and user_id in warehouse.user_manager.users:
        warehouse.user_manager.current_user = warehouse.user_manager.users[user_id]
    else:
        warehouse.user_manager.current_user = None


def current_user():
    return warehouse.user_manager.current_user


def login_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapper


def admin_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return redirect(url_for("login"))
        if user.role != "admin":
            flash("Administrator access required.", "error")
            return redirect(url_for("dashboard"))
        return view_func(*args, **kwargs)

    return wrapper


def checkin_status_display(shipment) -> str:
    if shipment.status == "checked_in":
        return "Complete"
    if shipment.status == "discrepancies":
        return "Complete (Discrepancies)"
    if shipment.status == "in_progress" or shipment.scanned_items:
        return "In Progress"
    return "Not Started"
