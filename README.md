# Cofre de Senhas Corporativo

API que guarda credenciais em um banco PostgreSQL (Supabase) de forma que, mesmo
com uma cópia integral do banco, nenhuma senha pode ser lida sem a senha-mestra
do cofre. As senhas são cifradas com **AES-256-GCM**, e a chave vem da senha-mestra
por **PBKDF2-HMAC-SHA256**.

Projeto de laboratório da disciplina Criptografia Aplicada (PUC Goiás, Módulo 3:
Criptografia Simétrica).

## Identificação

| | |
|---|---|
| Integrante | Kayky Momoli |
| Entrega | individual |
| Atividade | 03: Cofre Digital com AES |

## Estrutura

```
cofre-aes/
├── app/
│   ├── __init__.py
│   ├── main.py        rotas, códigos de resposta e orquestração
│   ├── cripto.py      PBKDF2, AES-GCM e verificador (não conhece HTTP nem banco)
│   ├── banco.py       leitura e escrita no Supabase (não conhece criptografia)
│   └── modelos.py     formato dos dados de entrada e saída (Pydantic)
├── sql/
│   └── esquema.sql    tabelas e políticas de acesso
├── testes/
│   ├── roteiro_verificacao.py   executa os cinco testes obrigatórios
│   ├── resultados.md            resultado observado em cada teste
│   └── evidencias/              saídas completas e capturas de tela
├── .env.exemplo
├── .gitignore
├── requirements.txt
└── README.md
```

## Instalação e execução

