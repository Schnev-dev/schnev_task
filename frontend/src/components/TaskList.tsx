import { useMemo, useState } from "react";
import type { StatutTache, Tache } from "../types";
import { STATUTS } from "../types";
import { StatusBadge } from "./StatusBadge";

interface Props {
  taches: Tache[];
  occupees: Set<number>;
  selectionId: number | null;
  onSelect: (id: number) => void;
  onCreer: () => void;
  onBilan: () => void;
}

function formaterDate(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("fr-FR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function TaskList({ taches, occupees, selectionId, onSelect, onCreer, onBilan }: Props) {
  const [recherche, setRecherche] = useState("");
  const [filtre, setFiltre] = useState<StatutTache | "tous">("tous");

  const resultats = useMemo(() => {
    const terme = recherche.trim().toLowerCase();
    return taches.filter((t) => {
      const correspondTitre = !terme || t.titre.toLowerCase().includes(terme);
      const correspondStatut = filtre === "tous" || t.statut === filtre;
      return correspondTitre && correspondStatut;
    });
  }, [taches, recherche, filtre]);

  return (
    <div className="liste">
      <header className="liste-entete">
        <h1>Schnev Task</h1>
        <div className="liste-entete-actions">
          <button type="button" className="bouton-secondaire" onClick={onBilan}>
            Bilan
          </button>
          <button type="button" className="bouton-principal" onClick={onCreer}>
            + Nouvelle tâche
          </button>
        </div>
      </header>
      <div className="liste-outils">
        <label className="champ recherche">
          <span className="visuellement-cache">Rechercher par titre</span>
          <input
            type="search"
            value={recherche}
            onChange={(e) => setRecherche(e.target.value)}
            placeholder="Rechercher par titre…"
          />
        </label>
        <label className="champ">
          <span className="visuellement-cache">Filtrer par statut</span>
          <select
            value={filtre}
            onChange={(e) => setFiltre(e.target.value as StatutTache | "tous")}
          >
            <option value="tous">Tous les statuts</option>
            {STATUTS.map((s) => (
              <option key={s.valeur} value={s.valeur}>
                {s.libelle}
              </option>
            ))}
          </select>
        </label>
      </div>
      <ul className="liste-taches">
        {resultats.map((tache) => (
          <li key={tache.id}>
            <button
              type="button"
              className={`carte-tache${tache.id === selectionId ? " selectionnee" : ""}`}
              onClick={() => onSelect(tache.id)}
              aria-current={tache.id === selectionId ? "true" : undefined}
            >
              <span className="carte-titre">{tache.titre}</span>
              <span className="carte-meta">
                <StatusBadge statut={tache.statut} />
                {tache.date_echeance && (
                  <span className="carte-echeance">
                    Échéance : {formaterDate(tache.date_echeance)}
                  </span>
                )}
              </span>
            </button>
          </li>
        ))}
      </ul>
      {resultats.length === 0 && (
        <p className="vide">
          {taches.length === 0
            ? "Aucune tâche pour le moment. Créez votre première tâche."
            : "Aucune tâche ne correspond à cette recherche."}
        </p>
      )}
      {occupees.size > 0 && <p className="chargement-indice">Opération en cours…</p>}
    </div>
  );
}
