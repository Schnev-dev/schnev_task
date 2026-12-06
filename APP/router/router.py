import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from APP.database.database import (
    EtapeIntrouvable,
    TacheIntrouvable,
    connecter,
    creer_etape,
    creer_tache,
    lire_etape,
    lire_tache,
    lister_etapes,
    lister_taches,
    lire_detail_tache,
    modifier_etape,
    modifier_tache,
    supprimer_etape,
    supprimer_tache,
)
from APP.schema.model import (
    EtapeCreate,
    EtapeRead,
    EtapeUpdate,
    TacheCreate,
    TacheDetailRead,
    TacheRead,
    TacheUpdate,
)

router = APIRouter(prefix="/taches", tags=["taches"])


def get_conn():
    conn = connecter()
    try:
        yield conn
    finally:
        conn.close()


Conn = Annotated[sqlite3.Connection, Depends(get_conn)]


@router.get("", response_model=list[TacheRead])
def lister(conn: Conn):
    return lister_taches(conn)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=TacheRead)
def creer(tache: TacheCreate, conn: Conn):
    return creer_tache(conn, tache)


@router.get("/{tache_id}", response_model=TacheDetailRead)
def lire(tache_id: int, conn: Conn):
    try:
        return lire_detail_tache(conn, tache_id)
    except TacheIntrouvable:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tache introuvable"
        )


@router.patch("/{tache_id}", response_model=TacheRead)
def modifier(tache_id: int, maj: TacheUpdate, conn: Conn):
    try:
        return modifier_tache(conn, tache_id, maj)
    except TacheIntrouvable:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tache introuvable"
        )


@router.delete("/{tache_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer(tache_id: int, conn: Conn):
    try:
        supprimer_tache(conn, tache_id)
    except TacheIntrouvable:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tache introuvable"
        )


@router.get("/{tache_id}/etapes", response_model=list[EtapeRead])
def lister_etapes_tache(tache_id: int, conn: Conn):
    try:
        return lister_etapes(conn, tache_id)
    except TacheIntrouvable:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tache introuvable"
        )


@router.post(
    "/{tache_id}/etapes",
    status_code=status.HTTP_201_CREATED,
    response_model=EtapeRead,
)
def creer_etape_tache(tache_id: int, etape: EtapeCreate, conn: Conn):
    try:
        return creer_etape(conn, tache_id, etape.titre, etape.position, etape.terminee)
    except TacheIntrouvable:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tache introuvable"
        )


@router.get("/{tache_id}/etapes/{etape_id}", response_model=EtapeRead)
def lire_etape_tache(tache_id: int, etape_id: int, conn: Conn):
    try:
        return lire_etape(conn, tache_id, etape_id)
    except EtapeIntrouvable:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Etape introuvable"
        )


@router.patch("/{tache_id}/etapes/{etape_id}", response_model=EtapeRead)
def modifier_etape_tache(tache_id: int, etape_id: int, maj: EtapeUpdate, conn: Conn):
    try:
        return modifier_etape(conn, tache_id, etape_id, **maj.champs_envoyes())
    except EtapeIntrouvable:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Etape introuvable"
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )


@router.delete("/{tache_id}/etapes/{etape_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_etape_tache(tache_id: int, etape_id: int, conn: Conn):
    try:
        supprimer_etape(conn, tache_id, etape_id)
    except EtapeIntrouvable:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Etape introuvable"
        )
