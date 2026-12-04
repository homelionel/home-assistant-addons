
import os
import json
import time
import threading
from datetime import date, timedelta

from backup import get_addon_options, create_backup


STATE_PATH = "/data/automatic_backup_state.json"


def backup_is_due(last_date, today, frequency):
    if last_date is None:
        return True

    if frequency == "daily":
        return today > last_date

    if frequency == "weekly":
        # Chaque lundi
        monday = today - timedelta(days=today.weekday())
        last_monday = last_date - timedelta(days=last_date.weekday())
        return monday > last_monday

    if frequency == "monthly":
        # Le premier jour de chaque mois
        return (today.year, today.month) > (
            last_date.year, last_date.month
        )

    raise ValueError("Fréquence inconnue : " + frequency)


def automatic_backup_loop():
    print("Planificateur de sauvegardes démarré.")

    while True:
        try:
            # Relire les options Home Assistant à chaque vérification
            options = get_addon_options()

            if options["backup_enabled"] and options["automatic_backup"]:
                frequency = options["backup_frequency"]
                today = date.today()

                last_date = None
                previous_frequency = None

                if os.path.isfile(STATE_PATH):
                    with open(STATE_PATH, "r", encoding="utf-8") as file:
                        state = json.load(file)

                    last_date = date.fromisoformat(
                        state["last_backup_date"]
                    )
                    previous_frequency = state.get("frequency")

                # Une modification de fréquence déclenche une nouvelle sauvegarde
                frequency_changed = (
                    previous_frequency is not None
                    and previous_frequency != frequency
                )

                if frequency_changed or backup_is_due(
                    last_date, today, frequency
                ):
                    print("Sauvegarde automatique en cours...")

                    backup_path = create_backup()

                    state = {
                        "last_backup_date": today.isoformat(),
                        "frequency": frequency,
                        "last_backup_file": os.path.basename(backup_path)
                    }

                    with open(STATE_PATH, "w", encoding="utf-8") as file:
                        json.dump(state, file, indent=4)

                    print("Sauvegarde automatique terminée.")

        except Exception as e:
            print("Erreur planificateur sauvegardes :", e)

        # Vérifier les options toutes les minutes
        time.sleep(60)


def start_automatic_backup_scheduler():
    thread = threading.Thread(
        target=automatic_backup_loop,
        daemon=True,
        name="automatic-backup"
    )
    thread.start()
