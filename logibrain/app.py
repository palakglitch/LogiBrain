import secrets
from datetime import datetime

from flask import Flask, abort, g, render_template, request, session

import config
import db


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(config)
    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    from routes.auth import bp as auth_bp
    from routes.main import bp as main_bp
    from routes.tracking import bp as tracking_bp
    from routes.ai import bp as ai_bp
    from routes.address import bp as address_bp
    from routes.notifications import bp as notifications_bp
    from routes.history import bp as history_bp
    from routes.profile import bp as profile_bp
    from routes.assistant import bp as assistant_bp
    from routes.parcels import bp as parcels_bp
    from routes.schedule import bp as schedule_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(tracking_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(address_bp)
    app.register_blueprint(schedule_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(history_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(assistant_bp)
    app.register_blueprint(parcels_bp)

    @app.errorhandler(400)
    def bad_request(error):
        return render_template("error.html", title="That didn't work",
                               message=getattr(error, "description", "Please go back and try again.")), 400

    @app.errorhandler(500)
    def server_error(_error):
        return render_template("error.html", title="Something went wrong",
                               message="An unexpected error happened. Please try again."), 500

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    @app.before_request
    def load_user_and_check_csrf():
        user_id = session.get("user_id")
        g.user = None
        if user_id is not None:
            g.user = db.get_db().execute(
                "SELECT user_id, name, email, phone FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if request.method == "POST":
            token = session.get("_csrf")
            if not token or token != request.form.get("_csrf"):
                abort(400, "Form expired. Go back, reload the page and try again.")

    @app.context_processor
    def inject_globals():
        if "_csrf" not in session:
            session["_csrf"] = secrets.token_hex(16)
        unread = 0
        if g.get("user"):
            unread = db.get_db().execute(
                "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0",
                (g.user["user_id"],)).fetchone()[0]
        return {"csrf_token": session["_csrf"], "current_user": g.get("user"), "unread_count": unread}

    @app.template_filter("pretty_date")
    def pretty_date(value):
        try:
            return datetime.strptime(value[:10], "%Y-%m-%d").strftime("%d %b %Y")
        except (TypeError, ValueError):
            return "Not available"

    @app.template_filter("pretty_dt")
    def pretty_dt(value):
        try:
            return datetime.strptime(value[:16], "%Y-%m-%d %H:%M").strftime("%d %b, %I:%M %p")
        except (TypeError, ValueError):
            return "Not available"

    @app.template_filter("status_class")
    def status_class(status):
        return {
            "Order Confirmed": "st-info", "Processing": "st-info",
            "Shipped": "st-blue", "In Transit": "st-blue",
            "Out for Delivery": "st-purple", "Delivered": "st-green", "Available for Pickup": "st-purple", "Cancelled": "st-grey", "Returned": "st-amber",
            "Delayed": "st-red", "Delivery Attempted": "st-amber",
        }.get(status, "st-info")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
