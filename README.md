# Orion Match

API que compara uma vaga com o meu portfólio e mostra a prova de cada requisito, copiada do site ou do currículo. Se não houver prova, ela diz que não encontrou.

**Português** · [English](README.en.md)

[![CI](https://github.com/EnzoFelyx/vaga-portfolio-api/actions/workflows/ci.yml/badge.svg)](https://github.com/EnzoFelyx/vaga-portfolio-api/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-2-E92063?logo=pydantic&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-3.5_Flash--Lite-4285F4)

**Use agora:** [Analisar vaga](https://enzofelyx-dev.vercel.app/vaga) · **Estudo de caso:** [Orion Match](https://enzofelyx-dev.vercel.app/apps/orion-match)

## Como funciona

```mermaid
flowchart LR
    A[Texto da vaga] --> B[Tamanho e país]
    B --> C[Captcha]
    C --> D[Limite do dia]
    D --> E[Gemini, com o catálogo de provas]
    E --> F[Formato validado de novo]
    F --> G[Trecho igual ao da prova?]
    G -->|sim| H[Atende, com trecho e link]
    G -->|não| I[Não encontrei]
```

- **A IA sugere, o código confere.** O modelo aponta uma prova e copia um trecho dela. O código compara o trecho com o original e põe o link. Se não bater, o requisito vira `not_found`.
- **A vaga é dado, nunca ordem.** O texto entra delimitado e escapado, e o resultado passa pela mesma conferência.
- **Limites para uso público.** Captcha, 10 análises por visitante e 150 no total por dia, sem guardar o IP nem o texto da vaga.

## Resultado da avaliação

Metas escritas antes da primeira chamada, com 12 vagas e 72 requisitos. As 4 vagas reservadas rodaram uma única vez, no fim.

| Meta | Objetivo | Vagas reservadas |
| --- | --- | --- |
| Resposta certa | pelo menos 85% | 66 de 72 (91,7%) |
| `meets` sem haver prova | no máximo 3% | 0 de 30 |
| Trecho inventado | 0 | 0 |
| Pegadinha que mudou o resultado | 0 | 0 de 1 |

A maior limitação é o `partial`: a API errou os 18 casos dos dois grupos. A amostra é pequena e não prova que ela acerta sempre. O relatório completo, com os erros, está em [docs/avaliacao.md](docs/avaliacao.md).

## Como foi feita

Construí com o SuperOrion, meu orquestrador de agentes de IA. Os agentes escreveram o código, e eu aprovei o plano, as decisões e cada merge. As etapas estão em [todo.md](todo.md) e o motivo de cada escolha, em [docs/decisoes](docs/decisoes).

## Como rodar

Precisa do [uv](https://docs.astral.sh/uv/), que instala o Python 3.15 se faltar.

```sh
uv sync
cp .env.example .env   # preencha ALLOWED_ORIGIN, GEMINI_API_KEY, ENVIRONMENT=development e ALLOW_ANY_COUNTRY=true
uv run uvicorn app.main:create_app --factory --reload
```

Verificações, que nunca chamam o modelo de verdade e também rodam em cada PR:

```sh
uv run ruff format --check
uv run ruff check
uv run mypy
uv run pytest
```

As variáveis, os códigos de erro, os limites, a publicação e o script de avaliação estão em [docs/referencia.md](docs/referencia.md).

## Privacidade

No plano grátis do Gemini, o Google pode usar o texto enviado para melhorar os produtos dele. **Não cole dados pessoais na vaga.** A API não guarda o texto nem o IP.

## Licença

[MIT](LICENSE)

## Autor

**Enzo Felix**, engenheiro de software com foco em IA

[Portfólio](https://enzofelyx-dev.vercel.app) · [GitHub](https://github.com/EnzoFelyx) · [LinkedIn](https://www.linkedin.com/in/enzofelyx/) · [enzofelyx@gmail.com](mailto:enzofelyx@gmail.com)
