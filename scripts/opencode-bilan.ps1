<#
.SYNOPSIS
  Bilan de performance via OpenCode : analyse tes tâches et ton activité,
  puis indique où tu en es et si tu es performant.
.DESCRIPTION
  1. Interroge l'API Schnev Task (tâches, statuts, échéances, progression).
  2. Récupère ton activité git récente.
  3. Demande à OpenCode une évaluation : avancées, retards, score, conseils.
  Le rapport est enregistré dans bilans/ et affiché dans le terminal.
.PARAMETER ApiUrl
  Adresse du backend (défaut http://127.0.0.1:8000).
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\opencode-bilan.ps1
#>
param(
  [string] $ApiUrl = 'http://127.0.0.1:8000'
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

# --- 1. Données : tâches et progression -------------------------------------

try {
  $taches = Invoke-RestMethod -Uri "$ApiUrl/taches" -TimeoutSec 10
} catch {
  Write-Error "Backend inaccessible sur $ApiUrl. Démarre-le avec : uvicorn main:app"
  exit 1
}

$donnees = @()
foreach ($t in $taches) {
  $d = Invoke-RestMethod -Uri "$ApiUrl/taches/$($t.id)" -TimeoutSec 10
  $donnees += [PSCustomObject]@{
    titre           = $d.titre
    statut          = $d.statut
    date_creation   = $d.date_creation
    date_echeance   = $d.date_echeance
    etapes_terminees = $d.progression.terminees
    etapes_total    = $d.progression.total
  }
}

# --- 2. Données : activité git -----------------------------------------------

$gitLog = git log --oneline --no-decorate -10 2>$null
if (-not $gitLog) { $gitLog = @('(aucun historique git)') }

# --- 3. Prompt --------------------------------------------------------------

$dateJour = Get-Date -Format 'yyyy-MM-dd HH:mm'
$chargeUtile = $donnees | ConvertTo-Json -Depth 3
$historique = ($gitLog -join "`n")

$prompt = @"
Tu es mon coach de productivité personnelle. Voici les données de mon application de gestion de tâches Schnev Task, extraites le $dateJour.

MES TÂCHES (JSON, statut : en_attente / en_cours / terminee) :
$chargeUtile

MON HISTORIQUE GIT RÉCENT :
$historique

Analyse et produis un bilan en français, structuré ainsi :
1. **État d'avancement** : résumé clair de mes tâches (combien terminées, en cours, en attente, en retard).
2. **Performance** : suis-je performant ou pas ? Donne un score sur 10 avec justification chiffrée (taux de complétion, retards, équilibre des statuts, progression des checklists). Sois honnête, pas complaisant.
3. **Points forts** : ce qui est bien avancé.
4. **À surveiller** : retards, tâches en attente, checklists bloquées.
5. **Conseils concrets** : 2 à 3 actions prioritaires, liées à mes tâches réelles (cite-les par leur titre).

Reste concis : 300 mots maximum. Utilise uniquement les données fournies, n'invente rien.
"@

# --- 4. Appel OpenCode ------------------------------------------------------

Write-Host "Analyse de $($donnees.Count) tâche(s) par OpenCode..." -ForegroundColor Cyan

# OpenCode écrit des messages d'information sur stderr : sans cela,
# ErrorActionPreference=Stop les transformerait en erreurs bloquantes.
$ErrorActionPreference = 'Continue'
$lignes = opencode run --title 'Bilan Schnev Task' --archived $prompt 2>&1
$ErrorActionPreference = 'Stop'
$rapport = ($lignes | ForEach-Object { $_.ToString() }) -join "`n"

# --- 5. Sauvegarde et affichage ---------------------------------------------

$dossier = Join-Path $PSScriptRoot '..\bilans'
New-Item -ItemType Directory -Force -Path $dossier | Out-Null
$fichier = Join-Path $dossier ("bilan-" + (Get-Date -Format 'yyyy-MM-dd-HHmm') + ".md")
@"
# Bilan Schnev Task — $dateJour

$rapport
"@ | Out-File -FilePath $fichier -Encoding utf8

Write-Host ""
Write-Host $rapport
Write-Host ""
Write-Host "Rapport enregistré : $fichier" -ForegroundColor Green
