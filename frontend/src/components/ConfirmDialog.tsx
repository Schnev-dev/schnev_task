import { useEffect, useRef } from "react";

interface Props {
  titre: string;
  message: string;
  confirmation: string;
  annulation?: string;
  onConfirmer: () => void;
  onAnnuler: () => void;
}

export function ConfirmDialog({
  titre,
  message,
  confirmation,
  annulation = "Annuler",
  onConfirmer,
  onAnnuler,
}: Props) {
  const boutonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    boutonRef.current?.focus();
  }, []);

  return (
    <div
      className="voile"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-titre"
    >
      <div className="boite">
        <h2 id="confirm-titre">{titre}</h2>
        <p>{message}</p>
        <div className="boite-actions">
          <button type="button" className="bouton-secondaire" onClick={onAnnuler}>
            {annulation}
          </button>
          <button
            ref={boutonRef}
            type="button"
            className="bouton-danger"
            onClick={onConfirmer}
          >
            {confirmation}
          </button>
        </div>
      </div>
    </div>
  );
}
