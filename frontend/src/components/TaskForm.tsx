import { useEffect, useRef, useState } from "react";
import type { StatutTache, Tache, TacheInput } from "../types";
import { STATUTS } from "../types";
import { versIsoAvecFuseau, versValeurLocale } from "../api/taches";

interface Props {
  tache: Tache | null;
  occupee: boolean;
  erreur: string | null;
  onValider: (input: TacheInput) => void;
  onAnnuler: () => void;
}

export function TaskForm({ tache, occupee, erreur, onValider, onAnnuler }: Props) {
  const [titre, setTitre] = useState(tache?.titre ?? "");
  const [description, setDescription] = useState(tache?.description ?? "");
  const [statut, setStatut] = useState<StatutTache>(tache?.statut ?? "en_attente");
  const [echeance, setEcheance] = useState(versValeurLocale(tache?.date_echeance ?? null));
  const [probleme, setProbleme] = useState<string | null>(null);
  const titreRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    titreRef.current?.focus();
  }, []);

  function soumettre(e: React.FormEvent) {
    e.preventDefault();
    const titrePropre = titre.trim();
    const descriptionPropre = description.trim();
    if (titrePropre.length < 1) {
      setProbleme("Le titre est obligatoire.");
      return;
    }
    if (descriptionPropre.length < 10 || descriptionPropre.length > 200) {
      setProbleme("La description doit contenir entre 10 et 200 caractères.");
      return;
    }
    setProbleme(null);
    onValider({
      titre: titrePropre,
      description: descriptionPropre,
      statut,
      date_echeance: versIsoAvecFuseau(echeance),
    });
  }

  return (
    <div className="voile" role="dialog" aria-modal="true" aria-labelledby="form-titre">
      <div className="boite boite-form">
        <h2 id="form-titre">
          {tache ? "Modifier la tâche" : "Nouvelle tâche"}
        </h2>
        <form onSubmit={soumettre} noValidate>
          <label className="champ">
            <span className="champ-libelle">Titre</span>
            <input
              ref={titreRef}
              type="text"
              value={titre}
              onChange={(e) => setTitre(e.target.value)}
              required
              minLength={1}
              placeholder="Ex. Préparer la présentation"
            />
          </label>
          <label className="champ">
            <span className="champ-libelle">Description (10 à 200 caractères)</span>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              required
              minLength={10}
              maxLength={200}
              rows={3}
              placeholder="Décrivez la tâche en quelques mots (au moins 10 caractères)"
            />
            <span className="champ-aide">{description.trim().length}/200</span>
          </label>
          <div className="champ-rangee">
            <label className="champ">
              <span className="champ-libelle">Statut</span>
              <select
                value={statut}
                onChange={(e) => setStatut(e.target.value as StatutTache)}
              >
                {STATUTS.map((s) => (
                  <option key={s.valeur} value={s.valeur}>
                    {s.libelle}
                  </option>
                ))}
              </select>
            </label>
            <label className="champ">
              <span className="champ-libelle">Échéance</span>
              <input
                type="datetime-local"
                value={echeance}
                onChange={(e) => setEcheance(e.target.value)}
              />
            </label>
          </div>
          {(probleme || erreur) && (
            <p className="erreur" role="alert">
              {probleme ?? erreur}
            </p>
          )}
          <div className="boite-actions">
            <button type="button" className="bouton-secondaire" onClick={onAnnuler}>
              Annuler
            </button>
            <button type="submit" className="bouton-principal" disabled={occupee}>
              {occupee ? "Enregistrement…" : tache ? "Enregistrer" : "Créer"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
