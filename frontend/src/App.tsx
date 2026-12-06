import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Tache, TacheDetail, TacheInput } from "./types";
import { creerTache, listerTaches, modifierTache } from "./api/taches";
import { messageErreur } from "./api/http";
import { TaskList } from "./components/TaskList";
import { TaskDetail } from "./components/TaskDetail";
import { TaskForm } from "./components/TaskForm";
import { BilanPanel } from "./components/BilanPanel";

export default function App() {
  const queryClient = useQueryClient();
  const [selectionId, setSelectionId] = useState<number | null>(null);
  const [vueDetail, setVueDetail] = useState(false);
  const [vueBilan, setVueBilan] = useState(false);
  const [formulaire, setFormulaire] = useState<
    | { mode: "creation" }
    | { mode: "modification"; tache: Tache | TacheDetail }
    | null
  >(null);

  const taches = useQuery({
    queryKey: ["taches"],
    queryFn: listerTaches,
    retry: false,
  });

  const enregistrer = useMutation({
    mutationFn: ({ id, input }: { id: number | null; input: TacheInput }) =>
      id === null ? creerTache(input) : modifierTache(id, input),
    onSuccess: (tache) => {
      setFormulaire(null);
      queryClient.invalidateQueries({ queryKey: ["taches"] });
      if (formulaire?.mode === "modification") {
        queryClient.invalidateQueries({ queryKey: ["tache", tache.id] });
      }
    },
  });

  function selectionner(id: number) {
    setSelectionId(id);
    setVueBilan(false);
    setVueDetail(true);
  }

  function voirBilan() {
    setVueBilan(true);
    setVueDetail(true);
  }

  function supprimee() {
    setSelectionId(null);
    setVueDetail(false);
  }

  return (
    <div className={`application${vueDetail ? " vue-detail" : ""}`}>
      <aside className="panneau-liste" aria-label="Tableau de bord">
        {taches.isPending && <p className="chargement">Chargement des tâches…</p>}
        {taches.isError && (
          <>
            <p className="erreur" role="alert">
              {messageErreur(taches.error)}
            </p>
            <button
              type="button"
              className="bouton-secondaire"
              onClick={() => taches.refetch()}
            >
              Réessayer
            </button>
          </>
        )}
        {taches.data && (
          <TaskList
            taches={taches.data}
            occupees={new Set()}
            selectionId={selectionId}
            onSelect={selectionner}
            onCreer={() => setFormulaire({ mode: "creation" })}
            onBilan={voirBilan}
          />
        )}
      </aside>

      <main className="panneau-detail" aria-label="Détail de la tâche">
        {vueBilan ? (
          <BilanPanel onRetour={() => { setVueBilan(false); setVueDetail(false); }} />
        ) : selectionId === null ? (
          <div className="detail detail-vide">
            <p className="vide">
              Sélectionnez une tâche pour voir son détail, ou créez-en une nouvelle.
            </p>
          </div>
        ) : (
          <TaskDetail
            key={selectionId}
            tacheId={selectionId}
            onModifier={(t) => setFormulaire({ mode: "modification", tache: t })}
            onSupprimee={supprimee}
            onRetour={() => setVueDetail(false)}
          />
        )}
      </main>

      {formulaire && (
        <TaskForm
          tache={formulaire.mode === "modification" ? formulaire.tache : null}
          occupee={enregistrer.isPending}
          erreur={enregistrer.isError ? messageErreur(enregistrer.error) : null}
          onValider={(input) =>
            enregistrer.mutate({
              id: formulaire.mode === "modification" ? formulaire.tache.id : null,
              input,
            })
          }
          onAnnuler={() => setFormulaire(null)}
        />
      )}
    </div>
  );
}
