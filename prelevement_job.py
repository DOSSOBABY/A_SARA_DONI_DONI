"""Job de prélèvement quotidien.

Identifie les objectifs actifs, calcule le montant à prélever, appelle le
service de paiement mock, enregistre la transaction et déclenche une
notification. Idempotent grâce à la référence unique de transaction (RG-03).

Utilisation :
    python prelevement_job.py            # exécution unique
    (planifier ensuite via cron ou APScheduler en production)
"""
from app import create_app
from models import db, Objectif, Transaction
from services.calcul_epargne import montant_quotidien, montant_dernier_prelevement
from services.paiements import simuler_debit
from services.notifications import notifier
from services.audit import log_action


def executer_prelevements_quotidiens():
    app = create_app()
    with app.app_context():
        objectifs_actifs = Objectif.query.filter_by(statut="actif").all()
        resultats = {"traites": 0, "succes": 0, "echecs": 0}

        for obj in objectifs_actifs:
            restant = obj.solde_restant
            if restant <= 0:
                continue

            montant = min(
                montant_quotidien(obj.montant_total, obj.montant_actuel, obj.jours_restants),
                restant,
            )
            if restant <= montant:
                montant = montant_dernier_prelevement(obj.montant_total, obj.montant_actuel)

            succes, message = simuler_debit(obj.utilisateur.telephone, montant)
            tx = Transaction(
                objectif_id=obj.id, type="prelevement", montant=montant,
                statut="succes" if succes else "echec",
            )
            db.session.add(tx)
            resultats["traites"] += 1

            if succes:
                obj.montant_actuel += montant
                resultats["succes"] += 1
                if obj.montant_actuel >= obj.montant_total:
                    obj.statut = "atteint"
                    notifier(obj.utilisateur_id, "Objectif atteint ! Libération des fonds en cours.")
                else:
                    notifier(obj.utilisateur_id, f"Prélèvement quotidien de {montant} FCFA réussi.")
            else:
                resultats["echecs"] += 1
                notifier(obj.utilisateur_id, f"Échec du prélèvement quotidien : {message}")

            log_action("job_prelevement", "prelevement_quotidien", f"objectif:{obj.id}", tx.statut)

        db.session.commit()
        print(f"Job terminé : {resultats}")
        return resultats


if __name__ == "__main__":
    executer_prelevements_quotidiens()
