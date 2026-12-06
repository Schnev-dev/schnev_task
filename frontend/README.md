# Schnev Task — Frontend

Frontend React + TypeScript + Vite de Schnev Task, l'application personnelle
de gestion de tâches avec checklist par tâche. Il consomme l'API FastAPI
du dépôt [schnev_task](https://github.com/Schnev-dev/schnev_task) et
l'utilise comme unique source de données (aucun stockage local).

## Démarrage

Prérequis : Node.js 18+ et npm.

```bash
cd frontend
npm install
```

Démarrez d'abord le backend (à la racine du dépôt, port 8000) :

```bash
uvicorn main:app --reload
```

Puis le frontend :

```bash
npm run dev
```

L'application est servie sur http://localhost:5173.

## Configuration du proxy et de l'API

L'adresse du backend est configurée par la variable `VITE_API_URL`
(fichier `.env`, voir `.env.example`) :

- En développement : `VITE_API_URL=/api`. Le proxy Vite (défini dans
  `vite.config.ts`) transmet toute requête `/api/...` vers
  `http://127.0.0.1:8000/...` en retirant le préfixe `/api`.
- En production (build servi ailleurs) : indiquez l'URL complète du
  backend, par exemple `VITE_API_URL=http://127.0.0.1:8000`.

```bash
cp .env.example .env
```

## Scripts

| Commande | Rôle |
| --- | --- |
| `npm run dev` | Serveur de développement avec proxy `/api` |
| `npm run build` | Vérification TypeScript puis build de production |
| `npm run preview` | Sert le build de production |
| `npm run lint` | ESLint |

## Architecture

- `src/types.ts` — types TypeScript alignés sur l'OpenAPI (champs en
  français : `titre`, `description`, `statut`, `date_echeance`,
  `terminee`, `etapes`, `progression`).
- `src/api/http.ts` — client HTTP (`fetch`), gestion des erreurs 404,
  422 et API indisponible.
- `src/api/taches.ts` — appels à l'API : tâches et étapes
  (`/taches`, `/taches/{id}`, `/taches/{id}/etapes/{etape_id}`),
  conversion des échéances en ISO 8601 avec fuseau horaire.
- `src/components/` — interface : tableau de bord (recherche + filtre
  statut), détail de tâche avec checklist et progression, formulaires
  et dialogues de confirmation.

## Parcours de vérification

Avec le backend démarré :

1. Créer une tâche depuis le bouton « + Nouvelle tâche »
   (titre + description de 10 à 200 caractères, statut, échéance).
2. Ouvrir la tâche, ajouter trois étapes à la checklist.
3. En cocher deux, puis recharger la page : la progression affichée
   est « 2 étapes terminées sur 3 », calculée par le backend.
