from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class StatutTache(StrEnum):
    en_attente = "en_attente"
    en_cours = "en_cours"
    terminee = "terminee"


class TacheCreate(BaseModel):
    titre: str = Field(..., min_length=1, description="Le titre de la tache")
    description: str = Field(
        ...,
        min_length=10,
        max_length=200,
        description="La description de la tache",
    )
    statut: StatutTache = StatutTache.en_attente
    date_echeance: datetime | None = None

    @field_validator("date_echeance")
    @classmethod
    def exiger_fuseau(cls, valeur: datetime | None) -> datetime | None:
        if valeur is not None and valeur.tzinfo is None:
            raise ValueError("date_echeance doit inclure un fuseau horaire")
        return valeur


class TacheUpdate(BaseModel):
    """Mise à jour partielle : seuls les champs envoyés sont appliqués."""

    titre: str | None = Field(default=None, min_length=1, description="Le titre de la tache")
    description: str | None = Field(
        default=None,
        min_length=10,
        max_length=200,
        description="La description de la tache",
    )
    statut: StatutTache | None = None
    date_echeance: datetime | None = None

    @field_validator("date_echeance")
    @classmethod
    def exiger_fuseau(cls, valeur: datetime | None) -> datetime | None:
        if valeur is not None and valeur.tzinfo is None:
            raise ValueError("date_echeance doit inclure un fuseau horaire")
        return valeur

    @model_validator(mode="after")
    def refuser_null_obligatoires(self) -> "TacheUpdate":
        for nom in ("titre", "description", "statut"):
            if nom in self.model_fields_set and getattr(self, nom) is None:
                raise ValueError(f"{nom} ne peut pas être null")
        return self

    def champs_envoyes(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class EtapeCreate(BaseModel):
    titre: str = Field(..., min_length=1, description="Le titre de l'etape")
    position: int = Field(..., ge=0, description="La position de l'etape")
    terminee: bool = False


class EtapeUpdate(BaseModel):
    """Mise à jour partielle : seuls les champs envoyés sont appliqués."""

    titre: str | None = Field(default=None, min_length=1, description="Le titre de l'etape")
    position: int | None = Field(default=None, ge=0, description="La position de l'etape")
    terminee: bool | None = None

    @model_validator(mode="after")
    def refuser_null_obligatoires(self) -> "EtapeUpdate":
        for nom in ("titre", "position", "terminee"):
            if nom in self.model_fields_set and getattr(self, nom) is None:
                raise ValueError(f"{nom} ne peut pas être null")
        return self

    def champs_envoyes(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class EtapeRead(BaseModel):
    id: int
    tache_id: int
    titre: str
    position: int
    terminee: bool
    date_terminee: datetime | None = None


class TacheRead(BaseModel):
    id: int
    titre: str
    description: str
    statut: StatutTache
    date_creation: datetime
    date_modification: datetime
    date_echeance: datetime | None = None
    date_fin: datetime | None = None


class ProgressionRead(BaseModel):
    terminees: int
    total: int


class TacheDetailRead(TacheRead):
    etapes: list[EtapeRead]
    progression: ProgressionRead
