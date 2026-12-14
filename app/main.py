"""Rotas da API do cofre.

Orquestra as camadas de criptografia (cripto.py) e de banco (banco.py).
A chave derivada vive apenas dentro de cada requisição: não é guardada em
variáveis globais, cache, banco ou log.
"""
import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, Header, HTTPException, status

from app import banco, cripto
from app.modelos import (Criado, Mensagem, NovaSenha, NovoCofre, NovoSegredo,
                         SegredoAberto, SegredoResumo)

app = FastAPI(
    title="Cofre de Senhas",
    description="Cofre de credenciais protegido com AES-256-GCM e PBKDF2-HMAC-SHA256.",
)

ERRO_401 = {401: {"model": Mensagem, "description": "Senha-mestra incorreta"}}
ERRO_404 = {404: {"model": Mensagem, "description": "Cofre ou segredo inexistente"}}
ERRO_500 = {500: {"model": Mensagem, "description": "Registro adulterado"}}


# ------------------------------------------------------------- auxiliares

def _validar_id(valor: str, o_que: str) -> str:
    """Identificadores são UUID; qualquer outro formato é tratado como inexistente."""
    try:
        return str(uuid.UUID(valor))
    except ValueError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{o_que} não encontrado")


def _abrir_cofre(cofre_id: str, senha_mestra: str) -> bytes:
    """Busca o cofre, deriva a chave e confere o verificador.

    Devolve a chave somente se a senha-mestra estiver correta.
    404 se o cofre não existir; 401 se o verificador falhar.
    """
    cofre_id = _validar_id(cofre_id, "cofre")
    cofre = banco.buscar_cofre(cofre_id)
    if cofre is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "cofre não encontrado")

    chave = cripto.derivar_chave(
        senha_mestra, cripto.de_b64(cofre["kdf_sal"]), cofre["kdf_iteracoes"]
    )
    if not cripto.senha_mestra_correta(
        chave,
        cofre["verificador_nonce"],
        cofre["verificador_criptograma"],
        cofre["verificador_etiqueta"],
        cofre_id,
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "senha-mestra incorreta")
    return chave


def _buscar_segredo(cofre_id: str, segredo_id: str) -> dict:
    segredo_id = _validar_id(segredo_id, "segredo")
    segredo = banco.buscar_segredo(cofre_id, segredo_id)
    if segredo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "segredo não encontrado")
    return segredo


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat()


# ------------------------------------------------------------------ rotas

@app.post("/cofres", status_code=status.HTTP_201_CREATED, response_model=Criado,
          summary="Cria um cofre")
def criar_cofre(dados: NovoCofre):
    cofre_id = str(uuid.uuid4())
    sal = cripto.gerar_sal()
    chave = cripto.derivar_chave(dados.senha_mestra, sal, cripto.ITERACOES_PADRAO)
    v_nonce, v_cripto, v_etiqueta = cripto.criar_verificador(chave, cofre_id)

    banco.inserir_cofre({
        "id": cofre_id,
        "nome": dados.nome,
        "kdf_sal": cripto.para_b64(sal),
        "kdf_iteracoes": cripto.ITERACOES_PADRAO,
        "verificador_nonce": v_nonce,
        "verificador_criptograma": v_cripto,
        "verificador_etiqueta": v_etiqueta,
    })
    return {"id": cofre_id}


@app.post("/cofres/{cofre_id}/abrir", response_model=Mensagem,
          responses={**ERRO_401, **ERRO_404}, summary="Confere a senha-mestra")
def abrir_cofre(cofre_id: str, x_senha_mestra: str = Header(...)):
    _abrir_cofre(cofre_id, x_senha_mestra)
    return {"detail": "senha-mestra correta"}


@app.post("/cofres/{cofre_id}/segredos", status_code=status.HTTP_201_CREATED,
          response_model=Criado, responses={**ERRO_401, **ERRO_404},
          summary="Cifra e grava uma credencial")
