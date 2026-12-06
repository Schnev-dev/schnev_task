import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from APP.schema.model import StatutTache, TacheCreate, TacheUpdate

CHEMIN_DEFAUT = Path(__file__).resolve().parent / "taches.db"

COLONNES_TACHE = (
    "titre",
    "description",
    "statut",
    "date_echeance",
    "date_fin",
    "date_modification",
)
COLONNES_ETAPE = ("titre", "position", "terminee", "date_terminee")


class TacheIntrouvable(LookupError):
    pass


class EtapeIntrouvable(LookupError):
    pass


def connecter(chemin: str | Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(
        CHEMIN_DEFAUT if chemin is None else chemin,
        check_same_thread=False,
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        conn.close()
        raise RuntimeError("SQLite n'a pas activé les clés étrangères")
    return conn


def initialiser(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS taches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titre TEXT NOT NULL,
            description TEXT NOT NULL,
            statut TEXT NOT NULL CHECK (
                statut IN ('en_attente', 'en_cours', 'terminee')
            ),
            date_creation TEXT NOT NULL,
            date_modification TEXT NOT NULL,
            date_echeance TEXT,
            date_fin TEXT
        );

        CREATE TABLE IF NOT EXISTS etapes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tache_id INTEGER NOT NULL,
            titre TEXT NOT NULL,
            position INTEGER NOT NULL,
            terminee INTEGER NOT NULL DEFAULT 0 CHECK (terminee IN (0, 1)),
            date_terminee TEXT,
            FOREIGN KEY (tache_id) REFERENCES taches (id) ON DELETE CASCADE
        );
        """
    )
    colonnes_etapes = {
        ligne["name"] for ligne in conn.execute("PRAGMA table_info(etapes)")
    }
    if "date_terminee" not in colonnes_etapes:
        conn.execute("ALTER TABLE etapes ADD COLUMN date_terminee TEXT")
    _migrer_dates_utc(conn)
    conn.commit()


def creer_tache(conn: sqlite3.Connection, tache: TacheCreate) -> dict[str, Any]:
    maintenant = _maintenant()
    date_fin = maintenant if tache.statut is StatutTache.terminee else None
    curseur = conn.execute(
        """
        INSERT INTO taches (
            titre, description, statut,
            date_creation, date_modification, date_echeance, date_fin
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            tache.titre,
            tache.description,
            tache.statut.value,
            maintenant,
            maintenant,
            _iso(tache.date_echeance),
            date_fin,
        ),
    )
    conn.commit()
    return lire_tache(conn, curseur.lastrowid)


def lire_tache(conn: sqlite3.Connection, tache_id: int) -> dict[str, Any]:
    ligne = conn.execute("SELECT * FROM taches WHERE id = ?", (tache_id,)).fetchone()
    if ligne is None:
        raise TacheIntrouvable(tache_id)
    return dict(ligne)


