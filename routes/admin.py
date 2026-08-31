import csv
import io
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from flask import Blueprint, render_template, redirect, url_for, jsonify, request, flash, Response
from flask_login import login_required, current_user

from models import (
    db, Utilisateur, Ecole, Vendeur, Agent, Classe, Produit, Prestataire,
    Objectif, Transaction, Rechargement, Conversation, AuditLog,
)
from services.paiements import OPERATEURS
from services.support import (
    TYPES_ACTEUR, LABELS_BOITE, nom_acteur, vue_liste_staff, vue_thread_staff,
)
from services.audit import log_action

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

PERIODES = {
    "7": ("7 derniers jours", 7),
    "30": ("30 derniers jours", 30),
    "90": ("90 derniers jours", 90),
    "tout": ("Toutes périodes", None),
}


def _require_admin():
    from models import Admin
    return isinstance(current_user._get_current_object(), Admin)


def _borne_periode(periode):
    """Renvoie la date de début de fenêtre pour un code période ('7'/'30'/'90'/'tout')."""
    _, jours = PERIODES.get(periode, PERIODES["tout"])
    if jours is None:
        return None
    return datetime.utcnow() - timedelta(days=jours)


@admin_bp.route("/dashboard")
@login_required
def dashboard():
    if not _require_admin():
        return redirect(url_for("auth.connexion"))

    rechargements_succes = Rechargement.query.filter_by(statut="succes").all()

    stats = {
        "utilisateurs": Utilisateur.query.count(),
        "ecoles": Ecole.query.count(),
        "vendeurs": Vendeur.query.count(),
        "objectifs_actifs": Objectif.query.filter_by(statut="actif").count(),
        "objectifs_payes": Objectif.query.filter_by(statut="paye").count(),
        "volume_transactions": sum(t.montant for t in Transaction.query.all()),
        "volume_rechargements": sum(r.montant for r in rechargements_succes),
        "solde_portefeuilles_total": sum(u.solde_portefeuille or 0 for u in Utilisateur.query.all()),
    }
    dernieres_transactions = Transaction.query.order_by(Transaction.date.desc()).limit(15).all()
    journal_audit = AuditLog.query.order_by(AuditLog.horodatage.desc()).limit(15).all()

    repartition_statuts = {
        "actif": Objectif.query.filter_by(statut="actif").count(),
        "atteint": Objectif.query.filter_by(statut="atteint").count(),
        "paye": Objectif.query.filter_by(statut="paye").count(),
        "abandonne": Objectif.query.filter_by(statut="abandonne").count(),
    }

    volume_par_operateur = {
        cle: sum(r.montant for r in rechargements_succes if r.operateur == cle)
        for cle in OPERATEURS
    }
    derniers_rechargements = Rechargement.query.order_by(Rechargement.date_creation.desc()).limit(10).all()

    messages_non_lus_total = sum(c.non_lus_admin for c in Conversation.query.all())

    return render_template(
        "admin/dashboard.html", stats=stats,
        transactions=dernieres_transactions, journal_audit=journal_audit,
        repartition_statuts=repartition_statuts,
        operateurs=OPERATEURS, volume_par_operateur=volume_par_operateur,
        derniers_rechargements=derniers_rechargements,
        messages_non_lus_total=messages_non_lus_total,
    )


# ---------- Analytics — aide à la décision ----------

