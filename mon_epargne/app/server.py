import json
import math
import os
import sqlite3
import hmac
import secrets
import threading
import time

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse
from backup import create_backup, list_backups, restore_backup, get_addon_options
from scheduler import start_automatic_backup_scheduler

PORT = 8099

# Gestion des sessions protégées par code PIN
SESSION_COOKIE = "mon_epargne_session"
SESSIONS = {}
SESSIONS_LOCK = threading.Lock()

DB_PATH = "/data/mon_epargne.db"
WEB_DIR = "/app/www"

def connect():
    os.makedirs("/data", exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def table_columns(db, table_name):
    return [row["name"] for row in db.execute(f"PRAGMA table_info({table_name})")]


def initialize():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            archived INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(group_id) REFERENCES groups(id)
        );

        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            member_id INTEGER,
            name TEXT NOT NULL,
            product_type TEXT NOT NULL DEFAULT '',
            account_type TEXT NOT NULL CHECK(account_type IN ('personal', 'shared')),
            balance_cents INTEGER NOT NULL DEFAULT 0,
            ceiling_cents INTEGER,
            interest_rate REAL NOT NULL DEFAULT 0,
            account_number TEXT NOT NULL DEFAULT '',
            bank_name TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(group_id) REFERENCES groups(id),
            FOREIGN KEY(member_id) REFERENCES members(id)
        );

        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER NOT NULL,
            related_account_id INTEGER,
            kind TEXT NOT NULL,
            amount_cents INTEGER NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(account_id) REFERENCES accounts(id),
            FOREIGN KEY(related_account_id) REFERENCES accounts(id)
        );
        """)

        # Migrations automatiques et idempotentes pour les bases déjà existantes.
        group_columns = table_columns(db, "groups")
        if "description" not in group_columns:
            db.execute(
                "ALTER TABLE groups ADD COLUMN description TEXT NOT NULL DEFAULT ''"
            )

        member_columns = table_columns(db, "members")
        if "description" not in member_columns:
            db.execute(
                "ALTER TABLE members ADD COLUMN description TEXT NOT NULL DEFAULT ''"
            )

        account_columns = table_columns(db, "accounts")
        if "ceiling_cents" not in account_columns:
            db.execute(
                "ALTER TABLE accounts ADD COLUMN ceiling_cents INTEGER"
            )
        if "product_type" not in account_columns:
            db.execute(
                "ALTER TABLE accounts ADD COLUMN product_type TEXT NOT NULL DEFAULT ''"
            )
        if "account_number" not in account_columns:
            db.execute(
                "ALTER TABLE accounts ADD COLUMN account_number TEXT NOT NULL DEFAULT ''"
            )
        if "bank_name" not in account_columns:
            db.execute(
                "ALTER TABLE accounts ADD COLUMN bank_name TEXT NOT NULL DEFAULT ''"
            )


def account_row(db, account_id):
    return db.execute(
        "SELECT * FROM accounts WHERE id = ?", (account_id,)
    ).fetchone()


def active_account(db, account_id):
    account = account_row(db, account_id)
    if account is None:
        raise ValueError("Compte introuvable.")
    group = db.execute(
        "SELECT archived FROM groups WHERE id = ?", (account["group_id"],)
    ).fetchone()
    if group is None or group["archived"]:
        raise ValueError("Ce portefeuille est archivé.")
    return account


def amount_to_cents(value):
    try:
        amount = float(value)
    except (ValueError, TypeError):
        raise ValueError("Montant invalide.")
    if not math.isfinite(amount):
        raise ValueError("Montant invalide.")
    return round(amount * 100)

def configured_session_timeout():
    options = get_addon_options()
    return int(options["session_timeout"]) * 60
    
class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 100000:
            raise ValueError("Requête trop volumineuse.")
        raw = self.rfile.read(length) if length else b"{}"
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Données invalides.")
        return data

    def session_token(self):
        cookie_header = self.headers.get("Cookie", "")

        for part in cookie_header.split(";"):
            name, separator, value = part.strip().partition("=")

            if separator and name == SESSION_COOKIE:
                return value

        return None

    def has_valid_session(self):
        token = self.session_token()

        if not token:
            return False

        try:
            timeout = configured_session_timeout()
        except Exception as error:
            print("Erreur lecture configuration session :", error)
            return False

        now = time.monotonic()

        with SESSIONS_LOCK:
            session = SESSIONS.get(token)

            if session is None:
                return False

            if now - session["last_activity"] >= timeout:
                SESSIONS.pop(token, None)
                return False

            session["last_activity"] = now
            return True

    def require_auth(self):
        path = urlparse(self.path).path

        if not path.startswith("/api/"):
            return True

        if self.has_valid_session():
            return True

        self.send_json({
            "success": False,
            "authenticated": False,
            "error": "Session expirée ou accès non autorisé."
        }, 401)

        return False

    def login(self):
        try:
            data = self.read_json()
            supplied_pin = data.get("pin", "")

            if not isinstance(supplied_pin, str):
                supplied_pin = str(supplied_pin)

            options = get_addon_options()
            configured_pin = str(options.get("pin_code", ""))

            if not configured_pin:
                return self.send_json({
                    "success": False,
                    "error": "Aucun code PIN n'est configuré."
                }, 503)

            if not hmac.compare_digest(supplied_pin, configured_pin):
                return self.send_json({
                    "success": False,
                    "error": "Code PIN incorrect."
                }, 401)

            token = secrets.token_urlsafe(32)

            with SESSIONS_LOCK:
                SESSIONS[token] = {
                    "last_activity": time.monotonic()
                }

            max_age = configured_session_timeout()

            cookie = (
                f"{SESSION_COOKIE}={token}; Path=/; HttpOnly; "
                f"SameSite=Strict; Secure; Max-Age={max_age}"
            )

            return self.send_json(
                {
                    "success": True,
                    "authenticated": True
                },
                extra_headers={"Set-Cookie": cookie}
            )

        except Exception as error:
            print("Erreur connexion PIN :", error)

            return self.send_json({
                "success": False,
                "error": "Impossible de vérifier le code PIN."
            }, 500)
            
    def do_GET(self):
        path = urlparse(self.path).path

        # Télécharger une sauvegarde
        if path.startswith("/api/backups/download/"):
            filename = path.split("/")[-1]

            if (
                not filename.startswith("mon_epargne_")
                or not filename.endswith(".db")
                or os.path.basename(filename) != filename
            ):
                return self.send_json({
                    "success": False,
                    "error": "Nom de fichier invalide."
                }, 400)

            backup_path = os.path.join("/data/backups", filename)

            if not os.path.isfile(backup_path):
                return self.send_json({
                    "success": False,
                    "error": "Sauvegarde introuvable."
                }, 404)

            try:
                with open(backup_path, "rb") as file:
                    content = file.read()

                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header(
                    "Content-Disposition",
                    f'attachment; filename="{filename}"'
                )
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return

            except Exception as e:
                print("Erreur téléchargement :", e)
                return
            
        # Liste des sauvegardes disponibles
        if path == "/api/backups":
            try:
                return self.send_json({
                    "success": True,
                    "backups": list_backups()
                })
            except Exception as e:
                print("Erreur liste sauvegardes :", e)
                return self.send_json({
                    "success": False,
                    "error": "Impossible de récupérer les sauvegardes."
                }, 500)
                
        if path == "/api/state":
            with connect() as db:
                groups = [
                    dict(row) for row in db.execute(
                        "SELECT * FROM groups ORDER BY id"
                    )
                ]
                members = [
                    dict(row) for row in db.execute(
                        "SELECT * FROM members ORDER BY id"
                    )
                ]
                accounts = [
                    dict(row) for row in db.execute("""
                        SELECT
                            a.*,
                            m.name AS member_name,
                            g.name AS group_name
                        FROM accounts a
                        LEFT JOIN members m ON m.id = a.member_id
                        JOIN groups g ON g.id = a.group_id
                        ORDER BY a.id
                    """)
                ]
                transactions = [
                    dict(row) for row in db.execute("""
                        SELECT
                            t.*,
                            a.name AS account_name,
                            a.account_number AS account_number,
                            a.bank_name AS bank_name,
                            m.name AS member_name,
                            ra.name AS related_account_name
                        FROM transactions t
                        JOIN accounts a ON a.id = t.account_id
                        LEFT JOIN members m ON m.id = a.member_id
                        LEFT JOIN accounts ra ON ra.id = t.related_account_id
                        ORDER BY t.id DESC
                        LIMIT 1000
                    """)
                ]

            return self.send_json({
                "groups": groups,
                "members": members,
                "accounts": accounts,
                "transactions": transactions
            })

        if path == "/" or path == "/index.html":
            filename = os.path.join(WEB_DIR, "index.html")
            if not os.path.isfile(filename):
                return self.send_error(404, "Interface pas encore installée.")
            with open(filename, "rb") as file:
                body = file.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)

        return self.send_error(404)


    def do_POST(self):
        path = urlparse(self.path).path

        # Sauvegarde manuelle de la base de données
        if path == "/api/backup":
            try:
                backup_path = create_backup()
                return self.send_json({
                    "success": True,
                    "message": "Sauvegarde réalisée avec succès.",
                    "file": backup_path
                })
            except Exception:
                return self.send_json({
                    "success": False,
                    "error": "Impossible de créer la sauvegarde."
                }, 500)

        # Restaurer une sauvegarde
        if path == "/api/restore":
            try:
                data = self.read_json()
                restore_backup(data.get("filename", ""))

                return self.send_json({
                    "success": True,
                    "message": "Sauvegarde restaurée avec succès."
                })
            except Exception as e:
                print("Erreur restauration :", e)
                return self.send_json({
                    "success": False,
                    "error": "Impossible de restaurer cette sauvegarde."
                }, 500)
                
        try:
            data = self.read_json()

            with connect() as db:

                if path == "/api/groups":
                    name = str(data.get("name", "")).strip()
                    description = str(data.get("description", "")).strip()

                    if not name:
                        raise ValueError("Nom du portefeuille obligatoire.")

                    # Vérification des doublons
                    existing = db.execute("""
                        SELECT id FROM groups
                        WHERE LOWER(TRIM(name)) = LOWER(TRIM(?))
                    """, (name,)).fetchone()

                    if existing:
                        raise ValueError(
                            "Un portefeuille avec ce nom existe déjà."
                        )

                    cur = db.execute(
                        "INSERT INTO groups(name, description) VALUES(?, ?)",
                        (name, description)
                    )

                    return self.send_json({"id": cur.lastrowid}, 201)

                if path == "/api/members":
                    group_id = int(data["group_id"])
                    name = str(data.get("name", "")).strip()
                    description = str(data.get("description") or "").strip()

                    group = db.execute(
                        "SELECT * FROM groups WHERE id = ?", (group_id,)
                    ).fetchone()

                    if not group or group["archived"]:
                        raise ValueError("Portefeuille introuvable ou archivé.")

                    if not name:
                        raise ValueError("Nom du membre obligatoire.")

                    # Vérification des doublons
                    existing = db.execute("""
                        SELECT id FROM members
                        WHERE group_id = ?
                        AND LOWER(TRIM(name)) = LOWER(TRIM(?))
                    """, (group_id, name)).fetchone()

                    if existing:
                        raise ValueError(
                            "Ce membre existe déjà dans ce portefeuille."
                        )

                    cur = db.execute(
                        "INSERT INTO members(group_id, name, description) VALUES(?, ?, ?)",
                        (group_id, name, description)
                    )

                    return self.send_json({"id": cur.lastrowid}, 201)
                    
                if path == "/api/accounts":
                    group_id = int(data["group_id"])
                    name = str(data.get("name", "")).strip()
                    product_type = str(data.get("product_type") or "").strip()
                    kind = data.get("account_type")
                    member_id = data.get("member_id")
                    rate = float(data.get("interest_rate", 0))
                    initial_deposit = amount_to_cents(
                        data.get("initial_deposit", 0)
                    )

                    account_number = str(data.get("account_number") or "").strip()
                    bank_name = str(data.get("bank_name") or "").strip()
                    ceiling_value = data.get("ceiling")
                    ceiling_cents = (
                      None if ceiling_value in (None, "")
                       else amount_to_cents(ceiling_value)
                    )

                    if ceiling_cents is not None and ceiling_cents < 0:
                      raise ValueError("Le plafond ne peut pas être négatif.")

                    if ceiling_cents is not None and initial_deposit > ceiling_cents:
                      raise ValueError(
                        "Le versement initial dépasse le plafond du compte."
                       )

                    group = db.execute(
                        "SELECT * FROM groups WHERE id = ?", (group_id,)
                    ).fetchone()

                    if not group or group["archived"]:
                        raise ValueError("Groupe introuvable ou archivé.")

                    if not name:
                        raise ValueError("Nom du compte obligatoire.")

                    if kind not in ("personal", "shared"):
                        raise ValueError("Type de détention invalide.")

                    if not math.isfinite(rate) or rate < 0 or rate > 100:
                        raise ValueError("Taux d'intérêt invalide.")

                    if initial_deposit < 0:
                        raise ValueError(
                            "Le versement initial ne peut pas être négatif."
                        )

                    if kind == "personal":
                        if member_id is None:
                            raise ValueError("Choisis le propriétaire du compte.")

                        member = db.execute(
                            "SELECT * FROM members WHERE id = ? AND group_id = ?",
                            (int(member_id), group_id)
                        ).fetchone()

                        if not member:
                            raise ValueError(
                                "Ce membre n'appartient pas au groupe."
                            )
                    else:
                        member_id = None

                    cur = db.execute("""
                        INSERT INTO accounts
                        (
                            group_id,
                            member_id,
                            name,
                            product_type,
                            account_type,
                            interest_rate,
                            balance_cents,
                            ceiling_cents,
                            account_number,
                            bank_name
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        group_id,
                        member_id,
                        name,
                        product_type,
                        kind,
                        rate,
                        initial_deposit,
                        ceiling_cents,
                        account_number,
                        bank_name
                    ))

                    account_id = cur.lastrowid

                    if initial_deposit > 0:
                        db.execute("""
                            INSERT INTO transactions
                            (account_id, kind, amount_cents, note)
                            VALUES (?, 'deposit', ?, 'Versement initial')
                        """, (account_id, initial_deposit))

                    return self.send_json({"id": account_id}, 201)

                if path == "/api/transactions":
                    
                    account_id = int(data["account_id"])
                    kind = data.get("kind")
                    amount = amount_to_cents(data["amount"])
                    note = str(data.get("note", "")).strip()

                    account = active_account(db, account_id)

                    if kind not in ("deposit", "withdrawal"):
                        raise ValueError("Type d'opération invalide.")

                    if amount <= 0:
                        raise ValueError(
                            "Le montant doit être supérieur à zéro."
                        )
                    
                    if kind == "deposit":
                        ceiling = account["ceiling_cents"]

                        if (
                            ceiling is not None
                            and account["balance_cents"] + amount > ceiling
                        ):
                            raise ValueError(
                                "Versement refusé : le plafond du compte serait dépassé."
                            )

                    if kind == "withdrawal":
                        amount = -amount


                    db.execute(
                        "UPDATE accounts SET balance_cents = balance_cents + ? WHERE id = ?",
                        (amount, account_id)
                    )

                    cur = db.execute("""
                        INSERT INTO transactions
                        (account_id, kind, amount_cents, note)
                        VALUES (?, ?, ?, ?)
                    """, (account_id, kind, amount, note))

                    return self.send_json({"id": cur.lastrowid}, 201)

                if path == "/api/transfers":
                    source_id = int(data["source_account_id"])
                    target_id = int(data["target_account_id"])
                    amount = amount_to_cents(data["amount"])
                    note = str(data.get("note", "")).strip()

                    if source_id == target_id:
                        raise ValueError(
                            "Choisis deux comptes différents."
                        )

                    if amount <= 0:
                        raise ValueError(
                            "Le montant doit être supérieur à zéro."
                        )

                    source = active_account(db, source_id)
                    target = active_account(db, target_id)

                    if source["balance_cents"] < amount:
                        raise ValueError(
                            "Solde insuffisant sur le compte source."
                        )
                        
                    target_ceiling = target["ceiling_cents"]

                    if (
                       target_ceiling is not None
                        and target["balance_cents"] + amount > target_ceiling
                        ):
                       raise ValueError(
                         "Virement refusé : le plafond du compte destinataire serait dépassé."
                          )    

                    db.execute(
                        "UPDATE accounts SET balance_cents = balance_cents - ? WHERE id = ?",
                        (amount, source_id)
                    )

                    db.execute(
                        "UPDATE accounts SET balance_cents = balance_cents + ? WHERE id = ?",
                        (amount, target_id)
                    )

                    db.execute("""
                        INSERT INTO transactions
                        (account_id, related_account_id, kind, amount_cents, note)
                        VALUES (?, ?, 'transfer_out', ?, ?)
                    """, (source_id, target_id, -amount, note))

                    db.execute("""
                        INSERT INTO transactions
                        (account_id, related_account_id, kind, amount_cents, note)
                        VALUES (?, ?, 'transfer_in', ?, ?)
                    """, (target_id, source_id, amount, note))

                    return self.send_json({"success": True}, 201)

                return self.send_error(404)

        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
            return self.send_json({"error": str(error)}, 400)

        except Exception:
            return self.send_json(
                {"error": "Erreur interne du serveur."}, 500
            )


    def do_DELETE(self):
        path = urlparse(self.path).path
        parts = path.strip("/").split("/")

        # Supprimer une sauvegarde précise
        if len(parts) == 3 and parts[0] == "api" and parts[1] == "backups":
            filename = unquote(parts[2])

            if (
                not filename.startswith("mon_epargne_")
                or not filename.endswith(".db")
                or os.path.basename(filename) != filename
            ):
                return self.send_json({
                    "success": False,
                    "error": "Nom de sauvegarde invalide."
                }, 400)

            backup_dir = os.path.realpath("/data/backups")
            backup_path = os.path.realpath(os.path.join(backup_dir, filename))

            # Vérifie que le fichier reste bien dans le dossier des sauvegardes.
            if os.path.dirname(backup_path) != backup_dir:
                return self.send_json({
                    "success": False,
                    "error": "Chemin de sauvegarde invalide."
                }, 400)

            if not os.path.isfile(backup_path):
                return self.send_json({
                    "success": False,
                    "error": "Sauvegarde introuvable."
                }, 404)

            try:
                os.remove(backup_path)
                return self.send_json({"success": True})
            except OSError:
                return self.send_json({
                    "success": False,
                    "error": "Impossible de supprimer la sauvegarde."
                }, 500)

        try:
            if (
                len(parts) != 3
                or parts[0] != "api"
                or parts[1] not in ("accounts", "members", "groups")
            ):
                return self.send_error(404)

            item_id = int(parts[2])

            with connect() as db:
                if parts[1] == "groups":
                    group = db.execute(
                        "SELECT id FROM groups WHERE id = ?", (item_id,)
                    ).fetchone()

                    if group is None:
                        raise ValueError("Portefeuille introuvable.")

                    account_ids = [
                        row["id"] for row in db.execute(
                            "SELECT id FROM accounts WHERE group_id = ?",
                            (item_id,)
                        )
                    ]

                    if account_ids:
                        placeholders = ",".join("?" for _ in account_ids)
                        db.execute(
                            f"""DELETE FROM transactions
                                WHERE account_id IN ({placeholders})
                                OR related_account_id IN ({placeholders})""",
                            account_ids + account_ids
                        )

                    db.execute(
                        "DELETE FROM accounts WHERE group_id = ?", (item_id,)
                    )
                    db.execute(
                        "DELETE FROM members WHERE group_id = ?", (item_id,)
                    )
                    db.execute(
                        "DELETE FROM groups WHERE id = ?", (item_id,)
                    )

                    return self.send_json({"success": True})

                if parts[1] == "accounts":
                    account = db.execute(
                        "SELECT id FROM accounts WHERE id = ?", (item_id,)
                    ).fetchone()
                    if account is None:
                        raise ValueError("Compte introuvable.")

                    db.execute("""
                        DELETE FROM transactions
                        WHERE account_id = ? OR related_account_id = ?
                    """, (item_id, item_id))
                    db.execute("DELETE FROM accounts WHERE id = ?", (item_id,))
                    return self.send_json({"success": True})

                member = db.execute(
                    "SELECT id FROM members WHERE id = ?", (item_id,)
                ).fetchone()
                if member is None:
                    raise ValueError("Membre introuvable.")

                owned = db.execute(
                    "SELECT COUNT(*) AS total FROM accounts WHERE member_id = ?",
                    (item_id,)
                ).fetchone()["total"]
                if owned:
                    raise ValueError(
                        "Ce membre possède encore un compte personnel. "
                        "Supprime d'abord ses comptes avant de supprimer le membre."
                    )

                db.execute("DELETE FROM members WHERE id = ?", (item_id,))
                return self.send_json({"success": True})

        except (ValueError, TypeError) as error:
            return self.send_json({"error": str(error)}, 400)
        except Exception:
            return self.send_json({"error": "Erreur interne du serveur."}, 500)

    def do_PATCH(self):
        path = urlparse(self.path).path
        parts = path.strip("/").split("/")

        try:
            if len(parts) != 3 or parts[0] != "api" or parts[1] != "groups":
                return self.send_error(404)

            group_id = int(parts[2])
            data = self.read_json()

            updates = []
            values = []

            if "archived" in data:
                archived = data["archived"]
                if not isinstance(archived, bool):
                    raise ValueError("Valeur d'archivage invalide.")
                updates.append("archived = ?")
                values.append(1 if archived else 0)

            if "description" in data:
                description = data["description"]
                if not isinstance(description, str):
                    raise ValueError("Description invalide.")
                updates.append("description = ?")
                values.append(description.strip())

            if not updates:
                raise ValueError("Aucune modification fournie.")

            values.append(group_id)

            with connect() as db:
                cur = db.execute(
                    f"UPDATE groups SET {', '.join(updates)} WHERE id = ?",
                    values
                )
                if cur.rowcount == 0:
                    raise ValueError("Portefeuille introuvable.")

            return self.send_json({"success": True})

        except (ValueError, TypeError, json.JSONDecodeError) as error:
            return self.send_json({"error": str(error)}, 400)

    def log_message(self, format, *args):
        print("Mon Épargne:", format % args)


if __name__ == "__main__":
    initialize()

    start_automatic_backup_scheduler()

    print(f"Mon Épargne démarre sur le port {PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
    