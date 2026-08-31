from flask import Flask
from flask_login import LoginManager, current_user

from config import Config
from models import db, Utilisateur, Ecole, Vendeur, Admin, Agent


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = "auth.connexion"
    login_manager.login_message = "Merci de vous connecter pour accéder à cette page."
    login_manager.login_message_category = "info"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        # ids sont stockés au format "modele:id" (ex: "utilisateur:3")
        try:
            role, pk = user_id.split(":")
            pk = int(pk)
        except (ValueError, AttributeError):
            return None
        model_map = {
            "utilisateur": Utilisateur,
            "ecole": Ecole,
            "vendeur": Vendeur,
            "admin": Admin,
            "agent": Agent,
        }
        Model = model_map.get(role)
        return Model.query.get(pk) if Model else None

    from routes.main import main_bp
    from routes.auth import auth_bp
    from routes.parent import parent_bp
    from routes.ecole import ecole_bp
    from routes.vendeur import vendeur_bp
    from routes.admin import admin_bp
    from routes.agent import agent_bp
    from routes.mock import mock_bp
    from routes.ussd import ussd_bp
    from routes.notifications_api import notifications_api_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(parent_bp)
    app.register_blueprint(ecole_bp)
    app.register_blueprint(vendeur_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(agent_bp)
    app.register_blueprint(mock_bp)
    app.register_blueprint(ussd_bp)
    app.register_blueprint(notifications_api_bp)

    @app.context_processor
    def inject_brand():
        return {"BRAND_COLORS": app.config["BRAND_COLORS"]}

    @app.context_processor
    def inject_navigation():
        from services.support import compter_non_lus

        def mon_espace():
            """Renvoie (endpoint, libellé, icône) du tableau de bord du rôle connecté."""
            if not current_user.is_authenticated:
                return None
            obj = current_user._get_current_object()
            if isinstance(obj, Utilisateur):
                return {"endpoint": "parent.dashboard", "label": "Mon espace", "icon": "bi-speedometer2"}
            if isinstance(obj, Ecole):
                return {"endpoint": "ecole.dashboard", "label": "Espace école", "icon": "bi-bank"}
            if isinstance(obj, Vendeur):
                return {"endpoint": "vendeur.dashboard", "label": "Espace vendeur", "icon": "bi-shop"}
            if isinstance(obj, Admin):
                return {"endpoint": "admin.dashboard", "label": "Espace admin", "icon": "bi-shield-lock-fill"}
            if isinstance(obj, Agent):
                return {"endpoint": "agent.dashboard", "label": "Espace agent", "icon": "bi-headset"}
            return None

        def support_nav():
            """Renvoie (endpoint, non_lus) pour le lien Support de la nav, selon le rôle."""
            if not current_user.is_authenticated:
                return None
            obj = current_user._get_current_object()
            endpoint_par_type = {
                Admin: "admin.support_liste", Agent: "agent.support_liste",
                Utilisateur: "parent.support",
                Ecole: "ecole.support", Vendeur: "vendeur.support",
            }
            for classe, endpoint in endpoint_par_type.items():
                if isinstance(obj, classe):
                    return {"endpoint": endpoint, "non_lus": compter_non_lus(obj)}
            return None

        return {"mon_espace": mon_espace(), "support_nav": support_nav()}

    with app.app_context():
        db.create_all()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
