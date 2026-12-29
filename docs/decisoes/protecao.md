# Proteção da API (etapa 9)

Decisões de limite de uso, contagem e corpo grande. Código em `app/usage/`, `app/body_limit.py`, `app/limits.py` e `app/analysis/router.py`.

## Decisões do autor (2026-12-24)

- **Limites por dia:** 10 análises por visitante e 150 no total (`app/limits.py`). Motivo: até 3 tentativas ao Gemini por análise, 150 x 3 = 450, abaixo de 500 chamadas por dia (conferido no AI Studio em 2026-12-24). Desde 2026-12-29 são até 5 tentativas; ver `analise.md`.
- **Dia:** vira à meia-noite de America/Los_Angeles, quando a cota do Gemini zera. Função pura com a regra dos EUA (horário de verão do 2º domingo de março, 10h UTC, ao 1º domingo de novembro, 9h UTC), porque o `zoneinfo` falha sem tzdata no sistema. Testada contra o `zoneinfo`. O dia é calculado uma vez por pedido.
- **Visitante:** IP de `x-vercel-forwarded-for`, depois `x-real-ip`. IPv6 agrupado em /64; IPv4 mapeado em IPv6 conta como IPv4; sem IP válido, um balde comum. A chave é HMAC-SHA256 de dia + IP com `USAGE_HMAC_SECRET`. O IP nunca vai para log, erro nem chave.
- **Redis da Upstash por REST**, atrás de um `Protocol` (`UsageStore`), com `httpx2`: `POST {url}/multi-exec` com `INCR` + `EXPIREAT` (fim do dia + 1 h); a leitura usa `GET`. Erro pode vir com HTTP 200, em `{"error": ...}` ou dentro de um item. Limite de 1 s por chamada (`asyncio.timeout`).
- **Ordem:** primeiro o visitante; só se ele passar, uma segunda transação conta o total. A decisão usa o número devolvido pelo `INCR`, nunca ler e depois gravar.
- **Falha da contagem não derruba a análise:** log de aviso só com o tipo do erro.
- **Onde conta:** dentro de `create_analysis`, logo antes da IA, e não num `Depends` (ele roda antes da validação do corpo). Texto inválido, país bloqueado e corpo grande não contam; falha do Gemini conta.
- **Erros:** visitante no limite, 429 `rate_limited`; teto do dia, 503 `daily_limit_reached`. `DailyQuotaExhaustedError` usa o mesmo código e segue subclasse de `ModelUnavailableError`, porque a avaliação a usa.
- **`GET /analyses/availability`** ganha `reason` (`region`, `daily_limit` ou nulo). O país vem primeiro e, bloqueado, nem lê a contagem; o teto é lido sem incrementar; se a leitura falhar, disponível.
- **Corpo acima de 128 KB:** 413 `body_too_large` por middleware ASGI puro, dentro do CORS. Recusa pelo `Content-Length` e também conta os bytes que chegam; não levanta exceção no `receive` (o FastAPI a transformaria em 400).
- **Configuração:** `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` e `USAGE_HMAC_SECRET` obrigatórias fora de `LOCAL_ENVIRONMENTS`; em `development` e `test`, sem as três a contagem fica desligada, e só parte delas é erro.
- **Testes de integração** em `tests/integration/`, contra o uvicorn de verdade, com IA falsa e Redis falso por HTTP (`tests/fake_redis.py`). Rodam no `pytest` comum, sem gastar cota.

## Extras aprovados pelo autor em 2026-12-24

- Exigir `https://` no endereço do Redis fora de ambiente local, porque o token viaja no cabeçalho. Endereço sem host ou malformado também impede a partida, porque a API seguiria sem contar nada. Código em `app/config.py`.
- No 413, descartar até mais 128 KB do corpo, por no máximo 1 s, antes de responder: fechar a conexão com bytes por ler a derruba, e o cliente pode não receber a resposta. Texto do erro: "O pedido é grande demais. Envie um texto menor." Código em `app/body_limit.py`.

## Limitações

- O `ConfigError` só cita as variáveis da contagem que faltam quando os outros campos são válidos (o validador roda depois deles).
- Se o Redis estiver fora do ar, cada análise paga até 2 s (duas chamadas de 1 s) e passa sem limite.
- A cota do dia do Gemini esgotada antes do teto aparece no `POST` (`daily_limit_reached`), mas `GET /analyses/availability` não sabe dela.
- A leitura da disponibilidade e os pedidos acima do limite também gastam comandos do Redis; não há limite para eles.
- Os cabeçalhos de IP e de país só são confiáveis atrás da Vercel; conferir na etapa 12.
- Cada tentativa depois do teto ainda incrementa o visitante e o total (a decisão usa só o `INCR`). Não afeta nenhum limite.
