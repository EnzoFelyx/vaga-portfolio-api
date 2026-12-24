# vaga-portfolio-api

API que compara uma vaga com o portfólio e mostra a prova de cada requisito.

## Requisitos

- [uv](https://docs.astral.sh/uv/) (ele instala o Python 3.15 sozinho, se faltar)

## Instalar

```sh
uv sync
cp .env.example .env   # preencha ALLOWED_ORIGIN
```

## Configuração

| Variável | Obrigatória | Para quê |
| --- | --- | --- |
| `ALLOWED_ORIGIN` | sim | Endereço do site que pode chamar a API. Sem ela, a API não liga. |

## Rodar

```sh
uv run uvicorn app.main:create_app --factory --reload
```

Teste: `GET http://127.0.0.1:8000/health` responde `{"status": "ok"}`.

## Erros

Todo erro sai em JSON no formato único `{"code": "...", "message": "..."}`, com a mensagem em pt-BR. O site traduz pelo `code`. O 422 nunca devolve o texto enviado.

| `code` | Status | Quando |
| --- | --- | --- |
| `not_found` | 404 | Rota inexistente |
| `method_not_allowed` | 405 | Método não permitido na rota |
| `invalid_request` | 422 | Dados enviados inválidos |
| `request_failed` | outros 4xx/5xx do framework | Pedido que não pôde ser atendido |
| `internal_error` | 500 | Falha inesperada (sem detalhe interno) |

Na falha inesperada, a API grava uma linha só: `Falha inesperada: <TipoDoErro> em <MÉTODO> <caminho>`. Não grava a mensagem do erro, o traceback, a query nem o corpo do pedido. A linha de acesso do próprio uvicorn, em todo pedido, mostra a URL com a query: não mande texto da vaga nem dado pessoal na URL.

## CORS

Só a origem de `ALLOWED_ORIGIN` (em produção, `https://enzofelyx-dev.vercel.app`) passa. Outra origem recebe o pré-voo recusado (400 com texto simples, a única resposta fora do formato único; o navegador não lê esse corpo), sem cabeçalhos CORS.

## Verificar

Também rodam em cada PR, pelo GitHub Actions (`.github/workflows/ci.yml`).

```sh
uv run ruff format --check
uv run ruff check
uv run mypy
uv run pytest
```
