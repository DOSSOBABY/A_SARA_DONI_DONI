import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'asdd.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_SECRET = os.environ.get("JWT_SECRET", "dev-jwt-secret-change-in-production")
    JWT_EXP_MINUTES = 60

    # Charte graphique (cf. cahier des charges §8.1)
    BRAND_COLORS = {
        "vert": "#0D5C3B",
        "orange": "#F28C28",
        "bleu_nuit": "#1E3A5F",
        "fond": "#F9F9F9",
    }

    # Frais d'abandon (RG-04)
    FRAIS_ABANDON_POURCENT = 5

    # Upload d'images produit (vendeur)
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads", "produits")
    EXTENSIONS_AUTORISEES = {"png", "jpg", "jpeg", "webp"}
    TAILLE_IMAGE_MIN_OCTETS = 5 * 1024          # 5 Ko — évite fichiers vides/corrompus
    TAILLE_IMAGE_MAX_OCTETS = 4 * 1024 * 1024   # 4 Mo par image
    NB_IMAGES_MAX_PAR_PRODUIT = 5
    MAX_CONTENT_LENGTH = 25 * 1024 * 1024       # limite globale de requête (5 images x 4Mo + marge)
