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
| `text_too_long` | 422 | Texto da vaga acima de 10.000 caracteres |
| `text_too_short` | 422 | Texto da vaga com menos de 50 caracteres, sem contar espaços nas pontas nem caracteres invisíveis |
| `request_failed` | outros 4xx/5xx do framework | Pedido que não pôde ser atendido |
| `internal_error` | 500 | Falha inesperada (sem detalhe interno) |

Na falha inesperada, a API grava uma linha só: `Falha inesperada: <TipoDoErro> em <MÉTODO> <caminho>`. Não grava a mensagem do erro, o traceback, a query nem o corpo do pedido. A linha de acesso do próprio uvicorn, em todo pedido, mostra a URL com a query: não mande texto da vaga nem dado pessoal na URL.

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

## Verificar

Também rodam em cada PR, pelo GitHub Actions (`.github/workflows/ci.yml`).

```sh
uv run ruff format --check
uv run ruff check
uv run mypy
uv run pytest
```
