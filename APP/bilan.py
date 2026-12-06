"""Génération du bilan de performance via OpenCode.

Le backend calcule lui-même les statistiques du bilan (période, tâches
terminées, respect des échéances, étapes cochées), les affiche dans
l'interface, puis demande à OpenCode — exécuté sans outils dans un
dossier dédié — de les commenter. Chaque rapport reçoit un identifiant
unique et est archivé par le backend.
"""

import asyncio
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
    taches_terminees_a_temps: int
    taux_acheve_a_temps: float = Field(ge=0, le=100)
    etapes_total: int
    etapes_terminees: int
    etapes_cochees_periode: int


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


def _lire_date(valeur: str | None) -> datetime | None:
    if not valeur:
        return None
    try:
        return datetime.fromisoformat(valeur)
    except ValueError:
        try:
            return datetime.fromisoformat(valeur.replace("Z", "+00:00"))
        except ValueError:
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
    avec_echeance = [t for t in donnees if t["date_echeance"]]

    terminees_periode = [
        t
        for t in terminees
        if (d := _lire_date(t["date_fin"])) is not None and d >= debut_periode
    ]

    terminees_a_temps = 0
    for t in terminees:
        fin = _lire_date(t["date_fin"])
        echeance = _lire_date(t["date_echeance"])
        if fin is not None and echeance is not None and fin <= echeance:
            terminees_a_temps += 1

    en_retard = [
        t
        for t in donnees
        if t["statut"] != "terminee"
        and (e := _lire_date(t["date_echeance"])) is not None
        and e < maintenant
    ]

    etapes = [e for t in donnees for e in t["etapes"]]
    etapes_cochees_periode = [
        e
        for e in etapes
        if (d := _lire_date(e["date_terminee"])) is not None and d >= debut_periode
    ]

    denominateur_a_temps = len([t for t in terminees if t["date_echeance"]])
    taux = (
        100.0 * terminees_a_temps / denominateur_a_temps
        if denominateur_a_temps
        else 0.0
    )

    return StatistiquesBilan(
        periode_jours=periode_jours,
        taches_total=len(donnees),
        taches_terminees=len(terminees),
        taches_terminees_periode=len(terminees_periode),
        taches_en_cours=len([t for t in donnees if t["statut"] == "en_cours"]),
        taches_en_attente=len([t for t in donnees if t["statut"] == "en_attente"]),
        taches_en_retard=len(en_retard),
        taches_avec_echeance=len(avec_echeance),
        taches_terminees_a_temps=terminees_a_temps,
        taux_acheve_a_temps=round(taux, 1),
        etapes_total=len(etapes),
        etapes_terminees=len([e for e in etapes if e["terminee"]]),
        etapes_cochees_periode=len(etapes_cochees_periode),
    )


def _lignes_taches(donnees: list[dict[str, Any]]) -> str:
    lignes = []
    for t in donnees:
        echeance = (t["date_echeance"] or "non définie")[:10]
        fin = (t["date_fin"] or "—")[:10]
        lignes.append(
            f"- {t['titre']} : statut {t['statut']}, échéance {echeance}, "
            f"terminée le {fin}, "
            f"{t['progression']['terminees']}/{t['progression']['total']} étapes"
        )
    return "\n".join(lignes) or "- (aucune tâche)"


def _historique_git() -> str:
    try:
        git = subprocess.run(
            ["git", "log", "--oneline", "--no-decorate", "-10"],
            cwd=str(RACINE),
            capture_output=True,
            text=True,
            timeout=15,
        )
        return git.stdout.strip() or "(aucun historique git)"
    except (OSError, subprocess.SubprocessError):
        return "(historique git indisponible)"


def _construire_prompt(
    statistiques: StatistiquesBilan, donnees: list[dict[str, Any]]
) -> str:
    aujourdhui = datetime.now(timezone.utc).isoformat()
    s = statistiques
    chiffres = f"""- Tâches au total : {s.taches_total}
- Tâches terminées : {s.taches_terminees} (dont {s.taches_terminees_periode} sur les {s.periode_jours} derniers jours)
- Tâches en cours : {s.taches_en_cours}
- Tâches en attente : {s.taches_en_attente}
- Tâches en retard (échéance dépassée, non terminées) : {s.taches_en_retard}
- Tâches avec échéance : {s.taches_avec_echeance}
- Tâches terminées à temps (fin avant l'échéance) : {s.taches_terminees_a_temps} — soit {s.taux_acheve_a_temps} % des tâches terminées avec échéance
- Étapes cochées au total : {s.etapes_terminees} sur {s.etapes_total}
- Étapes cochées sur les {s.periode_jours} derniers jours : {s.etapes_cochees_periode}"""

    return f"""Tu es mon coach de productivité personnelle. Voici le bilan de mon application de tâches Schnev Task, établi le {aujourdhui}. Tous les chiffres ci-dessous sont calculés par l'application : ne les recalcule pas, commente-les.

MES CHIFFRES ({s.periode_jours} derniers jours) :
{chiffres}

MES TÂCHES :
{_lignes_taches(donnees)}

MON HISTORIQUE GIT RÉCENT :
{_historique_git()}

Produis un commentaire en français, structuré ainsi :
1. **État d'avancement** : que disent ces chiffres.
2. **Performance** : suis-je performant ou pas ? Donne un score sur 10 en t'appuyant explicitement sur les chiffres fournis (punctualité des échéances, rythme des étapes cochées, équilibre des statuts). Sois honnête, pas complaisant.
3. **Points forts** et **à surveiller**.
4. **Conseils concrets** : 2 à 3 actions prioritaires, liées à mes tâches réelles (cite-les par leur titre).

Reste concis : 300 mots maximum. Utilise uniquement les données fournies, n'invente rien."""


def _extraire_rapport(sortie: str) -> str:
    lignes = [l for l in sortie.splitlines() if not l.lstrip().startswith(">")]
    return "\n".join(lignes).strip()


async def _lancer_opencode(prompt: str) -> str:
    # subprocess dans un thread : asyncio.create_subprocess_exec n'est pas
    # utilisable sous l'évent loop utilisé par uvicorn sur Windows.
    # OpenCode tourne dans un dossier vide dédié, avec l'agent "plan"
    # (lecture seule) : aucun outil, aucun accès au dépôt.
    dossier = tempfile.mkdtemp(prefix="schnev-bilan-")

    def _executer() -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                _trouver_opencode(),
                "run",
                "--agent",
                "plan",
                "--title",
                "Bilan Schnev Task",
                "--archived",
                prompt,
            ],
            cwd=dossier,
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
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"OpenCode a échoué (code {proc.returncode}).",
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
    prompt = _construire_prompt(statistiques, donnees)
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
