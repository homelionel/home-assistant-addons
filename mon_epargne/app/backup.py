import os
import json
import sqlite3
from datetime import datetime, timedelta

DB_PATH = "/data/mon_epargne.db"
BACKUP_DIR = "/data/backups"
OPTIONS_PATH = "/data/options.json"


def get_addon_options():
    """
    Récupère les options configurées dans Home Assistant.
    """
    if not os.path.isfile(OPTIONS_PATH):
        raise FileNotFoundError(
            "Fichier de configuration introuvable : " + OPTIONS_PATH
        )

    with open(OPTIONS_PATH, "r", encoding="utf-8") as file:
        options = json.load(file)

    required_options = [
        "session_timeout",
        "backup_enabled",
        "backup_retention",
        "automatic_backup",
        "backup_frequency"
    ]

    for option in required_options:
        if option not in options:
            raise ValueError(
                "Option manquante dans la configuration : " + option
            )

    return options
    
def create_backup(force=False):
    options = get_addon_options()

    if not options["backup_enabled"] and not force:
        raise RuntimeError(
            "Les sauvegardes sont désactivées dans la configuration de l'add-on."
        )
        
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(f"Base introuvable : {DB_PATH}")

    os.makedirs(BACKUP_DIR, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    backup_path = os.path.join(
        BACKUP_DIR,
        f"mon_epargne_{timestamp}.db"
    )

    with sqlite3.connect(DB_PATH) as source:
        with sqlite3.connect(backup_path) as destination:
            source.backup(destination)

    print(f"Sauvegarde créée : {backup_path}")

    try:
     cleanup_old_backups()
    except Exception as e:
       print("Erreur nettoyage sauvegardes :", e)

    return backup_path


if __name__ == "__main__":
    create_backup()
    
def list_backups():
    os.makedirs(BACKUP_DIR, exist_ok=True)

    backups = []

    for filename in os.listdir(BACKUP_DIR):
        if filename.startswith("mon_epargne_") and filename.endswith(".db"):
            path = os.path.join(BACKUP_DIR, filename)

            if os.path.isfile(path):
                backups.append({
                    "filename": filename,
                    "date": filename.replace("mon_epargne_", "").replace(".db", "")
                })

    backups.sort(key=lambda backup: backup["date"], reverse=True)
    return backups


def restore_backup(filename):
    # Vérifier que le nom correspond à une sauvegarde autorisée
    if (
        not filename.startswith("mon_epargne_")
        or not filename.endswith(".db")
        or os.path.basename(filename) != filename
    ):
        raise ValueError("Nom de sauvegarde invalide.")

    backup_path = os.path.join(BACKUP_DIR, filename)

    if not os.path.isfile(backup_path):
        raise FileNotFoundError("Sauvegarde introuvable.")

    # Sauvegarder la base actuelle avant de la remplacer
    create_backup(force=True)
    
    # Restaurer la sauvegarde choisie
    with sqlite3.connect(backup_path) as source:
        with sqlite3.connect(DB_PATH) as destination:
            source.backup(destination)

    return True

def cleanup_old_backups():
    # Lire les options configurées dans Home Assistant
    options = get_addon_options()

    # Récupérer la durée de conservation configurée
    retention_days = int(options["backup_retention"])

    os.makedirs(BACKUP_DIR, exist_ok=True)

    # Calculer la date limite de conservation
    limit_date = datetime.now().timestamp() - (
        retention_days * 24 * 60 * 60
    )

    deleted = 0

    for filename in os.listdir(BACKUP_DIR):
        if not filename.startswith("mon_epargne_"):
            continue

        if not filename.endswith(".db"):
            continue

        path = os.path.join(BACKUP_DIR, filename)

        if os.path.isfile(path) and os.path.getmtime(path) < limit_date:
            os.remove(path)
            deleted += 1

    print(
        f"Nettoyage terminé : {deleted} ancienne(s) sauvegarde(s) supprimée(s). "
        f"Conservation configurée : {retention_days} jours."
    )
