# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). Cada entrada cita o hash do commit.

## [Unreleased]

### Adicionado

- Projeto com `uv`, `requires-python` fixado em Python 3.15, `uv.lock` versionado e pastas `app/` e `tests/` (`1e4bc17`).
- Dependências de runtime: FastAPI, Pydantic e pydantic-settings; de desenvolvimento: httpx2 (para o `TestClient`), uvicorn (só para rodar localmente), ruff, mypy (strict, com plugin do Pydantic) e pytest, todos rodando sem argumentos (`1e4bc17`).
- Configuração em `app/config.py` com `ALLOWED_ORIGIN` obrigatória: sem ela a API não liga, e o erro cita só o nome da variável (`1e4bc17`).
- `create_app` em `app/main.py`, com a configuração entregue por `Depends` (`SettingsDep`) (`1e4bc17`).
- `GET /health`, com testes (`1e4bc17`).
- `.env.example` com as variáveis esperadas, liberado no `.gitignore`; `.env` continua ignorado (`1e4bc17`).
- README curto com instalação, execução e verificação (`1e4bc17`).