@admin_bp.route("/analytics")
@login_required
def analytics():
    if not _require_admin():
        return redirect(url_for("auth.connexion"))

    periode = request.args.get("periode", "tout")
    if periode not in PERIODES:
        periode = "tout"
    borne = _borne_periode(periode)

    q_objectifs = Objectif.query
    if borne:
        q_objectifs = q_objectifs.filter(Objectif.date_debut >= borne)
    objectifs = q_objectifs.all()
    total_objectifs = len(objectifs) or 1

    repartition_types = Counter(o.type for o in objectifs)

    # Top écoles par volume épargné (somme des montants actuels des objectifs liés)
    volume_par_ecole = defaultdict(int)
    nb_par_ecole = defaultdict(int)
    for o in objectifs:
        if o.type == "ecoli_wari" and o.ecole_id:
            volume_par_ecole[o.ecole_id] += o.montant_actuel
            nb_par_ecole[o.ecole_id] += 1
    top_ecoles = sorted(volume_par_ecole.items(), key=lambda x: x[1], reverse=True)[:5]
    top_ecoles = [
        {"nom": Ecole.query.get(eid).nom, "volume": v, "nb_eleves": nb_par_ecole[eid]}
        for eid, v in top_ecoles if Ecole.query.get(eid)
    ]

    # Top produits par nombre de réservations
    nb_par_produit = Counter(o.produit_id for o in objectifs if o.type == "achat" and o.produit_id)
    top_produits = nb_par_produit.most_common(5)
    top_produits = [
        {"nom": Produit.query.get(pid).nom, "nb_reservations": n,
         "vendeur": Produit.query.get(pid).vendeur.nom_commerce}
        for pid, n in top_produits if Produit.query.get(pid)
    ]

    # Top prestataires (factures)
    nb_par_prestataire = Counter(o.prestataire_id for o in objectifs if o.type == "facture" and o.prestataire_id)
    top_prestataires = nb_par_prestataire.most_common(5)
    top_prestataires = [
        {"nom": Prestataire.query.get(pid).nom, "nb": n}
        for pid, n in top_prestataires if Prestataire.query.get(pid)
    ]

    taux_abandon = round(
        sum(1 for o in objectifs if o.statut == "abandonne") / total_objectifs * 100, 1
    )
    taux_reussite = round(
        sum(1 for o in objectifs if o.statut in ("paye", "atteint")) / total_objectifs * 100, 1
    )

    # ---- Entonnoir de conversion par type d'objectif (scénario de cohorte) ----
    # "Sur 100 personnes qui créent un objectif ECOLI WARI, combien vont jusqu'au bout ?"
    entonnoir = {}
    for type_o in ["ecoli_wari", "achat", "facture"]:
        objs_type = [o for o in objectifs if o.type == type_o]
        total_type = len(objs_type)
        engages = sum(
            1 for o in objs_type
            if any(t.type == "prelevement" and t.statut == "succes" for t in o.transactions)
        )
        convertis = sum(1 for o in objs_type if o.statut in ("paye", "atteint"))
        abandonnes = sum(1 for o in objs_type if o.statut == "abandonne")
        entonnoir[type_o] = {
            "total": total_type, "engages": engages, "convertis": convertis, "abandonnes": abandonnes,
            "pct_engages": round(engages / total_type * 100, 1) if total_type else 0,
            "pct_convertis": round(convertis / total_type * 100, 1) if total_type else 0,
            "pct_abandonnes": round(abandonnes / total_type * 100, 1) if total_type else 0,
        }

    # ---- Cohortes d'inscription (par mois) — devient plus parlant avec l'historique réel ----
    cohortes_brutes = defaultdict(lambda: {"total": 0, "convertis": 0})
    for u in Utilisateur.query.all():
        cle = u.date_creation.strftime("%Y-%m")
        cohortes_brutes[cle]["total"] += 1
        if any(o.statut in ("paye", "atteint") for o in u.objectifs):
            cohortes_brutes[cle]["convertis"] += 1
    cohortes_inscription = []
    for cle, valeurs in sorted(cohortes_brutes.items()):
        pct = round(valeurs["convertis"] / valeurs["total"] * 100, 1) if valeurs["total"] else 0
        cohortes_inscription.append({"mois": cle, "pct_convertis": pct, **valeurs})

    q_rechargements = Rechargement.query
    if borne:
        q_rechargements = q_rechargements.filter(Rechargement.date_creation >= borne)
    rechargements = q_rechargements.all()
    rechargements_succes = [r for r in rechargements if r.statut == "succes"]
    total_recharge = len(rechargements) or 1

    volume_par_operateur = {
        cle: sum(r.montant for r in rechargements_succes if r.operateur == cle)
        for cle in OPERATEURS
    }
    nb_par_operateur = {
        cle: sum(1 for r in rechargements_succes if r.operateur == cle)
        for cle in OPERATEURS
    }
    taux_echec_recharge = round(
        sum(1 for r in rechargements if r.statut == "echec") / total_recharge * 100, 1
    )

    # Croissance des inscriptions par semaine — toujours sur l'historique complet
    # (le filtre de période porte sur l'activité, pas sur la tendance long terme)
    inscriptions_par_semaine = Counter()
    for u in Utilisateur.query.all():
        iso = u.date_creation.isocalendar()
        inscriptions_par_semaine[f"S{iso[1]:02d}/{iso[0]}"] += 1
    semaines_triees = sorted(inscriptions_par_semaine.items())

    montant_moyen_objectif = round(
        sum(o.montant_total for o in objectifs) / total_objectifs
    ) if objectifs else 0

    return render_template(
        "admin/analytics.html",
        repartition_types=repartition_types,
        top_ecoles=top_ecoles,
        top_produits=top_produits,
        top_prestataires=top_prestataires,
        taux_abandon=taux_abandon,
        taux_reussite=taux_reussite,
        volume_par_operateur=volume_par_operateur,
        nb_par_operateur=nb_par_operateur,
        taux_echec_recharge=taux_echec_recharge,
        semaines_triees=semaines_triees,
        montant_moyen_objectif=montant_moyen_objectif,
        operateurs=OPERATEURS,
        total_objectifs=len(objectifs),
        periodes=PERIODES,
        periode_active=periode,
        entonnoir=entonnoir,
        cohortes_inscription=cohortes_inscription,
    )


