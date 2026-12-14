"""Roteiro de verificação (Etapa 6): executa os cinco testes obrigatórios.

Uso, com a API em execução em outro terminal (uvicorn app.main:app):

    python testes/roteiro_verificacao.py

O script conversa com a API por HTTP e com o Supabase pelo mesmo cliente que
um invasor com a chave pública usaria. Para cada teste grava a saída em
testes/evidencias/teste_N.txt e, ao final, escreve testes/resultados.md com o
que foi observado.

A senha-mestra e as senhas de teste são sorteadas a cada execução e nunca são
impressas nem gravadas em arquivo.
"""
import os
import secrets
import sys
from datetime import datetime
from pathlib import Path

PASTA = Path(__file__).resolve().parent
EVID = PASTA / "evidencias"
API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")


class Relatorio:
    """Acumula a saída de cada teste e grava as evidências."""

    def __init__(self):
        self.testes = []
        self.linhas = []

    def log(self, texto=""):
        print(texto)
        self.linhas.append(texto)

    def fechar(self, numero, titulo, esperado, aprovado, observado):
        self.testes.append((numero, titulo, esperado, aprovado, observado))
        EVID.mkdir(exist_ok=True)
        cabecalho = [f"Teste {numero}: {titulo}",
                     f"Executado em {datetime.now():%d/%m/%Y %H:%M:%S}", ""]
        (EVID / f"teste_{numero}.txt").write_text(
            "\n".join(cabecalho + self.linhas) + "\n", encoding="utf-8")
        self.linhas = []


def tabela(registros, colunas):
    """Formata registros como tabela de texto, no estilo de um cliente SQL."""
    larg = {c: max(len(c), *(len(str(r.get(c))) for r in registros)) for c in colunas}
    linha = " | ".join(c.ljust(larg[c]) for c in colunas)
    sep = "-+-".join("-" * larg[c] for c in colunas)
    corpo = [" | ".join(str(r.get(c)).ljust(larg[c]) for c in colunas) for r in registros]
    return "\n".join([linha, sep, *corpo])


