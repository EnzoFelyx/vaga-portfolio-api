# Decisões de erros e CORS

> Formato de erro da API, handlers e CORS (etapa 2). Cada decisão tem data. "Decisão do autor" marca o que o Enzo decidiu; "aprovado pelo autor", o que foi proposto a ele e aprovado.

## 2026-12-24 — Formato único `{code, message}`, com mensagens em pt-BR (decisão do autor)

- Pedido do `todo.md`: módulo de mensagens em pt-BR com `code` fixos (sem i18n, sem tema), usado por todos os handlers; o site traduz pelo `code`.
- Todo erro (404, 405, 422, 500 e outros HTTP) sai como `ErrorResponse` com `code` e `message`.

## 2026-12-24 — Nomes dos `code` (aprovado pelo autor em 2026-12-24)

- `ErrorCode` (StrEnum em `app/errors/messages.py`): `not_found`, `method_not_allowed`, `invalid_request`, `request_failed`, `internal_error`. Mensagens em `ERROR_MESSAGES`.
- O site depende dos nomes: não renomear.

## 2026-12-24 — 422 sem o texto enviado (decisão do autor)

- O handler descarta `detail`, `input`, `ctx` e `loc`; só `invalid_request`.

## 2026-12-24 — 500 sem detalhe interno (decisão do autor)

- Resposta só com `internal_error`, sem detalhe interno. O log não pode ter o corpo do pedido.

## 2026-12-24 — 500 por middleware ASGI, não por handler de `Exception` (correção pedida pelo autor)

- O Starlette relança a exceção depois do handler de `Exception`, e o uvicorn gravava o traceback inteiro, com a mensagem do erro (que pode ter o texto da vaga).
- `UnexpectedErrorMiddleware` (`app/errors/middleware.py`) é ASGI puro (sem `BaseHTTPMiddleware`) e fica dentro do `CORSMiddleware`. Captura a falha, registra e responde o 500 no formato único, sem relançar. O `CORSMiddleware` cuida dos cabeçalhos CORS e do `Vary` do 500.
- Se a resposta já tinha começado, registra do mesmo jeito e levanta `RuntimeError` genérico com `from None`, sem a mensagem original.
- Log real: `Falha inesperada: <TipoDoErro> em <MÉTODO> <caminho>`. Sem mensagem do erro, sem traceback, sem query e sem corpo. A linha de acesso do uvicorn, à parte, mostra a URL com a query.
- Método e caminho no log: diferença do plano mostrada ao autor, mantida no merge aprovado por ele em 2026-12-24.
- Teste com o uvicorn de verdade em subprocesso (`tests/test_uvicorn_log.py`) confere que nem o texto nem o traceback aparecem no log.

## 2026-12-24 — `detail` de `HTTPException` nunca sai (aprovado pelo autor em 2026-12-24)

- Outros status HTTP viram `request_failed`; os `headers` do erro (ex.: `Allow` no 405) são mantidos.

## 2026-12-24 — CORS só para `ALLOWED_ORIGIN` (decisão do autor)

- Em produção: `https://enzofelyx-dev.vercel.app`.

## 2026-12-24 — Métodos e cabeçalhos do CORS (aprovado pelo autor em 2026-12-24)

- `GET` e `POST`, e o cabeçalho `Content-Type`. Ajustar quando as rotas existirem.

## 2026-12-24 — Texto do pré-voo recusado (aprovado pelo autor em 2026-12-24)

- Origem negada no pré-voo: 400 com texto simples do Starlette ("Disallowed CORS origin"), fora do formato único. O navegador não lê esse corpo.
