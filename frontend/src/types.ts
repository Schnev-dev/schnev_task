export type StatutTache = "en_attente" | "en_cours" | "terminee";

export interface Tache {
  id: number;
  titre: string;
  description: string;
  statut: StatutTache;
  date_creation: string;
  date_modification: string;
  date_echeance: string | null;
  date_fin: string | null;
}

export interface Etape {
  id: number;
  tache_id: number;
  titre: string;
  position: number;
  terminee: boolean;
  date_terminee: string | null;
}

export interface Progression {
  terminees: number;
  total: number;
}

export interface TacheDetail extends Tache {
  etapes: Etape[];
  progression: Progression;
}

export interface TacheInput {
  titre: string;
  description: string;
  statut: StatutTache;
  date_echeance: string | null;
}

export const STATUTS: { valeur: StatutTache; libelle: string }[] = [
  { valeur: "en_attente", libelle: "En attente" },
  { valeur: "en_cours", libelle: "En cours" },
  { valeur: "terminee", libelle: "Terminée" },
];

export function libelleStatut(statut: StatutTache): string {
  return STATUTS.find((s) => s.valeur === statut)?.libelle ?? statut;
}
