"""Formato dos dados que entram e saem da API (validados pelo Pydantic)."""
from pydantic import BaseModel, Field


# ------------------------------------------------------------------ entrada

class NovoCofre(BaseModel):
    nome: str = Field(min_length=1)
    senha_mestra: str = Field(min_length=1)


class NovoSegredo(BaseModel):
    titulo: str = Field(min_length=1)
    usuario: str | None = None
    url: str | None = None
    senha: str = Field(min_length=1)


class NovaSenha(BaseModel):
    senha: str = Field(min_length=1)


# ------------------------------------------------------------------- saída

class Criado(BaseModel):
    id: str


class Mensagem(BaseModel):
    detail: str


class SegredoResumo(BaseModel):
    id: str
    titulo: str
    usuario: str | None = None
    url: str | None = None
    criado_em: str
    atualizado_em: str


class SegredoAberto(BaseModel):
    id: str
    titulo: str
    usuario: str | None = None
    url: str | None = None
    senha: str
