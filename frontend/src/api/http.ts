export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

export function messageErreur(erreur: unknown): string {
  if (erreur instanceof ApiError) {
    if (erreur.status === 404) return "Ressource introuvable.";
    if (erreur.status === 422) return "Données invalides : vérifiez les champs du formulaire.";
    return erreur.message;
  }
  return "Impossible de joindre l'API. Vérifiez que le backend est démarré.";
}

export async function requete<T>(chemin: string, init?: RequestInit): Promise<T> {
  let reponse: Response;
  try {
    reponse = await fetch(chemin, {
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
      ...init,
    });
  } catch {
    throw new ApiError(0, "API indisponible");
  }

  if (reponse.status === 204) {
    return undefined as T;
  }

  const corps = await reponse.text();
  let donnees: unknown = null;
  if (corps) {
    try {
      donnees = JSON.parse(corps);
    } catch {
      donnees = null;
    }
  }

  if (!reponse.ok) {
    let detail = reponse.statusText;
    if (donnees && typeof donnees === "object" && "detail" in donnees) {
      const d = (donnees as Record<string, unknown>).detail;
      if (typeof d === "string") detail = d;
      else if (Array.isArray(d)) {
        detail = d
          .map((e) => {
            if (e && typeof e === "object" && "msg" in e) {
              const chemin_ = (e as Record<string, unknown>).loc;
              return `${JSON.stringify(chemin_ ?? [])} : ${(e as Record<string, unknown>).msg}`;
            }
            return JSON.stringify(e);
          })
          .join(" ; ");
      }
    }
    throw new ApiError(reponse.status, detail || `Erreur ${reponse.status}`);
  }

  return donnees as T;
}
