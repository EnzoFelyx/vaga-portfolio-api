# CLAUDE.md — vaga-portfolio-api

> Regras do projeto. Este arquivo vence as regras centrais.
> Regras centrais: as do SuperOrion, já carregadas pela configuração global do Claude Code.
> Módulo da área (Backend): `backend.md`, junto das regras centrais.
> Este arquivo é o índice e fica curto (abaixo de ~15 KB). Detalhes e decisões por assunto vão em `docs/contexto/` e `docs/decisoes/`; leia só o que a tarefa usa.

## Sobre

- Ideia: API que compara uma vaga com o portfólio e mostra a prova de cada requisito
- Briefing aprovado: `docs/briefing.md`. Leia antes de começar; é o resumo do contexto do cliente, não releia os arquivos originais.
- Plano: `todo.md`, por etapas, uma branch e um PR por etapa.

## Decisões

> Só o que vale para o projeto todo. Decisão de um assunto vai para `docs/decisoes/<tema>.md`, listado no mapa abaixo.

- 2026-12-24 — Projeto criado com `orion new`, área Backend (decisão do autor).
- 2026-12-24 — A IA da análise é o Gemini no plano grátis, no lugar do Claude citado no briefing, com aviso para quem está no EEE, na Suíça e no Reino Unido (decisão do autor). Detalhes em `docs/decisoes/analise.md`, etapa 6.
- 2026-12-24 — API no ar em `https://vaga-portfolio-api.vercel.app` (decisão do autor). Detalhes em `docs/decisoes/publicacao.md`.
- 2026-12-24 — O projeto se chama **Orion Match** (decisão do autor; antes, "Vaga x portfólio"). O repositório `vaga-portfolio-api` e o endereço da API continuam os mesmos.

## Mapa dos arquivos

