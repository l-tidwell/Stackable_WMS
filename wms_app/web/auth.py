from flask import flash, redirect, render_template, request, session, url_for

from wms_app.web.core import app, current_user, login_required, warehouse


@app.get("/")
def home():
    if current_user():
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Username and password are required.", "error")
            return render_template("login.html")

        if warehouse.user_manager.login(username, password):
            session["user_id"] = warehouse.user_manager.current_user.user_id
            flash("Logged in successfully.", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid username/password or inactive user.", "error")

    return render_template("login.html")


@app.post("/logout")
@login_required
def logout():
    warehouse.user_manager.logout()
    session.pop("user_id", None)
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))
