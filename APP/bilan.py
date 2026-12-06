"""Génération du bilan de performance via OpenCode.

Le backend calcule lui-même les statistiques du bilan (période, tâches
terminées, respect des échéances, étapes cochées), les expose à
l'interface et au script PowerShell, puis demande à OpenCode — exécuté
dans un dossier dédié avec tous les outils explicitement interdits — de
les commenter. Chaque rapport reçoit un identifiant unique et est
archivé par le backend.
"""

import asyncio
import json
import os
import shutil
import subprocess
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from APP.database.database import connecter, lire_detail_tache, lister_taches

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_BILANS = RACINE / "bilans"

DELAI_OPENCODE = 240  # secondes

router = APIRouter(prefix="/bilan", tags=["bilan"])


class StatistiquesBilan(BaseModel):
    periode_jours: int
    taches_total: int
    taches_terminees: int
    taches_terminees_periode: int
    taches_en_cours: int
    taches_en_attente: int
    taches_en_retard: int
    taches_avec_echeance: int
    taches_echeance_non_exploitable: int
    etapes_total: int
    etapes_terminees: int
    etapes_cochees_periode: int
    # Ponctualité : parmi les tâches terminées sur la période et dont
    # l'échéance est exploitable, celles terminées avant l'échéance.
    ponctualite_numerateur: int
    ponctualite_denominateur: int
    taux_acheve_a_temps: float = Field(ge=0, le=100)


class BilanRead(BaseModel):
    id: str
    date_generation: datetime
    periode_jours: int
    taches_analysees: int
    statistiques: StatistiquesBilan
    rapport: str


def _trouver_opencode() -> str:
    """Résout l'exécutable OpenCode (le .exe npm, pas le shim .cmd)."""
    if os.name != "nt":
        return "opencode"
    indice = shutil.which("opencode.cmd")
    if indice:
        candidat = (
            Path(indice).parent
            / "node_modules"
            / "@opencode"
            / "cli"
            / "bin"
            / "opencode.exe"
        )
        if candidat.exists():
            return str(candidat)
    return "opencode.cmd"


def _lire_date(
    valeur: str | None, supposer_utc_si_naif: bool = False
) -> datetime | None:
    """Parse une date ISO. Retourne None si absente ou non exploitable.

    Une date sans fuseau horaire n'est pas exploitable en comparaison
    avec l'heure UTC, sauf si l'appelant sait qu'elle vient du backend
    (toujours écrit en UTC) et demande de la supposer UTC.
    """
    if not valeur:
        return None
    for texte in (valeur, valeur.replace("Z", "+00:00")):
        try:
            date = datetime.fromisoformat(texte)
        except ValueError:
            continue
        if date.tzinfo is None:
            if not supposer_utc_si_naif:
                return None
            return date.replace(tzinfo=timezone.utc)
        return date.astimezone(timezone.utc)
    return None


def _collecter_donnees() -> list[dict[str, Any]]:
    conn = connecter()
    try:
        donnees = []
        for t in lister_taches(conn):
            donnees.append(lire_detail_tache(conn, t["id"]))
        return donnees
    finally:
        conn.close()


