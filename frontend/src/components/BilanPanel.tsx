import { useMutation } from "@tanstack/react-query";
import { demanderBilan, type Bilan } from "../api/taches";
import { messageErreur } from "../api/http";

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

export function BilanPanel({ onRetour }: { onRetour: () => void }) {
  const bilan = useMutation({ mutationFn: demanderBilan });

  const resultat: Bilan | undefined = bilan.data;

  return (
    <div className="detail bilan">
      <button type="button" className="retour" onClick={onRetour}>
        ← Retour
      </button>
      <header className="detail-entete">
        <div>
          <h2>Bilan de performance</h2>
          <p className="progression-texte">
            Analyse de tes tâches par OpenCode : avancement, score et conseils.
          </p>
        </div>
        <div className="detail-actions">
          <button
            type="button"
            className="bouton-principal"
            onClick={() => bilan.mutate()}
            disabled={bilan.isPending}
          >
            {bilan.isPending ? "Analyse en cours…" : "Générer le bilan"}
          </button>
        </div>
      </header>

      {bilan.isPending && (
        <p className="chargement">
          OpenCode analyse tes tâches… Cela peut prendre jusqu'à une minute.
        </p>
      )}

      {bilan.isError && (
        <p className="erreur" role="alert">
          {messageErreur(bilan.error)}
        </p>
      )}

      {resultat && (
        <section className="bilan-rapport" aria-live="polite">
          <p className="bilan-meta">
            Généré le{" "}
            {new Date(resultat.date_generation).toLocaleString("fr-FR")} ·{" "}
            {resultat.taches_analysees} tâche(s) analysée(s)
          </p>
          <div className="bilan-contenu">{rendreRapport(resultat.rapport)}</div>
        </section>
      )}
    </div>
  );
}
