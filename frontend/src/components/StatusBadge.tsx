import type { StatutTache } from "../types";
import { libelleStatut } from "../types";

export function StatusBadge({ statut }: { statut: StatutTache }) {
  return (
    <span className={`badge badge-${statut}`}>
      <span className="badge-point" aria-hidden="true" />
      {libelleStatut(statut)}
    </span>
  );
}
