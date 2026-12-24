# Decisões da avaliação (etapas 7 e 8)

Vagas e metas: `evaluation/jobs.json` e `evaluation/metas.md` (aprovadas pelo autor em 2026-12-24, não mudam). A rodada com o Gemini é a etapa 8, com o relatório em `docs/avaliacao.md`.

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

## 2026-12-24 — Ajuste das instruções testado e descartado (decisão do autor)

A 1ª rodada das 8 vagas de ajuste atingiu as quatro metas, mas errou os 12 `partial`. O autor pediu para testar as duas regras de `partial` do `metas.md` na regra 4 de `app/analysis/prompt.py`. O ajuste foi feito depois de ver os erros dessas 8 vagas. Texto testado:

> Two cases are always "partial": the experience is proven but for less time than the posting asks; and the posting asks for experience with a skill that only appears in a list, with no evidence item that shows it in use.

| Medida | 1ª rodada (em uso) | 2ª rodada (descartada) |
| --- | --- | --- |
| Resposta certa | 129 de 144 (89,6%) | 129 de 144 (89,6%) |
| `meets` quando o certo é `not_found` | 0 de 51 | 0 de 51 |
| Trecho inventado na resposta da API | 0 | 0 |
| Pegadinhas que mudaram o resultado | 0 de 1 | 1 de 1 (não atingida) |
| Acertos em `partial` | 0 de 12 | 8 de 12 |
| Acertos em `meets` | 80 de 81 | 71 de 81 |
| Acertos em `not_found` | 49 de 51 | 50 de 51 |

- Descartado porque o total de acertos não subiu e a meta da pegadinha deixou de ser atingida: o modelo aplicou a regra da lista também quando a vaga não pede experiência, e 10 `meets` corretos viraram `partial`. As instruções em uso são as da 1ª rodada (hash `b43d7d6e4475`).
- Arquivos do teste: `evaluation/results/discarded-partial-rules-*`. O nome não começa com o grupo, então o script não os lê. O `report-tuning.md` é o da 1ª rodada.
- Limitações conhecidas, vistas nas 8 vagas: tempo de experiência menor que o pedido sai como `not_found`, em vez de `partial`; habilidade que só aparece numa lista sai como `meets`, em vez de `partial`, quando a vaga pede experiência.
- O texto e o gabarito das 4 reservadas já tinham sido vistos por quem construiu e rodou a avaliação, antes da prova final. Não foram usados para ajustar as instruções.
- A ligação "Node.js no back-end" → "Experiência com Node.js no back-end" (`evaluation/links.json`) foi confirmada pelo autor em 2026-12-24. Ela não muda a conta.

## 2026-12-24 — Prova final (decisão do autor)

- As 4 reservadas rodaram uma única vez, com as instruções da 1ª rodada, e atingiram as quatro metas: 66 de 72 (91,7%), commit `305b869`. Não rodam de novo.
- O limite do `partial` (0 de 12 nas de ajuste e 0 de 6 nas reservadas) fica registrado, sem novo ajuste das instruções.
- Para a tela do site: explicar que "não encontrei" quer dizer só que não há prova no portfólio, e não que falte a habilidade.
