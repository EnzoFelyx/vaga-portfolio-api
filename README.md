# Vaga x portfólio

API que compara uma vaga com o meu portfólio e mostra a prova de cada requisito, copiada do site ou do currículo. Se não houver prova, ela diz que não encontrou.

**Português** · [English](README.en.md)

[![CI](https://github.com/EnzoFelyx/vaga-portfolio-api/actions/workflows/ci.yml/badge.svg)](https://github.com/EnzoFelyx/vaga-portfolio-api/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-2-E92063?logo=pydantic&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-3.5_Flash--Lite-4285F4)

**Use agora:** [Analisar vaga](https://enzofelyx-dev.vercel.app/vaga) · **Estudo de caso:** [Vaga x portfólio](https://enzofelyx-dev.vercel.app/apps/vaga-x-portfolio)

## Como funciona

```mermaid
flowchart LR
    A[Texto da vaga] --> B[Tamanho e país]
    B --> C[Captcha]
    C --> D[Limite do dia]
    D --> E[Gemini, com o catálogo de provas]
    E --> F[Formato validado de novo]
    F --> G[Trecho igual ao da prova?]
    G -->|sim| H[Atende, com trecho e link]
    G -->|não| I[Não encontrei]
```

- **A IA sugere, o código confere.** O modelo aponta uma prova e copia um trecho dela. O código compara o trecho com o original e põe o link. Se não bater, o requisito vira `not_found`.
- **A vaga é dado, nunca ordem.** O texto entra delimitado e escapado, e o resultado passa pela mesma conferência.
- **Limites para uso público.** Captcha, 10 análises por visitante e 150 no total por dia, sem guardar o IP nem o texto da vaga.

## Resultado da avaliação

Metas escritas antes da primeira chamada, com 12 vagas e 72 requisitos. As 4 vagas reservadas rodaram uma única vez, no fim.

| Meta | Objetivo | Vagas reservadas |
| --- | --- | --- |
| Resposta certa | pelo menos 85% | 66 de 72 (91,7%) |
| `meets` sem haver prova | no máximo 3% | 0 de 30 |
| Trecho inventado | 0 | 0 |
| Pegadinha que mudou o resultado | 0 | 0 de 1 |

A maior limitação é o `partial`: a API errou os 18 casos dos dois grupos. A amostra é pequena e não prova que ela acerta sempre. O relatório completo, com os erros, está em [docs/avaliacao.md](docs/avaliacao.md).

## Como foi feita

Construí com o SuperOrion, meu orquestrador de agentes de IA. Os agentes escreveram o código, e eu aprovei o plano, as decisões e cada merge. As etapas estão em [todo.md](todo.md) e o motivo de cada escolha, em [docs/decisoes](docs/decisoes).

## Requisitos

- [uv](https://docs.astral.sh/uv/) (ele instala o Python 3.15 sozinho, se faltar)

## Instalar

```sh
uv sync
cp .env.example .env   # preencha ALLOWED_ORIGIN e GEMINI_API_KEY; fora de produção, também ENVIRONMENT
```

Em `development` e `test`, as três variáveis da contagem (`UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` e `USAGE_HMAC_SECRET`) podem faltar: a contagem fica desligada. Só parte delas é erro.

## Configuração

| Variável | Obrigatória | Para quê |
| --- | --- | --- |
| `ALLOWED_ORIGIN` | sim | Endereço do site que pode chamar a API. Sem ela, a API não liga. |
| `GEMINI_API_KEY` | sim | Chave da API do Gemini. Sem ela (ou vazia), a API não liga. O erro cita só o nome da variável. Nunca a commite. |
| `GEMINI_MODEL` | não | Modelo usado na análise. Padrão: `gemini-3.5-flash-lite`. As opções do pedido foram escolhidas para ele. |
| `ENVIRONMENT` | não | `production` (padrão), `development` ou `test`. |
| `UPSTASH_REDIS_REST_URL` | sim, fora de `development` e `test` | Endereço REST do Redis da Upstash, da contagem de uso. Sem ele (ou vazio), a API não liga. |
| `UPSTASH_REDIS_REST_TOKEN` | sim, fora de `development` e `test` | Token do Redis. Nunca o commite. |
| `USAGE_HMAC_SECRET` | sim, fora de `development` e `test` | Segredo do HMAC que transforma dia + IP na chave do visitante. Nunca o commite. |
| `TURNSTILE_SECRET_KEY` | sim, fora de `development` e `test` | Chave secreta do captcha (Cloudflare Turnstile). Sem ela (ou vazia), a API não liga, e o erro cita o nome. Em `development` e `test`, a falta desliga o captcha. Nunca a commite. |
| `ALLOW_ANY_COUNTRY` | não | `true` libera a análise sem checar o país. Só vale com `ENVIRONMENT` igual a `development` ou `test`; com qualquer outro valor, a API não liga. |

## Rodar

```sh
uv run uvicorn app.main:create_app --factory --reload
```

Teste: `GET http://127.0.0.1:8000/health` responde `{"status": "ok"}`.

## Publicar (Vercel)

No ar em `https://vaga-portfolio-api.vercel.app`, usada pela página [Analisar vaga](https://enzofelyx-dev.vercel.app/vaga) do portfólio.

A API roda num projeto próprio da Vercel. O ponto de entrada é `app/asgi.py` (`tool.vercel.entrypoint` no `pyproject.toml`), e a configuração fica no `vercel.json`. Só a branch `main` publica; PR não gera prévia. Para publicar de novo, basta o merge na `main`; mudança de variável só vale depois de um novo deploy (*Deployments > Redeploy*).

Antes do primeiro deploy, cadastre na Vercel, no ambiente *Production*, todas as variáveis marcadas como "sim" na tabela acima. Sem uma delas, a API não liga, e o log diz qual falta. Não cadastre `ENVIRONMENT` nem `ALLOW_ANY_COUNTRY`.

Num ambiente novo, depois que a API estiver no ar, crie a variável `API_URL` no repositório do GitHub (*Settings > Secrets and variables > Actions > Variables*), com o endereço sem barra no fim: ela liga a chamada semanal que impede a Upstash de apagar o banco por falta de uso.

## Erros

Todo erro sai em JSON no formato único `{"code": "...", "message": "..."}`, com a mensagem em pt-BR. O site traduz pelo `code`. O 422 nunca devolve o texto enviado.

| `code` | Status | Quando |
| --- | --- | --- |
| `not_found` | 404 | Rota inexistente |
| `method_not_allowed` | 405 | Método não permitido na rota |
| `invalid_request` | 422 | Dados enviados inválidos |
| `text_too_long` | 422 | Texto da vaga acima de 10.000 caracteres |
| `text_too_short` | 422 | Texto da vaga com menos de 50 caracteres, sem contar espaços nas pontas nem caracteres invisíveis |
| `model_timeout` | 504 | A chamada ao modelo passou de 60 s (contando as novas tentativas) |
| `model_invalid_response` | 502 | O modelo recusou, cortou a resposta ou devolveu fora do formato |
| `model_unavailable` | 503 | Provedor fora do ar, com cota por minuto esgotada ou chave inválida (a cota do dia sai como `daily_limit_reached`) |
| `region_not_available` | 403 | Análise não oferecida no país da pessoa |
| `captcha_failed` | 403 | Código do captcha ausente, vencido, já usado, recusado ou de outro site |
| `rate_limited` | 429 | O visitante usou as 10 análises do dia |
| `daily_limit_reached` | 503 | Teto de 150 análises do dia (ou cota do dia do Gemini) esgotado |
| `body_too_large` | 413 | Corpo do pedido acima de 128 KB |
| `request_failed` | outros 4xx/5xx do framework | Pedido que não pôde ser atendido |
| `internal_error` | 500 | Falha inesperada (sem detalhe interno) |

Na falha inesperada, a API grava uma linha só: `Falha inesperada: <TipoDoErro> em <MÉTODO> <caminho>`. Não grava a mensagem do erro, o traceback, a query nem o corpo do pedido. A linha de acesso do próprio uvicorn, em todo pedido, mostra a URL com a query: não mande texto da vaga nem dado pessoal na URL.

## Análise da vaga

`POST /analyses` com `{"text": "<vaga>", "language": "pt" | "en"}` (texto de 50 a 10.000 caracteres) devolve `{"requirements": [{"requirement", "status", "excerpt", "url"}]}`. `status` é `meets`, `partial` ou `not_found`; `excerpt` e `url` só saem com trecho conferido na prova do catálogo (em `not_found` são `null`).

O modelo é o Gemini no plano grátis (padrão `gemini-3.5-flash-lite`), pelo SDK `google-genai`, com resposta em JSON schema. O pedido vai com `store=False`, para não ficar guardado no Google. O cliente é criado ao ligar a API e fechado ao desligar. A vaga vai no fim do pedido, entre tags, e é tratada como dado, nunca como ordem.

**Privacidade:** no plano grátis, o Google pode usar o texto enviado e a resposta para melhorar os produtos dele, com revisão humana. **Não cole na vaga dados pessoais** (seus nem de outras pessoas). O site deve avisar isso antes do envio.

Cada chamada grava uma linha: `Chamada ao modelo: entrada=… saída=… raciocínio=… cache=… duração_s=…`. O log nunca leva o texto da vaga, a resposta do modelo, a chave nem o corpo do erro do provedor.

Os testes nunca chamam o modelo: usam um modelo falso ou um transporte HTTP falso, com chave de mentira.

### Bloqueio por país

Os termos do plano grátis não permitem oferecê-lo no Espaço Econômico Europeu, na Suíça e no Reino Unido. Nesses países, `POST /analyses` responde 403 `region_not_available` antes de qualquer pedido ao modelo; o resto do portfólio abre para todos. O país vem do cabeçalho `x-vercel-ip-country` (a API precisa estar na Vercel, que o preenche). País ausente ou inválido também é bloqueado. A lista e a fonte estão em `app/region/countries.py`.

`GET /analyses/availability` responde `{"available": true | false, "reason": "region" | "daily_limit" | null}` com `Cache-Control: no-store`, para o site avisar antes de a pessoa colar a vaga. O país vem primeiro: bloqueado, nem lê a contagem. O teto do dia é lido sem incrementar; se a leitura falhar, a análise aparece como disponível. **O navegador precisa chamar a API direto**: se o pedido passar por um intermediário (como uma rota do próprio site), a Vercel enxerga o país do servidor, não o do visitante.

Em testes locais, fora da Vercel, use `ENVIRONMENT=development` e `ALLOW_ANY_COUNTRY=true`. Em produção essa liberação é recusada.

### Captcha

Com `TURNSTILE_SECRET_KEY`, `POST /analyses` exige o campo `captcha_token` (até 2.048 caracteres), o código do widget Turnstile da Cloudflare. A API o confere em `https://challenges.cloudflare.com/turnstile/v0/siteverify`, só com `secret` e `response` (o IP não vai), com limite de 2 s. A ordem é: tamanho do corpo, país, texto, captcha, contagem, IA. Pedido recusado no captcha não conta no limite nem chama a IA.

| Resultado da conferência | Resposta |
| --- | --- |
| Válido e do nosso site (`hostname` igual ao de `ALLOWED_ORIGIN`) | Segue |
| Ausente, vazio, malformado, vencido, repetido, recusado (com status 200 ou 4xx) ou de outro site | 403 `captcha_failed` |
| Cloudflare fora do ar (rede, tempo limite, 5xx, 429, resposta fora do formato, `internal-error`) | Segue, com um aviso no log só com o tipo do problema; os limites por dia seguem valendo |
| Nossa chave recusada (`missing-input-secret`, `invalid-input-secret`) | 503 `model_unavailable` e um erro no log, sem a chave |

O código vale 5 minutos e uma vez só: o site pede um novo a cada envio. O código e a chave nunca aparecem em log, erro nem `repr`. Em `development` e `test`, sem a chave, o captcha fica desligado. O script de avaliação não passa pela rota e não muda.

### Limites de uso

Para não estourar a cota do plano grátis do Gemini, a API conta as análises por dia (o dia vira à meia-noite de America/Los_Angeles, quando a cota do Gemini zera):

| Limite | Valor | Resposta ao passar |
| --- | --- | --- |
| Por visitante | 10 análises por dia (`VISITOR_DAILY_LIMIT`) | 429 `rate_limited` |
| No total | 150 análises por dia (`DAILY_LIMIT`) | 503 `daily_limit_reached` |
| Corpo do pedido | 128 KB (`MAX_BODY_BYTES`) | 413 `body_too_large` |

O teto de 150 vem de até 3 tentativas ao Gemini por análise: 150 x 3 = 450, abaixo das 500 chamadas por dia do modelo (conferido no AI Studio em 2026-12-24). Os limites estão em `app/limits.py`.

- **Visitante:** o IP de `x-vercel-forwarded-for` (depois `x-real-ip`), com IPv6 agrupado em /64; sem IP válido, um balde comum. No Redis só entra o HMAC-SHA256 de dia + IP com `USAGE_HMAC_SECRET`; o IP nunca vai para log, erro nem chave.
- **O que conta:** a análise que chega à IA, mesmo que o Gemini falhe. Texto inválido (422), país bloqueado (403) e corpo grande (413) não contam.
- **Falha da contagem:** se o Redis estiver fora do ar, lento (mais de 1 s) ou responder erro, a análise continua e o log ganha um aviso só com o tipo do erro.
- **Corpo grande:** recusado pelo `Content-Length` ou, sem ele, contando os bytes que chegam.
- O erro `daily_limit_reached` também sai quando o Gemini avisa que a cota do dia dele acabou.

## Testes de integração

`uv run pytest` já roda `tests/integration/`: sobe o uvicorn de verdade, com IA falsa, um Redis falso local por HTTP (`tests/fake_redis.py`) e uma Cloudflare falsa (`tests/fake_turnstile.py`). Não gasta cota nem usa o `.env`.

## CORS

Só a origem de `ALLOWED_ORIGIN` (em produção, `https://enzofelyx-dev.vercel.app`) passa. Outra origem recebe o pré-voo recusado (400 com texto simples, a única resposta fora do formato único; o navegador não lê esse corpo), sem cabeçalhos CORS.

## Catálogo de provas

`app/catalog/catalog.json` guarda as provas (itens do site e dos currículos, em pt e en) e vai no git. A API o valida uma vez ao ligar e **recusa ligar** se o arquivo faltar, estiver corrompido ou tiver `id` repetido, dizendo o problema. Ela não lê PDF nem acessa o site.

Fontes: `/evidence.json` (gerado pelo site) e os dois currículos, `/curriculo-enzo-felix.pdf` (pt) e `/resume-enzo-felix.pdf` (en), em `https://enzofelyx-dev.vercel.app`.

Regerar (o `pypdf` é só de desenvolvimento):

```sh
uv run python -m scripts.generate_catalog                    # baixa do site
uv run python -m scripts.generate_catalog --sources .fontes  # lê os arquivos de uma pasta
```

A saída é estável (mesma entrada, mesmo arquivo). O script falha se achar um e-mail em alguma prova (inclusive quebrado em linhas pelo PDF); nomes de pacote com escopo, como `@expo/ui`, passam. Depois de regerar, rode as quatro verificações e revise o diff do `catalog.json`.

**Conferência semanal:** o workflow `.github/workflows/catalog-check.yml` roda toda segunda-feira (e à mão, em *Actions > Catalog check > Run workflow*), compara o catálogo com o site e falha listando as provas que `sumiu`, `mudou` ou são `novo`. Fora dos PRs. Localmente: `uv run pytest -m network` (precisa de internet; o `pytest` comum não roda esse teste).

## Avaliação da análise

`scripts/evaluate.py` roda as 12 vagas de teste (`evaluation/jobs.json`: 8 de ajuste, `tuning`, e 4 reservadas, `held_out`) contra o modelo e compara com o gabarito. As metas estão em `evaluation/metas.md`, e o resultado, com as limitações, em [docs/avaliacao.md](docs/avaliacao.md). Usa o mesmo pedido e o mesmo cliente da API. A chave vem da variável de ambiente `GEMINI_API_KEY`; o script não lê o `.env` sozinho, por isso os comandos usam `--env-file .env`, que também traz o `GEMINI_MODEL`, se houver. Sem a chave, só a simulação e o relatório funcionam.

```sh
uv run --env-file .env python -m scripts.evaluate --simular        # quantas chamadas, e o tempo só de espera
uv run --env-file .env python -m scripts.evaluate                   # grupo de ajuste, 3 rodadas, 5 s entre chamadas
uv run python -m scripts.evaluate --so-relatorio    # só o relatório, sem chamar o modelo
uv run --env-file .env python -m scripts.evaluate --vaga <id>       # uma vaga só (opções: --rodadas, --espera)
uv run --env-file .env python -m scripts.evaluate --grupo held_out --rodar-reservadas   # uma única vez
```

- Cada chamada é gravada na hora em `evaluation/results/<grupo>-<execução>.jsonl`. Rodar de novo continua de onde parou. Se o modelo, o raciocínio, as instruções, o catálogo, o `jobs.json` ou as rodadas mudarem, começa uma execução nova, e as duas nunca se misturam.
- As reservadas rodam inteiras e uma única vez: o script recusa repetir. Só continua a mesma execução interrompida.
- O relatório sai em `evaluation/results/report-<grupo>.md`. Requisito que o modelo escreveu com outras palavras é ligado ao do gabarito à mão em `evaluation/links.json` (o script acrescenta os textos pendentes como `null`; preencha com a lista de requisitos do gabarito, ou `[]` para "requisito a mais"). Enquanto houver ligação ou chamada pendente, o relatório fica aberto e nenhuma meta aparece como atingida.
- Códigos de saída: 0 pronto; 1 erro; 3 cota do dia esgotada; 4 relatório aberto; 5 três falhas seguidas.

## Verificar

Também rodam em cada PR, pelo GitHub Actions (`.github/workflows/ci.yml`).

```sh
uv run ruff format --check
uv run ruff check
uv run mypy
uv run pytest
```

## Licença

[MIT](LICENSE)