- `docs/briefing.md`: contexto do cliente.
- `docs/decisoes/configuracao.md`: decisões de configuração, dependências e `create_app` (etapa 1).
- `app/main.py`: `create_app`, monta a API e guarda a configuração em `app.state`.
- `app/asgi.py`: ponto de entrada da Vercel (`app = create_app()`); importar exige todas as variáveis. Configuração em `vercel.json`.
- `app/config.py`: `Settings` (pydantic-settings), `load_settings` e a dependência `SettingsDep`, com `ALLOWED_ORIGIN`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `ENVIRONMENT`, `ALLOW_ANY_COUNTRY`, `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`, `USAGE_HMAC_SECRET` e `TURNSTILE_SECRET_KEY` (as três da contagem e a do captcha são obrigatórias fora de `LOCAL_ENVIRONMENTS`; em `development` e `test`, a falta da do captcha desliga o captcha). Configuração só aqui.
- `app/health/`: `router.py` e `schemas.py` de `GET /health`. Funcionalidade nova = pasta nova em `app/`.
- `app/logging_setup.py`: liga o nível INFO só para o código de `app`.
- `app/errors/`: códigos fixos de erro e mensagens em pt-BR (`messages.py`), erros de domínio (`exceptions.py`), handlers (404, 405, 422, HTTP), middleware do 500 (`middleware.py`) e schema `{code, message}`.
- `app/catalog/`: catálogo de provas (etapa 3). `schemas.py` (`evidence.json` e catálogo), `resume.py` (divide o currículo em provas), `builder.py` (monta o catálogo), `loader.py` (carrega e valida ao ligar a API), `compare.py` (conferência por `id`) e `catalog.json` (gerado, versionado).
- `app/analysis/`: análise da vaga (etapas 4 a 6). `schemas.py` (entrada e saída), `model_client.py` (resposta do modelo, `Protocol` do cliente e a dependência `ModelClientDep`), `verify.py` (função pura que confere o trecho na prova e põe o link do catálogo), `prompt.py` (função pura que monta o pedido), `gemini_client.py` (cliente real do SDK `google-genai`, atrás do `Protocol`, com tempo limite e novas tentativas), `gemini_reply.py` (lê o motivo de término e os tokens), `gemini_quota.py` (separa cota do dia de cota por minuto no 429), `service.py` (junta catálogo, modelo, validação e conferência), e `router.py` (`POST /analyses` e `GET /analyses/availability`).
- `app/region/`: bloqueio por país (etapa 6). `countries.py` (lista, com fonte e data) e `policy.py` (lê `x-vercel-ip-country` e levanta o 403).
- `app/usage/`: contagem de análises por visitante e por dia (etapa 9), no Redis da Upstash por REST. `store.py` fala com o Redis; o resto da pasta cuida do dia (Los Angeles), do visitante (IP com HMAC) e da decisão.
- `app/captcha/`: captcha Cloudflare Turnstile (etapa 10). `verifier.py` (`Protocol`, cliente do `siteverify` e a dependência `CaptchaVerifierDep`).
- `app/body_limit.py`: middleware ASGI que recusa corpo acima de 128 KB com 413 `body_too_large`, dentro do CORS (etapa 9).
- `app/limits.py`: mínimo e máximo do texto da vaga, usados pela análise e pelos erros, e os limites de análises por visitante e por dia.
- `scripts/`: `generate_catalog.py` (regera o `catalog.json` com `--sources <pasta>` ou baixando do site) e `sources.py` (leitura das fontes).
- `.github/workflows/ci.yml`: CI no GitHub, com ruff, mypy e pytest em cada PR.
- `.github/workflows/catalog-check.yml`: conferência semanal do catálogo (segunda, 12h UTC) e à mão, com `pytest -m network`; também lê a contagem pela API no ar, para a Upstash não apagar o banco (só com a variável `API_URL`).
- `docs/decisoes/erros.md`: decisões de erros e CORS (etapa 2).
- `docs/decisoes/catalogo.md`: decisões do catálogo de provas, fontes e conferência semanal (etapa 3).
- `docs/decisoes/analise.md`: decisões e propostas da análise, da conferência dos trechos (etapa 4), da chamada ao modelo (etapa 5) e da troca para o Gemini, com o bloqueio por país (etapa 6).
- `docs/decisoes/protecao.md`: decisões de proteção (limites, dia, visitante, Redis, 413) e limitações (etapa 9).
- `docs/decisoes/captcha.md`: decisões do captcha Turnstile e o que a tela do site precisa fazer (etapa 10).
- `docs/decisoes/publicacao.md`: decisões da publicação na Vercel, toque semanal na Upstash, limite no firewall (etapa 11) e o que foi conferido no ar (etapa 12).
- `docs/avaliacao.md`: relatório da avaliação com o Gemini (etapa 8): metas, erros e limitações.
- `evaluation/`: avaliação (etapa 7). `jobs.json` e `metas.md` (aprovados, não mudam), `schemas.py`, `records.py` e `runs.py` (execuções em `results/`, retomada), `runner.py`, `linking.py` (com `links.json` à mão), `interpret.py`, `scoring.py`, `trap.py`, `report.py` e `session.py`. `scripts/evaluate.py` é a entrada. Uso no README; decisões em `docs/decisoes/avaliacao.md`.
- `tests/`: testes (pytest), um arquivo por assunto. O marcador `network` (`pytest -m network`) acessa o site publicado e fica de fora do `pytest` comum (`addopts` no `pyproject.toml`). `tests/fake_model.py` é o modelo falso: nenhum teste chama o modelo de verdade. `tests/settings.py` monta a configuração de teste, com chave de mentira. `tests/integration/` sobe o uvicorn de verdade (`tests/uvicorn_server.py`) com a IA falsa (`tests/integration_app.py`) e o Redis falso por HTTP (`tests/fake_redis.py`); roda no `pytest` comum (etapa 9). `tests/fake_turnstile.py` é a Cloudflare falsa, por HTTP (etapa 10).
- `.env.example`: variáveis esperadas, com `ALLOWED_ORIGIN`, `GEMINI_API_KEY`, `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`, `USAGE_HMAC_SECRET` e `TURNSTILE_SECRET_KEY` (valores de mentira; `.env` fica fora do git). `README.md`, `CHANGELOG.md`, `todo.md`.

## Verificações

- Antes de dizer que está pronto, rode (todos sem argumentos, configurados no `pyproject.toml`):
  `uv run ruff format --check`, `uv run ruff check`, `uv run mypy` e `uv run pytest`.
- Rodar a API: `uv run uvicorn app.main:create_app --factory --reload` (precisa de `ALLOWED_ORIGIN` e `GEMINI_API_KEY` no ambiente ou no `.env`; fora da Vercel, também de `ENVIRONMENT=development` e `ALLOW_ANY_COUNTRY=true`, senão todo país é bloqueado).
