from flask import Blueprint, render_template

from ml import nlu, predictor
from routes.auth import login_required

bp = Blueprint("ai", __name__)


@bp.route("/model")
@login_required
def model_info():
    metrics = predictor.load_metrics()
    return render_template("model.html", m=metrics, nlu_stats=nlu.evaluate())
