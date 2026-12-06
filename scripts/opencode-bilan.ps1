<#
.SYNOPSIS
  Bilan de performance Schnev Task, généré et archivé par le backend.
.DESCRIPTION
  Appelle POST /bilan du backend FastAPI : les statistiques sont
  calculées par le backend, commentées par OpenCode, et le rapport est
  archivé (identifiant unique) dans bilans/ côté backend. Ce script
  affiche le rapport.
.PARAMETER ApiUrl
  Adresse du backend (défaut http://127.0.0.1:8000).
.PARAMETER PeriodeJours
  Période d'analyse en jours (défaut 30).
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\opencode-bilan.ps1 -PeriodeJours 7
#>
param(
  [string] $ApiUrl = 'http://127.0.0.1:8000',
  [int] $PeriodeJours = 30
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

try {
  Write-Host "Génération du bilan sur $PeriodeJours jours (backend + OpenCode)..." -ForegroundColor Cyan
  $bilan = Invoke-RestMethod -Method Post -Uri "$ApiUrl/bilan`?periode_jours=$PeriodeJours" -TimeoutSec 300
} catch {
  $detail = ''
  if ($_.ErrorDetails.Message) { $detail = $_.ErrorDetails.Message }
  if ($detail -match 'Aucune tâche') {
    Write-Error "Aucune tâche à analyser : crée d'abord une tâche dans l'application."
  } elseif ($detail -match 'OpenCode') {
    Write-Error "Problème OpenCode : $detail"
  } else {
    Write-Error "Backend inaccessible sur $ApiUrl. Démarre-le avec : uvicorn main:app"
  }
  exit 1
}

$s = $bilan.statistiques
Write-Host ""
Write-Host "=== Chiffres ($($s.periode_jours) jours) ===" -ForegroundColor Blue
Write-Host "Tâches : $($s.taches_total) au total, $($s.taches_terminees) terminées ($($s.taches_terminees_periode) sur la période), $($s.taches_en_cours) en cours, $($s.taches_en_attente) en attente, $($s.taches_en_retard) en retard"
if ($s.ponctualite_denominateur -eq 0) {
  Write-Host "Ponctualité : aucune donnée (aucune tâche terminée dans la période avec échéance exploitable)"
} else {
  Write-Host "Ponctualité : $($s.ponctualite_numerateur)/$($s.ponctualite_denominateur) terminées à temps ($($s.taux_acheve_a_temps) %)"
}
Write-Host "Étapes : $($s.etapes_terminees)/$($s.etapes_total) cochées, dont $($s.etapes_cochees_periode) sur la période"
if ($s.taches_echeance_non_exploitable -gt 0) {
  Write-Host "ATTENTION : $($s.taches_echeance_non_exploitable) échéance(s) sans fuseau horaire, exclues du calcul (à corriger)." -ForegroundColor Yellow
}
Write-Host ""
Write-Host "=== Rapport (bilan $($bilan.id)) ===" -ForegroundColor Blue
Write-Host $bilan.rapport
Write-Host ""
Write-Host "Rapport archivé par le backend dans bilans/ (identifiant $($bilan.id))." -ForegroundColor Green
