"""Camada de acesso ao banco (Supabase/PostgreSQL).

Apenas lê e grava registros. Não conhece criptografia: recebe e devolve
dicionários com os campos já codificados em Base64.
"""
import os

from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv()          # lê o arquivo .env

supabase: Client = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_KEY"],
)

# Colunas devolvidas na listagem: somente metadados, nunca nonce/criptograma/etiqueta.
COLUNAS_LISTAGEM = "id, titulo, usuario, url, criado_em, atualizado_em"


def _primeiro(resposta):
    return resposta.data[0] if resposta.data else None


# ------------------------------------------------------------------- cofres

def inserir_cofre(cofre: dict) -> None:
    supabase.table("cofres").insert(cofre).execute()


def buscar_cofre(cofre_id: str) -> dict | None:
    resposta = supabase.table("cofres").select("*").eq("id", cofre_id).execute()
    return _primeiro(resposta)


# ----------------------------------------------------------------- segredos

def inserir_segredo(segredo: dict) -> None:
    supabase.table("segredos").insert(segredo).execute()


def listar_segredos(cofre_id: str) -> list[dict]:
    resposta = (
        supabase.table("segredos")
        .select(COLUNAS_LISTAGEM)
        .eq("cofre_id", cofre_id)
        .order("criado_em")
        .execute()
    )
    return resposta.data


def buscar_segredo(cofre_id: str, segredo_id: str) -> dict | None:
    resposta = (
        supabase.table("segredos")
        .select("*")
        .eq("id", segredo_id)
        .eq("cofre_id", cofre_id)          # o segredo precisa pertencer ao cofre
        .execute()
    )
    return _primeiro(resposta)


def atualizar_segredo(cofre_id: str, segredo_id: str, campos: dict) -> None:
    (
        supabase.table("segredos")
        .update(campos)
        .eq("id", segredo_id)
        .eq("cofre_id", cofre_id)
        .execute()
    )


def remover_segredo(cofre_id: str, segredo_id: str) -> None:
    (
        supabase.table("segredos")
        .delete()
        .eq("id", segredo_id)
        .eq("cofre_id", cofre_id)
        .execute()
    )