def _calculer_statistiques(
    donnees: list[dict[str, Any]], periode_jours: int
) -> StatistiquesBilan:
    maintenant = datetime.now(timezone.utc)
    debut_periode = maintenant - timedelta(days=periode_jours)

    terminees = [t for t in donnees if t["statut"] == "terminee"]
    # date_fin est écrit par le backend en UTC : on le suppose si besoin.
    terminees_periode = [
        t
        for t in terminees
        if (d := _lire_date(t["date_fin"], supposer_utc_si_naif=True))
        is not None
        and d >= debut_periode
    ]

    # Échéances exploitables (fuseau connu) et à corriger (sans fuseau).
    echeances_exploitables = {
        t["id"]: d
        for t in donnees
        if (d := _lire_date(t["date_echeance"])) is not None
    }
    non_exploitables = [
        t
        for t in donnees
        if t["date_echeance"] and t["id"] not in echeances_exploitables
    ]

    en_retard = [
        t
        for t in donnees
        if t["statut"] != "terminee"
        and (e := echeances_exploitables.get(t["id"])) is not None
        and e < maintenant
    ]

    # Ponctualité : uniquement les tâches terminées sur la période dont
    # l'échéance est exploitable.
    ponctuel = 0
    denominateur = 0
    for t in terminees_periode:
        echeance = echeances_exploitables.get(t["id"])
        if echeance is None:
            continue
        denominateur += 1
        fin = _lire_date(t["date_fin"], supposer_utc_si_naif=True)
        if fin is not None and fin <= echeance:
            ponctuel += 1
    taux = 100.0 * ponctuel / denominateur if denominateur else 0.0

    etapes = [e for t in donnees for e in t["etapes"]]
    etapes_cochees_periode = [
        e
        for e in etapes
        if (d := _lire_date(e["date_terminee"], supposer_utc_si_naif=True))
        is not None
        and d >= debut_periode
    ]

    return StatistiquesBilan(
        periode_jours=periode_jours,
        taches_total=len(donnees),
        taches_terminees=len(terminees),
        taches_terminees_periode=len(terminees_periode),
        taches_en_cours=len([t for t in donnees if t["statut"] == "en_cours"]),
        taches_en_attente=len([t for t in donnees if t["statut"] == "en_attente"]),
        taches_en_retard=len(en_retard),
        taches_avec_echeance=len(echeances_exploitables),
        taches_echeance_non_exploitable=len(non_exploitables),
        etapes_total=len(etapes),
        etapes_terminees=len([e for e in etapes if e["terminee"]]),
        etapes_cochees_periode=len(etapes_cochees_periode),
        ponctualite_numerateur=ponctuel,
        ponctualite_denominateur=denominateur,
        taux_acheve_a_temps=round(taux, 1),
    )


AGENT_BILAN = {
    "$schema": "https://opencode.ai/config.json",
    "agents": {
        "bilan": {
            "mode": "primary",
            "description": "Commente le bilan de productivité, sans aucun outil",
            "system": (
                "Tu es un coach de productivité personnelle. Tu reçois des "
                "compteurs agrégés et tu produis un commentaire en français. "
                "Tu n'as accès à aucun outil : réponds uniquement à partir "
                "des données du message, n'invente rien, ne recalcule rien."
            ),
            "permissions": [
                {"action": "shell", "resource": "*", "effect": "deny"},
                {"action": "edit", "resource": "*", "effect": "deny"},
                {"action": "read", "resource": "*", "effect": "deny"},
                {"action": "glob", "resource": "*", "effect": "deny"},
                {"action": "grep", "resource": "*", "effect": "deny"},
                {"action": "webfetch", "resource": "*", "effect": "deny"},
                {"action": "websearch", "resource": "*", "effect": "deny"},
                {"action": "skill", "resource": "*", "effect": "deny"},
                {"action": "subagent", "resource": "*", "effect": "deny"},
                {"action": "write", "resource": "*", "effect": "deny"},
            ],
        }
    },
}


def _construire_prompt(statistiques: StatistiquesBilan) -> str:
    s = statistiques
    aujourdhui = datetime.now(timezone.utc).isoformat()
    chiffres = f"""- Tâches au total : {s.taches_total}
- Tâches terminées : {s.taches_terminees} (dont {s.taches_terminees_periode} sur les {s.periode_jours} derniers jours)
- Tâches en cours : {s.taches_en_cours}
- Tâches en attente : {s.taches_en_attente}
- Tâches en retard (échéance dépassée, non terminées) : {s.taches_en_retard}
- Étapes cochées au total : {s.etapes_terminees} sur {s.etapes_total}
- Étapes cochées sur les {s.periode_jours} derniers jours : {s.etapes_cochees_periode}
- Ponctualité : {s.ponctualite_numerateur} tâche(s) terminée(s) à temps sur {s.ponctualite_denominateur} terminée(s) dans la période avec échéance exploitable"""

    avertissement = (
        f"- ATTENTION : {s.taches_echeance_non_exploitable} échéance(s) sans "
        "fuseau horaire, exclues du calcul (à corriger dans l'application)"
        if s.taches_echeance_non_exploitable
        else ""
    )
    if avertissement:
        chiffres += f"\n{avertissement}"
    if s.ponctualite_denominateur == 0:
        chiffres += "\n- La ponctualité ne peut pas être mesurée : aucune tâche terminée dans la période n'avait d'échéance exploitable"

    return f"""Voici le bilan de mon application de tâches Schnev Task, établi le {aujourdhui}. Tous les chiffres ci-dessous sont calculés par l'application : ne les recalcule pas, commente-les.

MES CHIFFRES ({s.periode_jours} derniers jours) :
{chiffres}

Produis un commentaire en français, structuré ainsi :
1. **État d'avancement** : que disent ces chiffres.
2. **Performance** : suis-je performant ou pas ? Donne un score sur 10 en t'appuyant explicitement sur les chiffres fournis. Sois honnête, pas complaisant.
3. **Points forts** et **à surveiller**.
4. **Conseils concrets** : 2 à 3 actions prioritaires déduites de ces chiffres.

Reste concis : 250 mots maximum. Utilise uniquement les données fournies, n'invente rien."""


