from models import db, Notification


def notifier(utilisateur_id, message):
    n = Notification(utilisateur_id=utilisateur_id, message=message)
    db.session.add(n)
    db.session.commit()
    return n
