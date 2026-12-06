import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { demanderBilan, type Bilan } from "../api/taches";
import { messageErreur } from "../api/http";

const PERIODES = [7, 30, 90];

/** Rendu minimaliste du markdown du rapport : titres ## et **gras**. */
function rendreRapport(rapport: string) {
  const lignes = rapport.split("\n");
  return lignes.map((ligne, index) => {
    const propre = ligne.trim();
    if (propre.startsWith("##")) {
      return <h3 key={index}>{propre.replace(/^#+\s*/, "")}</h3>;
    }
    if (propre.startsWith("#")) {
      return <h4 key={index}>{propre.replace(/^#+\s*/, "")}</h4>;
    }
    if (propre.startsWith("- ") || propre.startsWith("* ")) {
      return <li key={index}>{formater(propre.slice(2))}</li>;
    }
    if (propre === "") return null;
    return <p key={index}>{formater(propre)}</p>;
  });
}

function formater(texte: string) {
  const morceaux = texte.split(/\*\*(.+?)\*\*/g);
  return morceaux.map((morceau, i) =>
    i % 2 === 1 ? <strong key={i}>{morceau}</strong> : morceau,
  );
}

function Carte({ valeur, libelle }: { valeur: string | number; libelle: string }) {
  return (
    <div className="bilan-carte">
      <span className="bilan-carte-valeur">{valeur}</span>
      <span className="bilan-carte-libelle">{libelle}</span>
    </div>
  );
}

export function BilanPanel({ onRetour }: { onRetour: () => void }) {
  const [periode, setPeriode] = useState(30);
  const bilan = useMutation({
    mutationFn: (periodeJours: number) => demanderBilan(periodeJours),
  });

  const resultat: Bilan | undefined = bilan.data;
  const stats = resultat?.statistiques;

  return (
    <div className="detail bilan">
      <button type="button" className="retour" onClick={onRetour}>
        ← Retour
      </button>
      <header className="detail-entete">
        <div>
          <h2>Bilan de performance</h2>
          <p className="progression-texte">
            Les chiffres sont calculés par le backend ; OpenCode les commente.
          </p>
        </div>
        <div className="detail-actions bilan-outils">
          <label className="champ bilan-periode">
            <span className="visuellement-cache">Période en jours</span>
            <select
              value={periode}
              onChange={(e) => setPeriode(Number(e.target.value))}
            >
              {PERIODES.map((p) => (
                <option key={p} value={p}>
                  {p} derniers jours
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            className="bouton-principal"
            onClick={() => bilan.mutate(periode)}
            disabled={bilan.isPending}
          >
            {bilan.isPending ? "Analyse en cours…" : "Générer le bilan"}
          </button>
        </div>
      </header>

      {bilan.isPending && (
        <p className="chargement">
          OpenCode analyse tes chiffres… Cela peut prendre jusqu'à une minute.
        </p>
      )}

      {bilan.isError && (
        <p className="erreur" role="alert">
          {messageErreur(bilan.error)}
        </p>
      )}

      {stats && (
        <section className="bilan-chiffres" aria-label="Chiffres du bilan">
          <div className="bilan-grille">
            <Carte
              valeur={`${stats.taches_terminees_periode}`}
              libelle={`tâche(s) terminée(s) sur ${stats.periode_jours} j`}
            />
            <Carte
              valeur={
                stats.ponctualite_denominateur === 0
                  ? "aucune donnée"
                  : `${stats.taux_acheve_a_temps} % (${stats.ponctualite_numerateur}/${stats.ponctualite_denominateur})`
              }
              libelle="terminées à temps (période)"
            />
            <Carte
              valeur={`${stats.etapes_cochees_periode}`}
              libelle={`étape(s) cochée(s) sur ${stats.periode_jours} j`}
            />
            <Carte valeur={`${stats.taches_en_retard}`} libelle="tâche(s) en retard" />
            <Carte
              valeur={`${stats.taches_terminees}/${stats.taches_total}`}
              libelle="tâches terminées (total)"
            />
            <Carte
              valeur={`${stats.etapes_terminees}/${stats.etapes_total}`}
              libelle="étapes cochées (total)"
            />
          </div>
          <p className="bilan-meta">
            Bilan n° {resultat!.id} ·{" "}
            {new Date(resultat!.date_generation).toLocaleString("fr-FR")} ·{" "}
            {resultat!.taches_analysees} tâche(s) analysée(s) ·{" "}
            {stats.taches_en_cours} en cours, {stats.taches_en_attente} en
            attente
          </p>
          {stats.taches_echeance_non_exploitable > 0 && (
            <p className="erreur" role="alert">
              {stats.taches_echeance_non_exploitable} échéance(s) sans fuseau
              horaire : exclues du calcul des retards et de la ponctualité.
              Corrige la ou les tâches concernées.
            </p>
          )}
        </section>
      )}

      {resultat && (
        <section className="bilan-rapport" aria-live="polite">
          <div className="bilan-contenu">{rendreRapport(resultat.rapport)}</div>
        </section>
      )}
    </div>
  );
}
