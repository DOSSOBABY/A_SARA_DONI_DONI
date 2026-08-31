"""API de notifications — interrogée périodiquement par le navigateur (polling)
pour déclencher une notification navigateur (Web Notification API) quand un
nouveau message de support arrive, sans recharger la page.

Note honnêteté technique : il s'agit d'une notification LOCALE au navigateur,
déclenchée par sondage régulier tant que l'onglet est ouvert — pas d'un vrai
push serveur (FCM/APNs/webpush) qui fonctionnerait même application fermée.
Cela suffit pour la démonstration ; un vrai push serait à ajouter en production.
"""
from flask import Blueprint, jsonify
from flask_login import login_required, current_user

from services.support import compter_non_lus

notifications_api_bp = Blueprint("notifications_api", __name__, url_prefix="/api/notifications")


@notifications_api_bp.route("/etat")
@login_required
def etat():
    non_lus = compter_non_lus(current_user._get_current_object())
    return jsonify({"non_lus": non_lus})
