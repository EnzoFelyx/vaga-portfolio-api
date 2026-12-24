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
- `app/config.py`: `Settings` (pydantic-settings), `load_settings` e a dependência `SettingsDep`. Configuração só aqui.
- `app/health/`: `router.py` e `schemas.py` de `GET /health`. Funcionalidade nova = pasta nova em `app/`.
- `app/errors/`: códigos fixos de erro e mensagens em pt-BR (`messages.py`), handlers (404, 405, 422, HTTP), middleware do 500 (`middleware.py`) e schema `{code, message}`.
- `.github/workflows/ci.yml`: CI no GitHub, com ruff, mypy e pytest em cada PR.
- `docs/decisoes/erros.md`: decisões de erros e CORS (etapa 2).
- `tests/`: testes (pytest), um arquivo por assunto.
- `.env.example`: variáveis esperadas (`.env` fica fora do git). `README.md`, `CHANGELOG.md`, `todo.md`.

## Verificações

- Antes de dizer que está pronto, rode (todos sem argumentos, configurados no `pyproject.toml`):
  `uv run ruff format --check`, `uv run ruff check`, `uv run mypy` e `uv run pytest`.
- Rodar a API: `uv run uvicorn app.main:create_app --factory --reload` (precisa de `ALLOWED_ORIGIN` no ambiente ou no `.env`).
