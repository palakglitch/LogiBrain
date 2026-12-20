from flask import Blueprint, g, jsonify, render_template, request, session

import chatbot
from db import get_db
from routes.auth import login_required

bp = Blueprint("assistant", __name__)


@bp.route("/assistant")
@login_required
def index():
    session.pop("chat_ctx", None)          # opening the page starts a fresh conversation
    return render_template("assistant.html", chips=chatbot.WELCOME_CHIPS)


@bp.route("/assistant/ask", methods=["POST"])
@login_required
def ask():
    ctx = dict(session.get("chat_ctx", {}))
    result = chatbot.reply(get_db(), g.user, request.form.get("message", ""), ctx)
    session["chat_ctx"] = ctx
    return jsonify(result)
