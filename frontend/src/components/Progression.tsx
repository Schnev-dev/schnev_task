import type { Progression as ProgressionType } from "../types";

export function Progression({ progression }: { progression: ProgressionType }) {
  const { terminees, total } = progression;
  const pourcentage = total === 0 ? 0 : Math.round((terminees / total) * 100);
  const texte =
    total === 0
      ? "Aucune étape"
      : `${terminees} étape${terminees > 1 ? "s" : ""} terminée${terminees > 1 ? "s" : ""} sur ${total}`;

  return (
    <section className="progression" aria-label="Progression">
      <div
        className="progression-barre"
        role="progressbar"
        aria-valuenow={terminees}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-label={texte}
      >
        <div className="progression-remplie" style={{ width: `${pourcentage}%` }} />
      </div>
      <p className="progression-texte">{texte}</p>
    </section>
  );
}
