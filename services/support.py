"""Messagerie de support entre les acteurs (École, Vendeur, Parent/Client) et l'admin.

Chaque acteur dispose d'une seule conversation avec l'équipe A Sara Doni Doni.
Côté admin, les conversations sont regroupées par type d'acteur — trois boîtes
distinctes (École, Vendeur, Parent/Client), comme demandé pour la démonstration.
"""
from datetime import datetime

from models import db, Conversation, MessageSupport, Utilisateur, Ecole, Vendeur
from services.audit import log_action

TYPES_ACTEUR = ["utilisateur", "ecole", "vendeur"]

_MODEL_PAR_TYPE = {"utilisateur": Utilisateur, "ecole": Ecole, "vendeur": Vendeur}

LABELS_BOITE = {
    "utilisateur": "Parents / Clients",
    "ecole": "Écoles",
    "vendeur": "Vendeurs",
}


def get_acteur(type_acteur, acteur_id):
    modele = _MODEL_PAR_TYPE.get(type_acteur)
    return modele.query.get(acteur_id) if modele else None


def nom_acteur(type_acteur, acteur_id):
    a = get_acteur(type_acteur, acteur_id)
    if not a:
        return "Compte supprimé"
    return a.nom_commerce if type_acteur == "vendeur" else a.nom


def get_ou_creer_conversation(type_acteur, acteur_id):
    conv = Conversation.query.filter_by(type_acteur=type_acteur, acteur_id=acteur_id).first()
    if not conv:
        conv = Conversation(type_acteur=type_acteur, acteur_id=acteur_id)
        db.session.add(conv)
        db.session.commit()
    return conv


def envoyer_message(conversation, auteur, contenu, identifiant_audit=None):
    """auteur: 'admin' ou 'acteur'. `identifiant_audit` (téléphone/code de l'expéditeur)
    trace l'envoi dans le journal d'audit RG-05 si fourni."""
    msg = MessageSupport(
        conversation_id=conversation.id,
        auteur=auteur,
        contenu=contenu.strip(),
        lu_par_admin=(auteur == "admin"),
        lu_par_acteur=(auteur == "acteur"),
    )
    conversation.derniere_activite = datetime.utcnow()
    db.session.add(msg)
    db.session.commit()

    if identifiant_audit:
        log_action(
            identifiant_audit, "message_support_envoye",
            f"conversation:{conversation.id} ({conversation.type_acteur}, expéditeur={auteur})",
        )
    return msg


def marquer_lu(conversation, lecteur):
    """lecteur: 'admin' ou 'acteur' — marque les messages de l'AUTRE partie comme lus."""
    champ = "lu_par_admin" if lecteur == "admin" else "lu_par_acteur"
    auteur_oppose = "acteur" if lecteur == "admin" else "admin"
    changement = False
    for m in conversation.messages:
        if m.auteur == auteur_oppose and not getattr(m, champ):
            setattr(m, champ, True)
            changement = True
    if changement:
        db.session.commit()


def construire_boites():
    """Construit les 3 boîtes (École/Vendeur/Parent-Client) avec leurs conversations —
    utilisé côté Admin ET côté Agent, qui partagent la même vue support."""
    boites = {}
    for type_acteur in TYPES_ACTEUR:
        convs = Conversation.query.filter_by(type_acteur=type_acteur).order_by(
            Conversation.derniere_activite.desc()
        ).all()
        boites[type_acteur] = {
            "label": LABELS_BOITE[type_acteur],
            "non_lus": sum(c.non_lus_admin for c in convs),
            "conversations": [
                {
                    "id": c.id,
                    "nom": nom_acteur(c.type_acteur, c.acteur_id),
                    "dernier_message": c.dernier_message,
                    "non_lus": c.non_lus_admin,
                    "derniere_activite": c.derniere_activite,
                }
                for c in convs
            ],
        }
    return boites


def vue_liste_staff(endpoint_liste, endpoint_thread):
    """Vue générique de la liste des boîtes support, partagée par Admin et Agent."""
    from flask import request, render_template

    boite = request.args.get("boite", "utilisateur")
    if boite not in TYPES_ACTEUR:
        boite = "utilisateur"

    return render_template(
        "support/liste.html", boites=construire_boites(), boite_active=boite,
        endpoint_liste=endpoint_liste, endpoint_thread=endpoint_thread,
    )


def vue_thread_staff(conversation_id, identifiant_audit, endpoint_liste, endpoint_thread):
    """Vue générique d'un fil de conversation côté équipe (Admin ou Agent)."""
    from flask import request, redirect, render_template, url_for

    conv = Conversation.query.get_or_404(conversation_id)

    if request.method == "POST":
        contenu = request.form.get("contenu", "").strip()
        if contenu:
            envoyer_message(conv, "admin", contenu, identifiant_audit=identifiant_audit)
        return redirect(url_for(endpoint_thread, conversation_id=conv.id))

    marquer_lu(conv, "admin")
    return render_template(
        "support/thread.html", conv=conv,
        nom=nom_acteur(conv.type_acteur, conv.acteur_id),
        label_type=LABELS_BOITE[conv.type_acteur],
        endpoint_liste=endpoint_liste,
    )


def compter_non_lus(entite):
    """Nombre de messages non lus pour l'entité connectée (Admin/Agent/Utilisateur/Ecole/Vendeur).
    Réutilisé par la nav (badge) et par l'API de notifications (polling).
    Admin et Agent partagent les mêmes boîtes support (côté équipe)."""
    from models import Admin, Agent

    if isinstance(entite, (Admin, Agent)):
        return sum(c.non_lus_admin for c in Conversation.query.all())

    type_par_classe = {Utilisateur: "utilisateur", Ecole: "ecole", Vendeur: "vendeur"}
    for classe, type_acteur in type_par_classe.items():
        if isinstance(entite, classe):
            conv = Conversation.query.filter_by(type_acteur=type_acteur, acteur_id=entite.id).first()
            return conv.non_lus_acteur if conv else 0
    return 0


def vue_support_acteur(type_acteur, acteur_id, titre="Support", identifiant_audit=None):
    """Vue générique réutilisée par les blueprints École/Vendeur/Parent : affiche
    (et permet d'alimenter) la conversation unique de l'acteur avec l'admin."""
    from flask import request, redirect, render_template

    conv = get_ou_creer_conversation(type_acteur, acteur_id)

    if request.method == "POST":
        contenu = request.form.get("contenu", "").strip()
        if contenu:
            envoyer_message(conv, "acteur", contenu, identifiant_audit=identifiant_audit)
        return redirect(request.path)

    marquer_lu(conv, "acteur")
    return render_template("support/thread_acteur.html", conv=conv, titre=titre)