# ---------- Export CSV ----------

def _reponse_csv(entetes, lignes, nom_fichier):
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(entetes)
    writer.writerows(lignes)
    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{nom_fichier}"'},
    )


@admin_bp.route("/export/objectifs.csv")
@login_required
def export_objectifs():
    if not _require_admin():
        return redirect(url_for("auth.connexion"))
    periode = request.args.get("periode", "tout")
    borne = _borne_periode(periode)
    q = Objectif.query
    if borne:
        q = q.filter(Objectif.date_debut >= borne)

    lignes = []
    for o in q.order_by(Objectif.date_debut.desc()).all():
        lignes.append([
            o.id, o.type, o.utilisateur.nom if o.utilisateur else "",
            o.montant_total, o.montant_actuel, o.statut,
            o.date_debut.strftime("%Y-%m-%d"), o.date_echeance.strftime("%Y-%m-%d"),
        ])
    entetes = ["ID", "Type", "Utilisateur", "Montant total (FCFA)", "Montant actuel (FCFA)",
               "Statut", "Date début", "Date échéance"]
    return _reponse_csv(entetes, lignes, f"objectifs_{periode}.csv")


@admin_bp.route("/export/transactions.csv")
@login_required
def export_transactions():
    if not _require_admin():
        return redirect(url_for("auth.connexion"))
    periode = request.args.get("periode", "tout")
    borne = _borne_periode(periode)
    q = Transaction.query
    if borne:
        q = q.filter(Transaction.date >= borne)

    lignes = []
    for t in q.order_by(Transaction.date.desc()).all():
        lignes.append([
            t.id, t.objectif_id, t.type, t.montant, t.statut,
            t.reference, t.date.strftime("%Y-%m-%d %H:%M"),
        ])
    entetes = ["ID", "Objectif ID", "Type", "Montant (FCFA)", "Statut", "Référence", "Date"]
    return _reponse_csv(entetes, lignes, f"transactions_{periode}.csv")


