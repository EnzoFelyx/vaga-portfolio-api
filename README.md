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

## Verificar

```sh
uv run ruff format --check
uv run ruff check
uv run mypy
uv run pytest
```