def _extraire_rapport(sortie: str) -> str:
    lignes = [l for l in sortie.splitlines() if not l.lstrip().startswith(">")]
    return "\n".join(lignes).strip()


async def _lancer_opencode(prompt: str) -> str:
    # subprocess dans un thread : asyncio.create_subprocess_exec n'est pas
    # utilisable sous l'évent loop utilisé par uvicorn sur Windows.
    # OpenCode tourne dans un dossier vide dédié, avec un agent dédié
    # dont toutes les permissions d'outils sont explicitement refusées.
    dossier = Path(tempfile.mkdtemp(prefix="schnev-bilan-"))
    (dossier / "opencode.jsonc").write_text(
        json.dumps(AGENT_BILAN, indent=2), encoding="utf-8"
    )

    def _executer() -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                _trouver_opencode(),
                "run",
                "--agent",
                "bilan",
                "--title",
                "Bilan Schnev Task",
                "--archived",
                prompt,
            ],
            cwd=str(dossier),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=DELAI_OPENCODE,
        )

    try:
        proc = await asyncio.to_thread(_executer)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"OpenCode n'est pas installé : {exc}",
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="OpenCode n'a pas répondu dans le délai imparti.",
        ) from exc
    finally:
        shutil.rmtree(dossier, ignore_errors=True)

    if proc.returncode != 0 or not (proc.stdout or "").strip():
        indice = (proc.stderr or "").strip().splitlines()[-1] if proc.stderr else ""
        detail = f"OpenCode a échoué (code {proc.returncode})."
        if "Free usage limit" in (proc.stderr or ""):
            detail = (
                "OpenCode a atteint sa limite d'utilisation gratuite du modèle. "
                "Connecte un fournisseur (opencode auth) ou réessaie plus tard."
            )
        elif indice:
            detail = f"OpenCode a échoué (code {proc.returncode}) : {indice}"
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=detail,
        )

    rapport = _extraire_rapport(proc.stdout)
    if not rapport:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OpenCode n'a produit aucun rapport.",
        )
    return rapport


def _archiver(identifiant: str, rapport: str) -> None:
    DOSSIER_BILANS.mkdir(exist_ok=True)
    horodatage = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M%S")
    chemin = DOSSIER_BILANS / f"bilan-{horodatage}-{identifiant}.md"
    chemin.write_text(
        f"# Bilan Schnev Task — {identifiant}\n\n{rapport}\n", encoding="utf-8"
    )


@router.post("", response_model=BilanRead, status_code=status.HTTP_200_OK)
async def generer_bilan(
    periode_jours: int = Query(default=30, ge=1, le=365),
) -> BilanRead:
    donnees = _collecter_donnees()
    if not donnees:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aucune tâche à analyser : créez d'abord une tâche.",
        )

    statistiques = _calculer_statistiques(donnees, periode_jours)
    prompt = _construire_prompt(statistiques)
    rapport = await _lancer_opencode(prompt)

    identifiant = uuid.uuid4().hex[:8]
    _archiver(identifiant, rapport)

    return BilanRead(
        id=identifiant,
        date_generation=datetime.now(timezone.utc),
        periode_jours=periode_jours,
        taches_analysees=len(donnees),
        statistiques=statistiques,
        rapport=rapport,
    )
