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
- Módulo de erros em `app/errors/`, com códigos fixos (`not_found`, `method_not_allowed`, `invalid_request`, `request_failed`, `internal_error`) e mensagens em pt-BR; o site traduz pelo `code` (`0b8c2c7`).
- Formato único de erro `{code, message}` para 404, 405, 422, 500 e os demais erros HTTP (`0b8c2c7`).
- 422 sem `input` nem `ctx`: a resposta não repete o texto enviado (`0b8c2c7`).
- 500 sem detalhe interno, por middleware ASGI puro dentro do CORS (sem relançar a exceção): o log registra só o tipo do erro, o método e o caminho, sem mensagem, traceback nem corpo do pedido; se a resposta já tinha começado, levanta um erro genérico sem a mensagem original (`0b8c2c7`).
- Teste com o uvicorn de verdade em subprocesso, que confere que a mensagem do erro e o traceback não aparecem no log (`0b8c2c7`).
- CORS liberado só para a origem de `ALLOWED_ORIGIN` (`0b8c2c7`).
- Workflow `.github/workflows/ci.yml`, que roda `ruff format --check`, `ruff check`, `mypy` e `pytest` em cada PR, com cache do `uv` e Python 3.15 instalado pelo próprio `uv` (`0b8c2c7`).
- README com a seção de erros e de CORS (`0b8c2c7`).