def executar(api, db):
    """api: cliente HTTP (httpx.Client); db: cliente Supabase."""
    rel = Relatorio()
    senha_mestra = secrets.token_urlsafe(18)          # nunca exibida
    cab = {"X-Senha-Mestra": senha_mestra}
    cab_errado = {"X-Senha-Mestra": senha_mestra + "-errada"}

    def novo_segredo(cofre_id, titulo, senha):
        r = api.post(f"/cofres/{cofre_id}/segredos", headers=cab,
                     json={"titulo": titulo, "usuario": "roteiro", "url": "https://exemplo.local", "senha": senha})
        assert r.status_code == 201, r.text
        return r.json()["id"]

    # ------------------------------------------------------------ preparação
    print("Preparação: criando um cofre novo para o roteiro\n")
    r = api.post("/cofres", json={"nome": f"cofre-roteiro-{datetime.now():%Y%m%d-%H%M%S}",
                                  "senha_mestra": senha_mestra})
    assert r.status_code == 201, f"falha ao criar cofre: {r.status_code} {r.text}"
    cofre_id = r.json()["id"]
    r = api.post(f"/cofres/{cofre_id}/abrir", headers=cab)
    assert r.status_code == 200, r.text
    print(f"Cofre criado: {cofre_id} (POST /cofres -> 201, POST /abrir -> 200)\n")

    # -------------------------------------------------------------- teste 1
    rel.log("=== Teste 1: nonces distintos ===")
    senha_igual = secrets.token_urlsafe(12)
    id_a = novo_segredo(cofre_id, "Teste 1 - registro A", senha_igual)
    id_b = novo_segredo(cofre_id, "Teste 1 - registro B", senha_igual)
    rel.log("Mesma senha cadastrada duas vezes, com títulos diferentes.")
    regs = db.table("segredos").select("id, titulo, nonce, criptograma") \
        .eq("cofre_id", cofre_id).order("criado_em").execute().data
    regs = [x for x in regs if x["id"] in (id_a, id_b)]
    rel.log("\nConsulta à tabela segredos no Supabase:")
    rel.log(tabela(regs, ["titulo", "nonce", "criptograma"]))
    nonce_dif = regs[0]["nonce"] != regs[1]["nonce"]
    cripto_dif = regs[0]["criptograma"] != regs[1]["criptograma"]
    lidas = [api.get(f"/cofres/{cofre_id}/segredos/{i}", headers=cab).json()["senha"] for i in (id_a, id_b)]
    rel.log(f"\nNonces diferentes: {nonce_dif}")
    rel.log(f"Criptogramas diferentes: {cripto_dif}")
    rel.log(f"As duas leituras pela API devolvem a mesma senha cadastrada: {lidas[0] == lidas[1] == senha_igual}")
    ok1 = nonce_dif and cripto_dif and lidas[0] == lidas[1] == senha_igual
    rel.fechar(1, "Nonces distintos",
               "nonce e criptograma diferentes nos dois registros, com a mesma senha protegida",
               ok1, "nonce e criptograma diferentes nos dois registros; as duas leituras devolvem a mesma senha"
               if ok1 else "ver evidência")
    rel.log()

    # -------------------------------------------------------------- teste 2
    rel.log("=== Teste 2: senha-mestra incorreta ===")
    r = api.get(f"/cofres/{cofre_id}/segredos/{id_a}", headers=cab_errado)
    rel.log(f"GET /cofres/{cofre_id}/segredos/{id_a}")
    rel.log("Cabeçalho X-Senha-Mestra: (senha incorreta)")
    rel.log(f"Status: {r.status_code}")
    rel.log(f"Corpo:  {r.text}")
    sem_conteudo = "senha" not in r.json() and senha_igual not in r.text
    rel.log(f"Corpo sem conteúdo do segredo: {sem_conteudo}")
    ok2 = r.status_code == 401 and sem_conteudo
    rel.fechar(2, "Senha-mestra incorreta", "resposta 401, sem conteúdo do segredo",
               ok2, f"status {r.status_code}, corpo {r.text}")
    rel.log()

    # -------------------------------------------------------------- teste 3
    rel.log("=== Teste 3: o que o invasor enxerga ===")
    rel.log("Equivalente a: select titulo, usuario, nonce, criptograma, etiqueta from public.segredos;")
    rel.log("(consulta feita com a chave pública do projeto, a mesma que um invasor teria)\n")
    todos = db.table("segredos").select("titulo, usuario, nonce, criptograma, etiqueta") \
        .eq("cofre_id", cofre_id).execute().data
    rel.log(tabela(todos, ["titulo", "usuario", "nonce", "criptograma", "etiqueta"]))
    vazou = any(senha_igual in str(v) for reg in todos for v in reg.values())
    rel.log(f"\nAlguma senha em texto claro no resultado: {vazou}")
    cofre_reg = db.table("cofres").select("*").eq("id", cofre_id).execute().data[0]
    rel.log(f"Colunas guardadas na tabela cofres: {', '.join(cofre_reg)}")
    rel.log("Nenhuma coluna guarda a senha-mestra ou a chave derivada.")
    ok3 = not vazou and senha_mestra not in str(cofre_reg)
    rel.fechar(3, "O que o invasor enxerga", "nenhuma senha legível, apenas Base64",
               ok3, "somente títulos, usuário e cadeias Base64; nenhuma senha legível" if ok3 else "ver evidência")
    rel.log()

    # -------------------------------------------------------------- teste 4
    rel.log("=== Teste 4: registro adulterado ===")
    id_c = novo_segredo(cofre_id, "Teste 4 - registro adulterado", secrets.token_urlsafe(12))
    r = api.get(f"/cofres/{cofre_id}/segredos/{id_c}", headers=cab)
    rel.log(f"Leitura antes da adulteração: status {r.status_code}")
    original = db.table("segredos").select("criptograma").eq("id", id_c).execute().data[0]["criptograma"]
    primeiro = "Y" if original[0] == "X" else "X"
    adulterado = primeiro + original[1:]
    db.table("segredos").update({"criptograma": adulterado}).eq("id", id_c).execute()
    rel.log("Equivalente a: update public.segredos set criptograma = 'X' || substring(criptograma from 2)")
    rel.log(f"               where id = '{id_c}';")
    rel.log(f"criptograma antes : {original}")
    rel.log(f"criptograma depois: {adulterado}")
    r = api.get(f"/cofres/{cofre_id}/segredos/{id_c}", headers=cab)
    rel.log("\nLeitura pela API com a senha-mestra correta:")
    rel.log(f"Status: {r.status_code}")
    rel.log(f"Corpo:  {r.text}")
    ok4 = r.status_code == 500 and "senha" not in r.json()
    rel.fechar(4, "Registro adulterado", "resposta 500, sem texto claro",
               ok4, f"status {r.status_code}, corpo {r.text}")
    rel.log()

    # -------------------------------------------------------------- teste 5
    rel.log("=== Teste 5: troca de criptogramas entre registros ===")
    id_orig = novo_segredo(cofre_id, "Teste 5 - origem", secrets.token_urlsafe(12))
    id_dest = novo_segredo(cofre_id, "Teste 5 - destino", secrets.token_urlsafe(12))
    origem = db.table("segredos").select("nonce, criptograma, etiqueta").eq("id", id_orig).execute().data[0]
    db.table("segredos").update(origem).eq("id", id_dest).execute()
    rel.log(f"nonce, criptograma e etiqueta do segredo {id_orig}")
    rel.log(f"copiados para o segredo                  {id_dest}")
    r_o = api.get(f"/cofres/{cofre_id}/segredos/{id_orig}", headers=cab)
    r_d = api.get(f"/cofres/{cofre_id}/segredos/{id_dest}", headers=cab)
    rel.log(f"\nLeitura do segredo de origem : status {r_o.status_code}")
    rel.log(f"Leitura do segredo de destino: status {r_d.status_code}")
    rel.log(f"Corpo (destino): {r_d.text}")
    rel.log(f"AAD usado na cifragem (origem): {cofre_id}|{id_orig}")
    rel.log(f"AAD usado na leitura (destino): {cofre_id}|{id_dest}")
    rel.log("Como os AAD são diferentes, a etiqueta não confere e a leitura é recusada.")
    ok5 = r_o.status_code == 200 and r_d.status_code == 500 and "senha" not in r_d.json()
    rel.fechar(5, "Troca de criptogramas entre registros", "leitura do destino recusada",
               ok5, f"origem {r_o.status_code}; destino {r_d.status_code}, corpo {r_d.text}")

    # ------------------------------------------------- verificações extras
    print("\n=== Verificações adicionais ===")
    lista = api.get(f"/cofres/{cofre_id}/segredos", headers=cab)
    campos = set().union(*(x.keys() for x in lista.json()))
    print(f"GET /segredos -> {lista.status_code}; campos devolvidos: {sorted(campos)}")
    extra_ok = not campos & {"nonce", "criptograma", "etiqueta", "senha"}
    antes = db.table("segredos").select("nonce").eq("id", id_a).execute().data[0]["nonce"]
    r = api.put(f"/cofres/{cofre_id}/segredos/{id_a}", headers=cab, json={"senha": secrets.token_urlsafe(12)})
    depois = db.table("segredos").select("nonce").eq("id", id_a).execute().data[0]["nonce"]
    print(f"PUT -> {r.status_code}; nonce trocado na atualização: {antes != depois}")
    extra_ok &= r.status_code == 200 and antes != depois
    r404 = api.get(f"/cofres/{cofre_id}/segredos/00000000-0000-0000-0000-000000000000", headers=cab)
    print(f"GET segredo inexistente -> {r404.status_code}")
    r = api.delete(f"/cofres/{cofre_id}/segredos/{id_b}", headers=cab)
    print(f"DELETE -> {r.status_code}")
    extra_ok &= r404.status_code == 404 and r.status_code == 200

    escrever_resultados(rel.testes, cofre_id)
    aprovados = sum(t[3] for t in rel.testes)
    print(f"\nResultado: {aprovados} de {len(rel.testes)} testes aprovados; verificações adicionais: {'OK' if extra_ok else 'FALHA'}")
    print(f"Evidências em {EVID} e resumo em {PASTA / 'resultados.md'}")
    return aprovados == len(rel.testes) and extra_ok


