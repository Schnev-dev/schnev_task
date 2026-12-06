import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { StatutTache, TacheDetail } from "../types";
import { STATUTS } from "../types";
import {
  creerEtape,
  lireTache,
  modifierEtape,
  modifierTache,
  supprimerEtape,
  supprimerTache,
} from "../api/taches";
import { messageErreur } from "../api/http";
import { StatusBadge } from "./StatusBadge";
import { Progression } from "./Progression";
import { ConfirmDialog } from "./ConfirmDialog";

interface Props {
  tacheId: number;
  onModifier: (tache: TacheDetail) => void;
  onSupprimee: () => void;
  onRetour: () => void;
}

function formaterDate(iso: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("fr-FR", {
    day: "2-digit",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function TaskDetail({ tacheId, onModifier, onSupprimee, onRetour }: Props) {
  const queryClient = useQueryClient();
  const [erreurEtat, setErreurEtat] = useState<string | null>(null);
  const [erreurEtape, setErreurEtape] = useState<string | null>(null);
  const [nouvelleEtape, setNouvelleEtape] = useState("");
  const [renommage, setRennomage] = useState<{ id: number; titre: string } | null>(null);
  const [confirmationSuppression, setConfirmationSuppression] = useState(false);

  const detail = useQuery({
    queryKey: ["tache", tacheId],
    queryFn: () => lireTache(tacheId),
    retry: false,
  });

  function invalider() {
    queryClient.invalidateQueries({ queryKey: ["tache", tacheId] });
    queryClient.invalidateQueries({ queryKey: ["taches"] });
  }

  const majStatut = useMutation({
    mutationFn: (statut: StatutTache) => modifierTache(tacheId, { statut }),
    onSuccess: () => {
      setErreurEtat(null);
      invalider();
    },
    onError: (e) => setErreurEtat(messageErreur(e)),
  });

  const cocherEtape = useMutation({
    mutationFn: ({ id, terminee }: { id: number; terminee: boolean }) =>
      modifierEtape(tacheId, id, { terminee }),
    onSuccess: () => {
      setErreurEtape(null);
      invalider();
    },
    onError: (e) => setErreurEtape(messageErreur(e)),
  });

  const renommerEtape = useMutation({
    mutationFn: ({ id, titre }: { id: number; titre: string }) =>
      modifierEtape(tacheId, id, { titre }),
    onSuccess: () => {
      setRennomage(null);
      setErreurEtape(null);
      invalider();
    },
    onError: (e) => setErreurEtape(messageErreur(e)),
  });

  const ajouterEtape = useMutation({
    mutationFn: (titre: string) => {
      const positions = (detail.data?.etapes ?? []).map((e) => e.position);
      const position = positions.length === 0 ? 0 : Math.max(...positions) + 1;
      return creerEtape(tacheId, { titre, position });
    },
    onSuccess: () => {
      setNouvelleEtape("");
      setErreurEtape(null);
      invalider();
    },
    onError: (e) => setErreurEtape(messageErreur(e)),
  });

  const enleverEtape = useMutation({
    mutationFn: (etapeId: number) => supprimerEtape(tacheId, etapeId),
    onSuccess: () => {
      setErreurEtape(null);
      invalider();
    },
    onError: (e) => setErreurEtape(messageErreur(e)),
  });

  const supprimer = useMutation({
    mutationFn: () => supprimerTache(tacheId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["taches"] });
      onSupprimee();
    },
  });

  if (detail.isPending) {
    return (
      <div className="detail">
        <p className="chargement">Chargement de la tâche…</p>
      </div>
    );
  }

  if (detail.isError) {
    return (
      <div className="detail">
        <button type="button" className="retour" onClick={onRetour}>
          ← Retour
        </button>
        <p className="erreur" role="alert">
          {messageErreur(detail.error)}
        </p>
      </div>
    );
  }

  const tache = detail.data;

  function soumettreEtape(e: React.FormEvent) {
    e.preventDefault();
    const titre = nouvelleEtape.trim();
    if (titre) ajouterEtape.mutate(titre);
  }

  function validerRenommage(e: React.FormEvent) {
    e.preventDefault();
    if (!renommage) return;
    const titre = renommage.titre.trim();
    if (titre.length >= 1) renommerEtape.mutate({ id: renommage.id, titre });
  }

  return (
    <div className="detail">
      <button type="button" className="retour" onClick={onRetour}>
        ← Retour
      </button>

      <header className="detail-entete">
        <div>
          <h2>{tache.titre}</h2>
          <StatusBadge statut={tache.statut} />
        </div>
        <div className="detail-actions">
          <button
            type="button"
            className="bouton-secondaire"
            onClick={() => onModifier(tache)}
          >
            Modifier
          </button>
          <button
            type="button"
            className="bouton-danger"
            onClick={() => setConfirmationSuppression(true)}
          >
            Supprimer
          </button>
        </div>
      </header>

      {tache.date_echeance && (
        <p className="detail-echeance">
          Échéance : {formaterDate(tache.date_echeance)}
        </p>
      )}

      <label className="champ">
        <span className="champ-libelle">Statut (modifié manuellement)</span>
        <select
          value={tache.statut}
          onChange={(e) => majStatut.mutate(e.target.value as StatutTache)}
          disabled={majStatut.isPending}
        >
          {STATUTS.map((s) => (
            <option key={s.valeur} value={s.valeur}>
              {s.libelle}
            </option>
          ))}
        </select>
      </label>
      {erreurEtat && <p className="erreur" role="alert">{erreurEtat}</p>}

      <section className="detail-description">
        <h3>Description</h3>
        <p>{tache.description}</p>
      </section>

      <section className="etapes" aria-label="Étapes de la tâche">
        <h3>Checklist</h3>
        <Progression progression={tache.progression} />

        {tache.etapes.length > 0 && (
          <ul className="etapes-liste">
            {tache.etapes.map((etape) => (
              <li key={etape.id} className={`etape${etape.terminee ? " terminee" : ""}`}>
                <input
                  type="checkbox"
                  className="case-etape"
                  checked={etape.terminee}
                  onChange={() =>
                    cocherEtape.mutate({
                      id: etape.id,
                      terminee: !etape.terminee,
                    })
                  }
                  aria-label={etape.titre}
                />
                {renommage?.id === etape.id ? (
                  <form className="etape-renommage" onSubmit={validerRenommage}>
                    <input
                      type="text"
                      value={renommage.titre}
                      onChange={(e) =>
                        setRennomage({ id: etape.id, titre: e.target.value })
                      }
                      autoFocus
                      aria-label="Nouveau titre de l'étape"
                    />
                    <button type="submit" className="bouton-principal" disabled={renommerEtape.isPending}>
                      Enregistrer
                    </button>
                    <button
                      type="button"
                      className="bouton-secondaire"
                      onClick={() => setRennomage(null)}
                    >
                      Annuler
                    </button>
                  </form>
                ) : (
                  <>
                    <span className="etape-titre">{etape.titre}</span>
                    <span className="etape-actions">
                      <button
                        type="button"
                        className="bouton-icone"
                        onClick={() => setRennomage({ id: etape.id, titre: etape.titre })}
                        aria-label={`Renommer l'étape ${etape.titre}`}
                      >
                        Renommer
                      </button>
                      <button
                        type="button"
                        className="bouton-icone bouton-icone-danger"
                        onClick={() => enleverEtape.mutate(etape.id)}
                        aria-label={`Supprimer l'étape ${etape.titre}`}
                      >
                        Supprimer
                      </button>
                    </span>
                  </>
                )}
              </li>
            ))}
          </ul>
        )}

        <form className="etape-ajout" onSubmit={soumettreEtape}>
          <label className="champ">
            <span className="visuellement-cache">Titre de la nouvelle étape</span>
            <input
              type="text"
              value={nouvelleEtape}
              onChange={(e) => setNouvelleEtape(e.target.value)}
              placeholder="Ajouter une étape…"
              minLength={1}
            />
          </label>
          <button
            type="submit"
            className="bouton-principal"
            disabled={ajouterEtape.isPending || nouvelleEtape.trim().length === 0}
          >
            Ajouter
          </button>
        </form>
        {erreurEtape && (
          <p className="erreur" role="alert">
            {erreurEtape}
          </p>
        )}
      </section>

      {confirmationSuppression && (
        <ConfirmDialog
          titre="Supprimer la tâche"
          message={`Supprimer « ${tache.titre} » et ses ${tache.progression.total} étape(s) ? Cette action est définitive.`}
          confirmation="Supprimer"
          onConfirmer={() => supprimer.mutate()}
          onAnnuler={() => setConfirmationSuppression(false)}
        />
      )}
      {supprimer.isError && (
        <p className="erreur" role="alert">
          {messageErreur(supprimer.error)}
        </p>
      )}
    </div>
  );
}