Requisitos: **Python 3.11 ou superior** (as versões atuais do FastAPI e do cliente
do Supabase listadas em `requirements.txt` não aceitam mais o 3.10) e uma conta no
[Supabase](https://supabase.com).

1. Clone o repositório e crie o ambiente virtual:

   ```bash
   git clone https://github.com/kaykymomoli/cofre-aes.git
   cd cofre-aes
   python -m venv .venv
   ```

2. Ative o ambiente (`.venv\Scripts\Activate.ps1` no PowerShell,
   `.venv\Scripts\activate.bat` no Prompt de Comando ou
   `source .venv/bin/activate` no Linux e no macOS) e instale as dependências:

   ```bash
   pip install -r requirements.txt
   ```

3. No Supabase, crie um projeto, abra o **SQL Editor** e execute o conteúdo de
   `sql/esquema.sql`. O script cria as tabelas `cofres` e `segredos` e as
   políticas de acesso.

4. Copie `.env.exemplo` para `.env` e preencha com a URL do projeto e a chave
   pública (`anon`/`publishable`), encontradas em *Project Settings > API Keys*.
   O `.env` está no `.gitignore` e nunca deve ser enviado ao repositório.

5. Inicie a API:

   ```bash
   uvicorn app.main:app --reload
   ```

   A documentação interativa fica em <http://127.0.0.1:8000/docs>, onde todas as
   rotas podem ser testadas pelo botão *Try it out*.

## Rotas

Com exceção da criação do cofre, todas as rotas exigem a senha-mestra no
cabeçalho `X-Senha-Mestra`. O cabeçalho evita que a senha apareça em URLs, no
histórico do navegador e nos registros de acesso do servidor.

| Método e rota | Comportamento | Respostas |
|---|---|---|
| `POST /cofres` | Cria o cofre: sorteia o sal, deriva a chave, cria o verificador e grava | 201, 422 |
| `POST /cofres/{id}/abrir` | Confere a senha-mestra contra o verificador | 200, 401, 404 |
| `POST /cofres/{id}/segredos` | Cifra e grava uma credencial | 201, 401, 404, 422 |
| `GET /cofres/{id}/segredos` | Lista os metadados dos segredos, sem senhas | 200, 401, 404 |
| `GET /cofres/{id}/segredos/{sid}` | Decifra e devolve a credencial | 200, 401, 404, 500 |
| `PUT /cofres/{id}/segredos/{sid}` | Substitui a senha, sempre com nonce novo | 200, 401, 404, 422 |
| `DELETE /cofres/{id}/segredos/{sid}` | Remove a credencial | 200, 401, 404 |

Significado dos códigos de erro: **401** senha-mestra incorreta (o verificador não
abriu); **404** cofre ou segredo inexistente; **422** requisição fora do formato
(gerado pelo FastAPI, inclusive quando falta o cabeçalho); **500** o verificador
abriu, mas a etiqueta do segredo não confere, ou seja, o registro foi alterado no
banco.

### Exemplos

Criar um cofre:

```http
POST /cofres
Content-Type: application/json

{"nome": "equipe-sustentacao", "senha_mestra": "<senha-mestra>"}
```

```http
HTTP/1.1 201 Created

{"id": "3f2b8c10-9e44-4d0b-8a71-6c5d2e0f4a19"}
```

Guardar uma credencial:

```http
POST /cofres/3f2b8c10-9e44-4d0b-8a71-6c5d2e0f4a19/segredos
X-Senha-Mestra: <senha-mestra>
Content-Type: application/json

{"titulo": "Banco de produção", "usuario": "admin", "url": "db.interno", "senha": "<senha>"}
```

```http
HTTP/1.1 201 Created

{"id": "b1d7e2a4-05c8-4f39-9b62-77ae3c1d80f5"}
```

Ler a credencial:

```http
GET /cofres/3f2b8c10-9e44-4d0b-8a71-6c5d2e0f4a19/segredos/b1d7e2a4-05c8-4f39-9b62-77ae3c1d80f5
X-Senha-Mestra: <senha-mestra>
```

```http
HTTP/1.1 200 OK

{"id": "b1d7e2a4-...", "titulo": "Banco de produção", "usuario": "admin", "url": "db.interno", "senha": "<senha>"}
```

Mesma leitura com a senha-mestra errada:

```http
HTTP/1.1 401 Unauthorized

{"detail": "senha-mestra incorreta"}
```

Listar (somente metadados):

```http
GET /cofres/3f2b8c10-9e44-4d0b-8a71-6c5d2e0f4a19/segredos
X-Senha-Mestra: <senha-mestra>
```

```http
HTTP/1.1 200 OK

[{"id": "b1d7e2a4-...", "titulo": "Banco de produção", "usuario": "admin", "url": "db.interno",
  "criado_em": "2026-09-14T13:02:11.482+00:00", "atualizado_em": "2026-09-14T13:02:11.482+00:00"}]
```

## Parâmetros criptográficos

| Elemento | Escolha | Justificativa |
|---|---|---|
| Cifra | AES-256 em modo GCM (PyCryptodome) | Cifragem autenticada: além de esconder a senha, a etiqueta detecta qualquer alteração do registro. Os modos ECB e CBC não são usados. |
| Chave | 32 bytes derivados da senha-mestra | Tamanho exigido pelo AES-256. A chave nunca é gravada: é recalculada a cada requisição e descartada ao final dela. |
| Derivação | PBKDF2 com HMAC-SHA-256 (`hmac_hash_module=SHA256`) | Função padronizada (NIST SP 800-132). O hash é informado explicitamente porque a biblioteca usaria SHA-1 por padrão. |
| Iterações | 210 000, gravadas em cada cofre | Torna cada tentativa de senha deliberadamente lenta para um atacante. Guardar o valor permite elevar o padrão no futuro sem impedir a abertura de cofres antigos. |
| Sal | 16 bytes aleatórios por cofre, em claro | Faz com que a mesma senha-mestra gere chaves diferentes em cofres diferentes e impede tabelas pré-calculadas. |
| Nonce | 12 bytes de `get_random_bytes`, sorteado em toda cifragem, inclusive no `PUT` | Repetir um nonce com a mesma chave no GCM expõe as mensagens e compromete a etiqueta. |
| Etiqueta | 16 bytes | Tamanho padrão do GCM. É verificada antes de qualquer texto ser devolvido. |
| AAD | `"{cofre_id}\|{segredo_id}"` nos segredos; `cofre_id` no verificador | Amarra cada criptograma ao seu registro: copiar o criptograma de um segredo para outro faz a etiqueta falhar. A mesma função (`montar_aad`) monta o AAD na cifragem e na decifragem. |
| Verificador | Frase fixa `cofre-ok` cifrada com a chave do cofre | Diferencia senha-mestra errada (401) de registro adulterado (500) sem guardar a senha-mestra nem nada reversível a partir dela. |
| Codificação | Base64 nas colunas `text` | Permite gravar bytes no banco e transportá-los em JSON. |

## O que é e o que não é armazenado

| Armazenado no banco | Nunca armazenado |
|---|---|
| Sal e número de iterações | Senha-mestra, em qualquer forma |
| Nonce, criptograma e etiqueta de cada segredo | Chave derivada |
| Verificador do cofre | Senhas em texto claro |
| Título, usuário e URL de cada segredo | Registro de senhas digitadas |

O código não imprime nem registra em log senhas, chaves ou senhas-mestras, e a
rota de listagem seleciona as colunas pelo nome, sem nunca devolver `nonce`,
`criptograma` ou `etiqueta`.

## Limitações

O cofre protege contra cópia integral do banco, consultas diretas às tabelas e
alteração maliciosa de registros. Ele **não** protege contra as situações abaixo,
que ficaram fora do escopo deste projeto:

- **Servidor de aplicação comprometido durante o uso.** A senha-mestra e a chave
  derivada passam pela memória do servidor a cada requisição; quem controlar o
  servidor nesse momento pode capturá-las.
- **Senha-mestra fraca ou divulgada.** A segurança do cofre é a segurança dessa
  senha. O PBKDF2 encarece cada tentativa, mas não salva uma senha curta ou comum.
- **Auditoria.** Não há registro de quem acessou cada credencial nem quando.
- **Metadados em claro.** Título, usuário e URL ficam legíveis no banco para que a
  listagem funcione. Quem obtiver o banco não lê as senhas, mas descobre quais
  sistemas a equipe acessa e com quais usuários, o que já ajuda a planejar um ataque.
- **Políticas de acesso amplas.** As políticas do `sql/esquema.sql` liberam leitura
  e escrita a qualquer portador da chave pública, de propósito, para simular o
  invasor. Em produção, as tabelas seriam acessadas só pelo servidor, com
  credenciais restritas. A proteção do conteúdo continuaria vindo da cifragem.
- **Sem limite de tentativas.** A API não bloqueia tentativas repetidas de
  senha-mestra; cada tentativa custa uma derivação PBKDF2, mas não há bloqueio.
- **Uma única senha-mestra por cofre.** Todos os membros da equipe compartilham a
  mesma senha; trocar a senha-mestra exigiria recifrar todos os segredos, o que
  não está implementado.

## Roteiro de verificação

Os cinco testes obrigatórios (nonces distintos, senha-mestra incorreta, visão do
invasor, registro adulterado e troca de criptogramas) são executados pelo script
`testes/roteiro_verificacao.py`. Com a API rodando em um terminal, execute em outro
(com o ambiente virtual ativo):

```bash
python testes/roteiro_verificacao.py
```

O script cria um cofre novo, sorteia a senha-mestra e as senhas de teste (nenhuma
delas é exibida ou gravada), executa os testes pela API e pelo cliente do Supabase,
grava a saída de cada teste em `testes/evidencias/teste_N.txt` e escreve o resumo
em `testes/resultados.md`. As capturas de tela do Supabase e da interface `/docs`
ficam na mesma pasta `testes/evidencias/`.

## Referências

- DWORKIN, M. *Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM) and GMAC*. NIST SP 800-38D, 2007.
- TURAN, M. S. et al. *Recommendation for Password-Based Key Derivation: Part 1, Storage Applications*. NIST SP 800-132, 2010.
- OWASP. *Password Storage Cheat Sheet*. OWASP Cheat Sheet Series, 2024.
- Documentação da [PyCryptodome](https://pycryptodome.readthedocs.io) e do [FastAPI](https://fastapi.tiangolo.com).
