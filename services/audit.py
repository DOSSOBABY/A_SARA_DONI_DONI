from models import db, AuditLog


def log_action(acteur, action, objet, resultat="succes"):
    entry = AuditLog(acteur=str(acteur), action=action, objet=str(objet), resultat=resultat)
    db.session.add(entry)
    db.session.commit()