def escrever_resultados(testes, cofre_id):
    linhas = [
        "# Resultados do roteiro de verificação",
        "",
        f"Execução: {datetime.now():%d/%m/%Y %H:%M}  ",
        f"Cofre usado no roteiro: `{cofre_id}`  ",
        "Script: `testes/roteiro_verificacao.py` (saídas completas em `testes/evidencias/`)",
        "",
        "| Teste | Esperado | Observado | Resultado |",
        "|---|---|---|---|",
    ]
    for n, titulo, esperado, ok, observado in testes:
        obs = observado.replace("|", "\\|")
        linhas.append(f"| {n}. {titulo} | {esperado} | {obs} | {'Aprovado' if ok else 'Reprovado'} |")
    linhas.append("")
    (PASTA / "resultados.md").write_text("\n".join(linhas), encoding="utf-8")


if __name__ == "__main__":
    import httpx
    sys.path.insert(0, str(PASTA.parent))
    from app.banco import supabase          # mesmo .env da API

    with httpx.Client(base_url=API_URL, timeout=60) as api:
        try:
            api.get("/docs")
        except httpx.ConnectError:
            sys.exit(f"A API não está respondendo em {API_URL}. Inicie com: uvicorn app.main:app")
        sys.exit(0 if executar(api, supabase) else 1)
