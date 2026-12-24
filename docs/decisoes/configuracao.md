# Decisões de configuração

> Configuração, variáveis de ambiente, `create_app` e dependências. Cada decisão tem data. "Decisão do autor" marca o que veio do Enzo.

## 2026-12-23 — Python 3.15 fixado no `requires-python` (decisão do autor)

- `requires-python = "==3.15.*"`, com `uv` e `uv.lock` no git.
- Motivo: a Vercel aceita essa versão. Conferir de novo na etapa 11.

## 2026-12-23 — Configuração num módulo só, com `ALLOWED_ORIGIN` obrigatória (decisão do autor)

- `app/config.py`: `Settings` (pydantic-settings), `load_settings` e a dependência `SettingsDep`. Nenhuma outra parte do código lê o ambiente.
- `ALLOWED_ORIGIN` é a primeira variável obrigatória, o endereço do site que pode chamar a API.
- Se faltar, a API não liga. O erro (`ConfigError`) cita só o nome da variável, nunca o valor.

## 2026-12-23 — Validação de `ALLOWED_ORIGIN`

- O valor precisa ser origem `http(s)://host`, sem barra final e sem curinga (`*`). Valor fora disso também não liga a API.
- Motivo: o CORS compara a origem por igualdade; barra final ou curinga causariam liberação errada ou bloqueio silencioso.

## 2026-12-23 — `create_app` com configuração entregue por `Depends` (decisão do autor)

- `create_app(settings=None)` guarda a configuração em `app.state`, e as rotas a recebem por `SettingsDep`.
- Motivo: `settings=None` usa `load_settings()`, mas os testes passam uma configuração pronta sem tocar no ambiente.

## 2026-12-23 — API sobe por fábrica, sem `app` global

- Comando: `uvicorn app.main:create_app --factory`.
- Motivo: não existe `app` no nível do módulo, então importar `app.main` não lê o ambiente. Sem `ALLOWED_ORIGIN`, a falha aparece na partida, não no import.

## 2026-12-23 — `.env.example` versionado (decisão do autor)

- A regra `.env.*` do `.gitignore` foi ajustada para liberar só `.env.example`. `.env` segue ignorado.

## 2026-12-24 — httpx2 e uvicorn só em desenvolvimento (decisão do autor)

- `httpx` foi trocado por `httpx2`, que o `TestClient` do Starlette pede (o `httpx` gerava aviso de depreciação).
- `httpx2` e `uvicorn` ficam no grupo `dev`: a API em produção não usa nenhum dos dois. O `uvicorn` serve só para rodar localmente.
- Na etapa 11 (Vercel), conferir como a hospedagem inicia a API.
