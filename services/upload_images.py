"""Gestion des images produit : validation de taille/format et sauvegarde disque.

Règles (configurables dans config.py) :
- Extensions autorisées : png, jpg, jpeg, webp
- Taille minimale par image : 5 Ko (évite les fichiers vides/corrompus)
- Taille maximale par image : 4 Mo
- Nombre maximal d'images par produit : 5
"""
import os
import uuid

from werkzeug.utils import secure_filename


class ImageInvalide(Exception):
    """Levée quand une image ne respecte pas les règles de validation."""


def _extension_valide(filename, extensions_autorisees):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in extensions_autorisees


def valider_et_sauvegarder_images(fichiers, config, produit_id):
    """Valide une liste de fichiers uploadés (FileStorage) et les sauvegarde sur disque.

    Retourne la liste des chemins relatifs (sous /static) des images sauvegardées.
    Lève ImageInvalide au premier fichier non conforme (aucun fichier n'est
    sauvegardé si un seul est invalide, pour éviter un état partiel).
    """
    fichiers = [f for f in fichiers if f and f.filename]

    if not fichiers:
        raise ImageInvalide("Veuillez sélectionner au moins une image.")

    if len(fichiers) > config["NB_IMAGES_MAX_PAR_PRODUIT"]:
        raise ImageInvalide(
            f"Maximum {config['NB_IMAGES_MAX_PAR_PRODUIT']} images par produit."
        )

    # --- Validation complète avant toute écriture disque ---
    for f in fichiers:
        nom_original = secure_filename(f.filename)
        if not _extension_valide(nom_original, config["EXTENSIONS_AUTORISEES"]):
            raise ImageInvalide(
                f"Format non autorisé pour « {f.filename} ». "
                f"Formats acceptés : {', '.join(sorted(config['EXTENSIONS_AUTORISEES']))}."
            )

        f.stream.seek(0, os.SEEK_END)
        taille = f.stream.tell()
        f.stream.seek(0)

        if taille < config["TAILLE_IMAGE_MIN_OCTETS"]:
            raise ImageInvalide(
                f"« {f.filename} » est trop légère "
                f"(minimum {config['TAILLE_IMAGE_MIN_OCTETS'] // 1024} Ko)."
            )
        if taille > config["TAILLE_IMAGE_MAX_OCTETS"]:
            raise ImageInvalide(
                f"« {f.filename} » est trop volumineuse "
                f"(maximum {config['TAILLE_IMAGE_MAX_OCTETS'] // (1024 * 1024)} Mo)."
            )

    # --- Sauvegarde ---
    os.makedirs(config["UPLOAD_FOLDER"], exist_ok=True)
    chemins_relatifs = []
    for f in fichiers:
        nom_original = secure_filename(f.filename)
        extension = nom_original.rsplit(".", 1)[1].lower()
        nom_fichier = f"produit{produit_id}_{uuid.uuid4().hex[:10]}.{extension}"
        chemin_absolu = os.path.join(config["UPLOAD_FOLDER"], nom_fichier)
        f.save(chemin_absolu)
        chemins_relatifs.append(f"uploads/produits/{nom_fichier}")

    return chemins_relatifs
