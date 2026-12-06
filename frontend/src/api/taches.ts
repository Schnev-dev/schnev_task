import { requete } from "./http";
import type { Etape, Tache, TacheDetail, TacheInput } from "../types";

export interface StatistiquesBilan {
  periode_jours: number;
  taches_total: number;
  taches_terminees: number;
  taches_terminees_periode: number;
  taches_en_cours: number;
  taches_en_attente: number;
  taches_en_retard: number;
  taches_avec_echeance: number;
  taches_echeance_non_exploitable: number;
  etapes_total: number;
  etapes_terminees: number;
  etapes_cochees_periode: number;
  ponctualite_numerateur: number;
  ponctualite_denominateur: number;
  taux_acheve_a_temps: number;
}

export interface Bilan {
  id: string;
  date_generation: string;
  periode_jours: number;
  taches_analysees: number;
  statistiques: StatistiquesBilan;
  rapport: string;
}

export async function demanderBilan(periodeJours: number): Promise<Bilan> {
  return requete<Bilan>(`${BASE}/bilan?periode_jours=${periodeJours}`, {
    method: "POST",
  });
}

const BASE = import.meta.env.VITE_API_URL ?? "/api";

export interface EtapeInput {
  titre: string;
  position: number;
  terminee?: boolean;
}

export type EtapePatch = Partial<{
  titre: string;
  position: number;
  terminee: boolean;
}>;

export type TachePatch = Partial<{
  titre: string;
  description: string;
  statut: Tache["statut"];
  date_echeance: string | null;
}>;

export function listerTaches(): Promise<Tache[]> {
  return requete<Tache[]>(`${BASE}/taches`);
}

export function lireTache(id: number): Promise<TacheDetail> {
  return requete<TacheDetail>(`${BASE}/taches/${id}`);
}

export function creerTache(tache: TacheInput): Promise<Tache> {
  return requete<Tache>(`${BASE}/taches`, {
    method: "POST",
    body: JSON.stringify(tache),
  });
}

export function modifierTache(id: number, maj: TachePatch): Promise<Tache> {
  return requete<Tache>(`${BASE}/taches/${id}`, {
    method: "PATCH",
    body: JSON.stringify(maj),
  });
}

export function supprimerTache(id: number): Promise<void> {
  return requete<void>(`${BASE}/taches/${id}`, { method: "DELETE" });
}

export function creerEtape(tacheId: number, etape: EtapeInput): Promise<Etape> {
  return requete<Etape>(`${BASE}/taches/${tacheId}/etapes`, {
    method: "POST",
    body: JSON.stringify(etape),
  });
}

export function modifierEtape(
  tacheId: number,
  etapeId: number,
  maj: EtapePatch,
): Promise<Etape> {
  return requete<Etape>(`${BASE}/taches/${tacheId}/etapes/${etapeId}`, {
    method: "PATCH",
    body: JSON.stringify(maj),
  });
}

export function supprimerEtape(tacheId: number, etapeId: number): Promise<void> {
  return requete<void>(`${BASE}/taches/${tacheId}/etapes/${etapeId}`, {
    method: "DELETE",
  });
}

/** Convertit une valeur d'input datetime-local (YYYY-MM-DDTHH:mm) en ISO 8601 avec fuseau. */
export function versIsoAvecFuseau(valeur: string): string | null {
  if (!valeur) return null;
  const date = new Date(valeur);
  if (Number.isNaN(date.getTime())) return null;
  return date.toISOString();
}

/** Convertit une date ISO du backend en valeur d'input datetime-local. */
export function versValeurLocale(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const decalage = date.getTimezoneOffset();
  const locale = new Date(date.getTime() - decalage * 60000);
  return locale.toISOString().slice(0, 16);
}
