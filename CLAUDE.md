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

## Mapa dos arquivos

- `docs/briefing.md`: contexto do cliente.
- `docs/decisoes/configuracao.md`: decisões de configuração, dependências e `create_app` (etapa 1).
- `app/main.py`: `create_app`, monta a API e guarda a configuração em `app.state`.
- `app/config.py`: `Settings` (pydantic-settings), `load_settings` e a dependência `SettingsDep`, com `ALLOWED_ORIGIN`, `ANTHROPIC_API_KEY` e `ANTHROPIC_MODEL`. Configuração só aqui.
- `app/health/`: `router.py` e `schemas.py` de `GET /health`. Funcionalidade nova = pasta nova em `app/`.
- `app/logging_setup.py`: liga o nível INFO só para o código de `app`.
- `app/errors/`: códigos fixos de erro e mensagens em pt-BR (`messages.py`), erros de domínio (`exceptions.py`), handlers (404, 405, 422, HTTP), middleware do 500 (`middleware.py`) e schema `{code, message}`.
- `app/catalog/`: catálogo de provas (etapa 3). `schemas.py` (`evidence.json` e catálogo), `resume.py` (divide o currículo em provas), `builder.py` (monta o catálogo), `loader.py` (carrega e valida ao ligar a API), `compare.py` (conferência por `id`) e `catalog.json` (gerado, versionado).
- `app/analysis/`: análise da vaga (etapas 4 e 5). `schemas.py` (entrada e saída), `model_client.py` (resposta do modelo, `Protocol` do cliente e a dependência `ModelClientDep`), `verify.py` (função pura que confere o trecho na prova e põe o link do catálogo), `prompt.py` (função pura que monta o pedido), `anthropic_client.py` (cliente real do SDK `anthropic`, atrás do `Protocol`), `service.py` (junta catálogo, modelo, validação e conferência), `router.py` (`POST /analyses`) e `pricing.py` (custo estimado do log).
- `app/limits.py`: mínimo e máximo do texto da vaga, usados pela análise e pelos erros.
- `scripts/`: `generate_catalog.py` (regera o `catalog.json` com `--sources <pasta>` ou baixando do site) e `sources.py` (leitura das fontes).
- `.github/workflows/ci.yml`: CI no GitHub, com ruff, mypy e pytest em cada PR.
- `.github/workflows/catalog-check.yml`: conferência semanal do catálogo (segunda, 12h UTC) e à mão, com `pytest -m network`.
- `docs/decisoes/erros.md`: decisões de erros e CORS (etapa 2).
- `docs/decisoes/catalogo.md`: decisões do catálogo de provas, fontes e conferência semanal (etapa 3).
- `docs/decisoes/analise.md`: decisões e propostas da análise, da conferência dos trechos (etapa 4) e da chamada ao modelo (etapa 5).
- `tests/`: testes (pytest), um arquivo por assunto. O marcador `network` (`pytest -m network`) acessa o site publicado e fica de fora do `pytest` comum (`addopts` no `pyproject.toml`). `tests/fake_model.py` é o modelo falso: nenhum teste chama o modelo de verdade. `tests/settings.py` monta a configuração de teste, com chave de mentira.
- `.env.example`: variáveis esperadas, com `ALLOWED_ORIGIN` e `ANTHROPIC_API_KEY` (valor de mentira; `.env` fica fora do git). `README.md`, `CHANGELOG.md`, `todo.md`.

## Verificações

- Antes de dizer que está pronto, rode (todos sem argumentos, configurados no `pyproject.toml`):
  `uv run ruff format --check`, `uv run ruff check`, `uv run mypy` e `uv run pytest`.
- Rodar a API: `uv run uvicorn app.main:create_app --factory --reload` (precisa de `ALLOWED_ORIGIN` no ambiente ou no `.env`).