def criar_segredo(cofre_id: str, dados: NovoSegredo,
                  x_senha_mestra: str = Header(...)):
    chave = _abrir_cofre(cofre_id, x_senha_mestra)
    cofre_id = str(uuid.UUID(cofre_id))
    segredo_id = str(uuid.uuid4())
    nonce, criptograma, etiqueta = cripto.cifrar(
        chave, dados.senha, cripto.montar_aad(cofre_id, segredo_id)
    )
    banco.inserir_segredo({
        "id": segredo_id,
        "cofre_id": cofre_id,
        "titulo": dados.titulo,
        "usuario": dados.usuario,
        "url": dados.url,
        "nonce": nonce,
        "criptograma": criptograma,
        "etiqueta": etiqueta,
    })
    return {"id": segredo_id}


@app.get("/cofres/{cofre_id}/segredos", response_model=list[SegredoResumo],
         responses={**ERRO_401, **ERRO_404},
         summary="Lista os metadados dos segredos (sem senhas)")
def listar_segredos(cofre_id: str, x_senha_mestra: str = Header(...)):
    _abrir_cofre(cofre_id, x_senha_mestra)
    return banco.listar_segredos(str(uuid.UUID(cofre_id)))


@app.get("/cofres/{cofre_id}/segredos/{segredo_id}", response_model=SegredoAberto,
         responses={**ERRO_401, **ERRO_404, **ERRO_500},
         summary="Decifra e devolve uma credencial")
def ler_segredo(cofre_id: str, segredo_id: str,
                x_senha_mestra: str = Header(...)):
    chave = _abrir_cofre(cofre_id, x_senha_mestra)
    cofre_id = str(uuid.UUID(cofre_id))
    segredo = _buscar_segredo(cofre_id, segredo_id)
    try:
        senha = cripto.decifrar(
            chave,
            segredo["nonce"],
            segredo["criptograma"],
            segredo["etiqueta"],
            cripto.montar_aad(cofre_id, segredo["id"]),
        )
    except ValueError:
        # A senha-mestra já foi aprovada pelo verificador: se a etiqueta do
        # segredo não confere, o registro foi alterado no banco.
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR,
                            "registro adulterado: etiqueta de autenticação inválida")
    return {
        "id": segredo["id"],
        "titulo": segredo["titulo"],
        "usuario": segredo["usuario"],
        "url": segredo["url"],
        "senha": senha,
    }


@app.put("/cofres/{cofre_id}/segredos/{segredo_id}", response_model=Mensagem,
         responses={**ERRO_401, **ERRO_404},
         summary="Substitui a senha (com novo nonce)")
def atualizar_segredo(cofre_id: str, segredo_id: str, dados: NovaSenha,
                      x_senha_mestra: str = Header(...)):
    chave = _abrir_cofre(cofre_id, x_senha_mestra)
    cofre_id = str(uuid.UUID(cofre_id))
    segredo = _buscar_segredo(cofre_id, segredo_id)
    # cripto.cifrar sorteia um nonce novo: o nonce antigo nunca é reaproveitado.
    nonce, criptograma, etiqueta = cripto.cifrar(
        chave, dados.senha, cripto.montar_aad(cofre_id, segredo["id"])
    )
    banco.atualizar_segredo(cofre_id, segredo["id"], {
        "nonce": nonce,
        "criptograma": criptograma,
        "etiqueta": etiqueta,
        "atualizado_em": _agora(),
    })
    return {"detail": "senha atualizada"}


@app.delete("/cofres/{cofre_id}/segredos/{segredo_id}", response_model=Mensagem,
            responses={**ERRO_401, **ERRO_404}, summary="Remove uma credencial")
def remover_segredo(cofre_id: str, segredo_id: str,
                    x_senha_mestra: str = Header(...)):
    _abrir_cofre(cofre_id, x_senha_mestra)
    cofre_id = str(uuid.UUID(cofre_id))
    segredo = _buscar_segredo(cofre_id, segredo_id)
    banco.remover_segredo(cofre_id, segredo["id"])
    return {"detail": "segredo removido"}