@admin_bp.route("/export/rechargements.csv")
@login_required
def export_rechargements():
    if not _require_admin():
        return redirect(url_for("auth.connexion"))
    periode = request.args.get("periode", "tout")
    borne = _borne_periode(periode)
    q = Rechargement.query
    if borne:
        q = q.filter(Rechargement.date_creation >= borne)

    lignes = []
    for r in q.order_by(Rechargement.date_creation.desc()).all():
        lignes.append([
            r.id, r.utilisateur.nom if r.utilisateur else "", OPERATEURS[r.operateur]["label"],
            r.telephone, r.montant, r.statut, r.reference,
            r.date_creation.strftime("%Y-%m-%d %H:%M"),
        ])
    entetes = ["ID", "Utilisateur", "Opérateur", "Téléphone", "Montant (FCFA)",
               "Statut", "Référence", "Date"]
    return _reponse_csv(entetes, lignes, f"rechargements_{periode}.csv")


# ---------- Journal d'audit (RG-05) ----------

@admin_bp.route("/audit")
@login_required
def audit():
    if not _require_admin():
        return redirect(url_for("auth.connexion"))

    action_filtre = request.args.get("action", "").strip()
    acteur_filtre = request.args.get("acteur", "").strip()

    q = AuditLog.query
    if action_filtre:
        q = q.filter(AuditLog.action == action_filtre)
    if acteur_filtre:
        q = q.filter(AuditLog.acteur.ilike(f"%{acteur_filtre}%"))

    logs = q.order_by(AuditLog.horodatage.desc()).limit(200).all()
    actions_disponibles = sorted({
        row[0] for row in db.session.query(AuditLog.action).distinct().all()
    })

    return render_template(
        "admin/audit.html", logs=logs, actions_disponibles=actions_disponibles,
        action_filtre=action_filtre, acteur_filtre=acteur_filtre,
    )


# ---------- Support — boîtes séparées par type d'acteur ----------

@admin_bp.route("/support")
@login_required
def support_liste():
    if not _require_admin():
        return redirect(url_for("auth.connexion"))
    return vue_liste_staff("admin.support_liste", "admin.support_thread")


@admin_bp.route("/support/<int:conversation_id>", methods=["GET", "POST"])
@login_required
def support_thread(conversation_id):
    if not _require_admin():
        return redirect(url_for("auth.connexion"))
    return vue_thread_staff(
        conversation_id, current_user.telephone, "admin.support_liste", "admin.support_thread"
    )


# ---------- Gestion des agents support (séparation des responsabilités) ----------

@admin_bp.route("/agents", methods=["GET", "POST"])
@login_required
def agents():
    if not _require_admin():
        return redirect(url_for("auth.connexion"))

    if request.method == "POST":
        nom = request.form.get("nom", "").strip()
        telephone = request.form.get("telephone", "").strip()
        mot_de_passe = request.form.get("mot_de_passe", "")

        if not nom or not telephone or not mot_de_passe:
            flash("Tous les champs sont requis.", "danger")
            return redirect(url_for("admin.agents"))
        if Agent.query.filter_by(telephone=telephone).first():
            flash("Ce numéro de téléphone est déjà utilisé par un agent.", "danger")
            return redirect(url_for("admin.agents"))

        agent = Agent(nom=nom, telephone=telephone)
        agent.set_password(mot_de_passe)
        db.session.add(agent)
        db.session.commit()
        log_action(current_user.telephone, "creation_agent", f"agent:{agent.id} ({nom})")
        flash(f"Agent « {nom} » créé — accès limité à la messagerie support.", "success")
        return redirect(url_for("admin.agents"))

    liste_agents = Agent.query.order_by(Agent.date_creation.desc()).all()
    return render_template("admin/agents.html", agents=liste_agents)


@admin_bp.route("/agents/<int:agent_id>/basculer", methods=["POST"])
@login_required
def agent_basculer(agent_id):
    if not _require_admin():
        return redirect(url_for("auth.connexion"))

    agent = Agent.query.get_or_404(agent_id)
    agent.actif = not agent.actif
    db.session.commit()
    log_action(
        current_user.telephone, "agent_active" if agent.actif else "agent_desactive",
        f"agent:{agent.id} ({agent.nom})",
    )
    flash(f"Agent « {agent.nom} » {'réactivé' if agent.actif else 'désactivé'}.", "info")
    return redirect(url_for("admin.agents"))
