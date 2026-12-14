# Resultados do roteiro de verificação

Execução: 14/12/2026 16:54  
Cofre usado no roteiro: `63c089a1-60fb-47a3-ba6f-358af305d4ac`  
Script: `testes/roteiro_verificacao.py` (saídas completas em `testes/evidencias/`)

| Teste | Esperado | Observado | Resultado |
|---|---|---|---|
| 1. Nonces distintos | nonce e criptograma diferentes nos dois registros, com a mesma senha protegida | nonce e criptograma diferentes nos dois registros; as duas leituras devolvem a mesma senha | Aprovado |
| 2. Senha-mestra incorreta | resposta 401, sem conteúdo do segredo | status 401, corpo {"detail":"senha-mestra incorreta"} | Aprovado |
| 3. O que o invasor enxerga | nenhuma senha legível, apenas Base64 | somente títulos, usuário e cadeias Base64; nenhuma senha legível | Aprovado |
| 4. Registro adulterado | resposta 500, sem texto claro | status 500, corpo {"detail":"registro adulterado: etiqueta de autenticação inválida"} | Aprovado |
| 5. Troca de criptogramas entre registros | leitura do destino recusada | origem 200; destino 500, corpo {"detail":"registro adulterado: etiqueta de autenticação inválida"} | Aprovado |

## Capturas de tela do Supabase

- `evidencias/teste_3_supabase.png`: a consulta do Teste 3 executada no SQL Editor do Supabase. As colunas `nonce`, `criptograma` e `etiqueta` contêm apenas Base64, e nenhuma senha aparece legível.
- `evidencias/teste_4_supabase.png`: o criptograma do registro adulterado no Teste 4, que passou a começar com `X`.

As capturas foram feitas depois da execução completa do roteiro, incluindo as verificações adicionais. Por isso o "Teste 1 - registro B" não aparece (foi removido na verificação de `DELETE`) e o "Teste 1 - registro A" tem nonce e criptograma diferentes dos mostrados em `teste_1.txt` (a verificação de `PUT` trocou a senha, e a cifragem sorteou um nonce novo). Os registros "Teste 5 - origem" e "Teste 5 - destino" têm os mesmos nonce, criptograma e etiqueta porque o Teste 5 copiou esses campos de um para o outro; mesmo assim, a leitura do destino é recusada pela API.
