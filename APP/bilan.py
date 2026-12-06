"""Génération du bilan de performance via OpenCode.

La route POST /bilan rassemble les données réelles de l'application
(tâches, progression, historique git), les transmet à l'agent OpenCode
en ligne de commande, puis renvoie et archive le rapport produit.
"""

import asyncio
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from APP.database.database import connecter, lire_detail_tache, lister_taches

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_BILANS = RACINE / "bilans"

DELAI_OPENCODE = 240  # secondes

router = APIRouter(prefix="/bilan", tags=["bilan"])


class BilanRead(BaseModel):
    date_generation: datetime
    taches_analysees: int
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


def _construire_prompt(donnees: list[dict]) -> str:
    lignes_taches = "\n".join(
        f"- {t['titre']} : statut {t['statut']}, créée le {t['date_creation']},"
        f" échéance {t['date_echeance'] or 'non définie'},"
        f" {t['etapes_terminees']}/{t['etapes_total']} étapes terminées"
        for t in donnees
    )
    try:
        git = subprocess.run(
            ["git", "log", "--oneline", "--no-decorate", "-10"],
            cwd=str(RACINE),
            capture_output=True,
            text=True,
            timeout=15,
        )
        historique = git.stdout.strip() or "(aucun historique git)"
    except (OSError, subprocess.SubprocessError):
        historique = "(historique git indisponible)"

    aujourdhui = datetime.now(timezone.utc).isoformat()
    return f"""Tu es mon coach de productivité personnelle. Voici les données de mon application de gestion de tâches Schnev Task, extraites le {aujourdhui}.

MES TÂCHES (statut : en_attente / en_cours / terminee) :
{lignes_taches or '(aucune tâche)'}

MON HISTORIQUE GIT RÉCENT :
{historique}

Analyse et produis un bilan en français, structuré ainsi :
1. **État d'avancement** : résumé clair de mes tâches (combien terminées, en cours, en attente, en retard).
2. **Performance** : suis-je performant ou pas ? Donne un score sur 10 avec justification chiffrée (taux de complétion, retards, équilibre des statuts, progression des checklists). Sois honnête, pas complaisant.
3. **Points forts** : ce qui est bien avancé.
4. **À surveiller** : retards, tâches en attente, checklists bloquées.
5. **Conseils concrets** : 2 à 3 actions prioritaires, liées à mes tâches réelles (cite-les par leur titre).

Reste concis : 300 mots maximum. Utilise uniquement les données fournies, n'invente rien."""


def _collecter_donnees() -> list[dict]:
    conn = connecter()
    try:
        donnees = []
        for t in lister_taches(conn):
            detail = lire_detail_tache(conn, t["id"])
            donnees.append(
                {
                    "titre": detail["titre"],
                    "statut": detail["statut"],
                    "date_creation": detail["date_creation"],
                    "date_echeance": detail["date_echeance"],
                    "etapes_terminees": detail["progression"]["terminees"],
                    "etapes_total": detail["progression"]["total"],
                }
            )
        return donnees
    finally:
        conn.close()


def _extraire_rapport(sortie: str) -> str:
    lignes = [l for l in sortie.splitlines() if not l.lstrip().startswith(">")]
    rapport = "\n".join(lignes).strip()
    return rapport or sortie.strip()


async def _lancer_opencode(prompt: str) -> str:
    # subprocess dans un thread : asyncio.create_subprocess_exec n'est pas
    # utilisable sous l'évent loop utilisé par uvicorn sur Windows.
    def _executer() -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                _trouver_opencode(),
                "run",
                "--title",
                "Bilan Schnev Task",
                "--archived",
                prompt,
            ],
            cwd=str(RACINE),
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

    rapport = _extraire_rapport(proc.stdout or "")
    if not rapport:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OpenCode n'a produit aucun rapport.",
        )
    return rapport


def _archiver(rapport: str) -> None:
    DOSSIER_BILANS.mkdir(exist_ok=True)
    horodatage = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M")
    chemin = DOSSIER_BILANS / f"bilan-{horodatage}.md"
    chemin.write_text(f"# Bilan Schnev Task\n\n{rapport}\n", encoding="utf-8")


@router.post("", response_model=BilanRead, status_code=status.HTTP_200_OK)
async def generer_bilan() -> BilanRead:
    donnees = _collecter_donnees()
    if not donnees:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aucune tâche à analyser : créez d'abord une tâche.",
        )
    prompt = _construire_prompt(donnees)
    rapport = await _lancer_opencode(prompt)
    _archiver(rapport)
    return BilanRead(
        date_generation=datetime.now(timezone.utc),
        taches_analysees=len(donnees),
        rapport=rapport,
    )