def lister_taches(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    lignes = conn.execute("SELECT * FROM taches ORDER BY id").fetchall()
    return [dict(ligne) for ligne in lignes]


def lire_detail_tache(
    conn: sqlite3.Connection, tache_id: int
) -> dict[str, Any]:
    detail = lire_tache(conn, tache_id)
    etapes = lister_etapes(conn, tache_id)
    detail["etapes"] = etapes
    detail["progression"] = {
        "terminees": sum(etape["terminee"] for etape in etapes),
        "total": len(etapes),
    }
    return detail


def modifier_tache(
    conn: sqlite3.Connection, tache_id: int, maj: TacheUpdate
) -> dict[str, Any]:
    ligne_actuelle = lire_tache(conn, tache_id)
    envoyes = _normaliser_tache(maj.champs_envoyes())
    if not envoyes:
        return lire_tache(conn, tache_id)

    if "statut" in envoyes:
        if envoyes["statut"] == StatutTache.terminee.value:
            if ligne_actuelle["statut"] != StatutTache.terminee.value:
                envoyes["date_fin"] = _maintenant()
        else:
            envoyes["date_fin"] = None
    envoyes["date_modification"] = _maintenant()
    _executer_maj(conn, "taches", "id", tache_id, envoyes, COLONNES_TACHE)
    conn.commit()
    return lire_tache(conn, tache_id)


def supprimer_tache(conn: sqlite3.Connection, tache_id: int) -> None:
    lire_tache(conn, tache_id)
    conn.execute("DELETE FROM taches WHERE id = ?", (tache_id,))
    conn.commit()


def creer_etape(
    conn: sqlite3.Connection,
    tache_id: int,
    titre: str,
    position: int,
    terminee: bool = False,
) -> dict[str, Any]:
    lire_tache(conn, tache_id)
    date_terminee = _maintenant() if terminee else None
    curseur = conn.execute(
        """
        INSERT INTO etapes (tache_id, titre, position, terminee, date_terminee)
        VALUES (?, ?, ?, ?, ?)
        """,
        (tache_id, titre, position, int(terminee), date_terminee),
    )
    conn.commit()
    return lire_etape(conn, tache_id, curseur.lastrowid)


def lire_etape(
    conn: sqlite3.Connection, tache_id: int, etape_id: int
) -> dict[str, Any]:
    _exiger_couple(conn, tache_id, etape_id)
    ligne = conn.execute(
        "SELECT * FROM etapes WHERE id = ? AND tache_id = ?",
        (etape_id, tache_id),
    ).fetchone()
    return _etape_vers_dict(ligne)


def lister_etapes(conn: sqlite3.Connection, tache_id: int) -> list[dict[str, Any]]:
    lire_tache(conn, tache_id)
    lignes = conn.execute(
        "SELECT * FROM etapes WHERE tache_id = ? ORDER BY position, id",
        (tache_id,),
    ).fetchall()
    return [_etape_vers_dict(ligne) for ligne in lignes]


def modifier_etape(
    conn: sqlite3.Connection,
    tache_id: int,
    etape_id: int,
    **champs: Any,
) -> dict[str, Any]:
    ligne_actuelle = _ligne_etape(conn, tache_id, etape_id)
    for nom in ("titre", "position", "terminee"):
        if nom in champs and champs[nom] is None:
            raise ValueError(f"{nom} ne peut pas être null")
    if "terminee" in champs:
        terminee = bool(champs["terminee"])
        champs["terminee"] = int(terminee)
        if terminee:
            if not bool(ligne_actuelle["terminee"]):
                champs["date_terminee"] = _maintenant()
        else:
            champs["date_terminee"] = None
    _executer_maj(
        conn,
        "etapes",
        "id",
        etape_id,
        champs,
        COLONNES_ETAPE,
        " AND tache_id = ?",
        (tache_id,),
    )
    conn.commit()
    return lire_etape(conn, tache_id, etape_id)


def supprimer_etape(conn: sqlite3.Connection, tache_id: int, etape_id: int) -> None:
    _exiger_couple(conn, tache_id, etape_id)
    conn.execute(
        "DELETE FROM etapes WHERE id = ? AND tache_id = ?",
        (etape_id, tache_id),
    )
    conn.commit()


def _exiger_couple(conn: sqlite3.Connection, tache_id: int, etape_id: int) -> None:
    _ligne_etape(conn, tache_id, etape_id)


def _ligne_etape(
    conn: sqlite3.Connection, tache_id: int, etape_id: int
) -> sqlite3.Row:
    ligne = conn.execute(
        "SELECT * FROM etapes WHERE id = ? AND tache_id = ?",
        (etape_id, tache_id),
    ).fetchone()
    if ligne is None:
        raise EtapeIntrouvable(tache_id, etape_id)
    return ligne


def _normaliser_tache(envoyes: dict[str, Any]) -> dict[str, Any]:
    if "statut" in envoyes and isinstance(envoyes["statut"], StatutTache):
        envoyes["statut"] = envoyes["statut"].value
    if "date_echeance" in envoyes:
        envoyes["date_echeance"] = _iso(envoyes["date_echeance"])
    return envoyes


def _executer_maj(
    conn: sqlite3.Connection,
    table: str,
    colonne_id: str,
    identifiant: int,
    champs: dict[str, Any],
    autorisees: tuple[str, ...],
    condition: str = "",
    params_condition: tuple[Any, ...] = (),
) -> None:
    inconnues = set(champs) - set(autorisees)
    if inconnues:
        raise ValueError(f"Colonnes interdites : {', '.join(sorted(inconnues))}")
    if not champs:
        return
    affectations = ", ".join(f"{colonne} = ?" for colonne in champs)
    conn.execute(
        f"UPDATE {table} SET {affectations} WHERE {colonne_id} = ?{condition}",
        (*champs.values(), identifiant, *params_condition),
    )


def _etape_vers_dict(ligne: sqlite3.Row) -> dict[str, Any]:
    donnees = dict(ligne)
    donnees["terminee"] = bool(donnees["terminee"])
    return donnees


def _maintenant() -> str:
    return datetime.now(timezone.utc).isoformat()


def _iso(valeur: datetime | None) -> str | None:
    if valeur is None:
        return None
    return valeur.astimezone(timezone.utc).isoformat()


def _migrer_dates_utc(conn: sqlite3.Connection) -> None:
    colonnes = (
        ("taches", "date_creation"),
        ("taches", "date_modification"),
        ("taches", "date_echeance"),
        ("taches", "date_fin"),
        ("etapes", "date_terminee"),
    )
    for table, colonne in colonnes:
        colonnes_table = {
            ligne["name"]
            for ligne in conn.execute(f"PRAGMA table_info({table})")
        }
        if colonne not in colonnes_table:
            continue
        lignes = conn.execute(
            f"SELECT id, {colonne} FROM {table} WHERE {colonne} IS NOT NULL"
        ).fetchall()
        for ligne in lignes:
            valeur = ligne[colonne]
            try:
                date = datetime.fromisoformat(valeur)
            except (TypeError, ValueError):
                continue
            if date.tzinfo is None:
                continue
            conn.execute(
                f"UPDATE {table} SET {colonne} = ? WHERE id = ?",
                (date.astimezone(timezone.utc).isoformat(), ligne["id"]),
            )
