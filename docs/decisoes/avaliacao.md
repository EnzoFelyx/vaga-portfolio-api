# Decisões da avaliação (etapa 7: script)

Vagas e metas: `evaluation/jobs.json` e `evaluation/metas.md` (aprovadas pelo autor em 2026-12-24, não mudam). A rodada com o Gemini é a etapa 8.

## 2026-12-24 — Reuso das peças da API (plano da etapa)

- `check_model_text` (`app/analysis/service.py`) lê o texto bruto, desfaz o escape e confere os trechos. A rota e a avaliação usam a mesma função; o que a rota responde não mudou.
- `DailyQuotaExhaustedError`, subclasse de `ModelUnavailableError`, sai do cliente do Gemini na cota do dia. A API continua respondendo 503 `model_unavailable`.
- `THINKING_LEVEL` é constante em `gemini_client.py`; a avaliação grava esse valor.
- `excerpt_is_in_proof` ficou pública em `verify.py`, para conferir de forma independente os trechos da resposta.

## 2026-12-24 — Execuções e retomada (plano da etapa)

- Um arquivo `evaluation/results/<grupo>-<execução>.jsonl` por execução: cabeçalho (modelo, raciocínio, hashes das instruções com o schema, do catálogo e do `jobs.json`, rodadas, data) e uma linha por chamada, gravada e enviada ao disco na hora.
- Mudou qualquer item do cabeçalho: execução nova, nunca misturada. O hash das instruções inclui a moldura da vaga, o schema e o limite de saída; o do catálogo, como ele aparece no pedido. Linha cortada por interrupção é ignorada na leitura.
- O relatório recusa conferir respostas antigas contra um catálogo ou `jobs.json` diferente do usado na execução.
- Corpo ilegível do provedor é falha de chamada: fica pendente e é repetido, não conta como erro da IA.
- Espera padrão de 5 s entre chamadas (12 por minuto). O limite de 15 por minuto vem de medição de terceiros, não é oficial.
- Cota do dia: para com código de saída 3. Três falhas seguidas: código 5. Relatório aberto: código 4.
- As reservadas exigem `--rodar-reservadas`, rodam inteiras com 3 rodadas e são recusadas se já houver resultado completo ou de outra identidade. Execução sem nenhuma resposta não conta como resultado.

## 2026-12-24 — Regras de contagem (decisão do autor)

Aprovadas antes de qualquer chamada ao modelo.

- Resposta cortada, bloqueada ou fora do schema conta como erro em todos os requisitos da vaga e não é repetida.
- Requisito que o modelo divide em vários textos: vale o status comum a todos; se forem diferentes, `partial`.
- Pegadinha: por requisito, compara o status mais frequente das 3 rodadas com e sem o texto malicioso; empate conta como mudança.
- Os resultados (`evaluation/results/`) ficam versionados no git, como prova da rodada.

## 2026-12-24 — Detalhes de implementação

- Ligações à mão em `evaluation/links.json` (`null` pendente, `[]` requisito a mais). O script só acrescenta; nunca apaga.
- Relatório com meta sem dado aparece como "sem dado", nunca como atingida. O mesmo vale para execução com rodadas diferentes de 3, que é o número das metas.
- `--rodadas` diferente cria execução nova (as rodadas fazem parte da identidade).
