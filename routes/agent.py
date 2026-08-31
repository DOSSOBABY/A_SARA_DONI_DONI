from flask import Blueprint, redirect, url_for
from flask_login import login_required, current_user

from services.support import vue_liste_staff, vue_thread_staff

agent_bp = Blueprint("agent", __name__, url_prefix="/agent")


def _require_agent():
    from models import Agent
    return isinstance(current_user._get_current_object(), Agent)


@agent_bp.route("/dashboard")
@login_required
def dashboard():
    """Un agent n'a pas de tableau de bord propre : son espace, c'est le support."""
    if not _require_agent():
        return redirect(url_for("auth.connexion"))
    return redirect(url_for("agent.support_liste"))


@agent_bp.route("/support")
@login_required
def support_liste():
    if not _require_agent():
        return redirect(url_for("auth.connexion"))
    return vue_liste_staff("agent.support_liste", "agent.support_thread")


@agent_bp.route("/support/<int:conversation_id>", methods=["GET", "POST"])
@login_required
def support_thread(conversation_id):
    if not _require_agent():
        return redirect(url_for("auth.connexion"))
    return vue_thread_staff(
        conversation_id, current_user.telephone, "agent.support_liste", "agent.support_thread"
    )
