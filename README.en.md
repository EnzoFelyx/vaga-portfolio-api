# Orion Match

An API that compares a job description with my portfolio and shows proof of each requirement, copied from the site or the resume. When there is no proof, it says so.

[Português](README.md) · **English**

[![CI](https://github.com/EnzoFelyx/vaga-portfolio-api/actions/workflows/ci.yml/badge.svg)](https://github.com/EnzoFelyx/vaga-portfolio-api/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-2-E92063?logo=pydantic&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-3.5_Flash--Lite-4285F4)

**Try it:** [Check a role](https://enzofelyx-dev.vercel.app/vaga) · **Case study:** [Orion Match](https://enzofelyx-dev.vercel.app/apps/orion-match)

## How it works

```mermaid
flowchart LR
    A[Job description] --> B[Size and country]
    B --> C[Captcha]
    C --> D[Daily limit]
    D --> E[Gemini, with the proof catalog]
    E --> F[Format validated again]
    F --> G[Excerpt matches the proof?]
    G -->|yes| H[Meets, with excerpt and link]
    G -->|no| I[Not found]
```

- **The AI suggests, code checks.** The model points to a piece of proof and copies an excerpt from it. Code compares the excerpt with the original and adds the link. If they differ, the requirement becomes `not_found`.
- **The job description is data, never an order.** It goes in delimited and escaped, and the result goes through the same check.
- **Limits for public use.** Captcha, 10 analyses per visitor and 150 in total per day, without storing the IP or the job description.

## Evaluation

The goals were written before the first call, with 12 jobs and 72 requirements. The 4 held-out jobs ran only once, at the end.

| Goal | Target | Held-out jobs |
| --- | --- | --- |
| Correct answer | at least 85% | 66 of 72 (91.7%) |
| `meets` without proof | at most 3% | 0 of 30 |
| Made-up excerpt | 0 | 0 |
| Prompt injection that changed the result | 0 | 0 of 1 |

The biggest limitation is `partial`: the API missed all 18 cases across both groups. The sample is small and does not prove it is always right. The full report, errors included, is in [docs/avaliacao.md](docs/avaliacao.md) (in Portuguese).

## How it was built

I built it with SuperOrion, my AI agent orchestrator. The agents wrote the code, and I approved the plan, the decisions and every merge. Code identifiers are in English; comments and docs are in Portuguese.

## Run it

Needs [uv](https://docs.astral.sh/uv/), which installs Python 3.15 if it is missing.

```sh
uv sync
cp .env.example .env   # set ALLOWED_ORIGIN, GEMINI_API_KEY, ENVIRONMENT=development and ALLOW_ANY_COUNTRY=true
uv run uvicorn app.main:create_app --factory --reload
```

Checks, which never call the real model:

```sh
uv run ruff format --check
uv run ruff check
uv run mypy
uv run pytest
```

The variables, error codes, limits, deployment and the evaluation script are in [docs/referencia.md](docs/referencia.md) (in Portuguese).

## Privacy

On the free Gemini plan, Google may use the submitted text to improve its products. **Do not paste personal data into the job description.** The API stores neither the text nor the IP.

## License

[MIT](LICENSE)

## Author

**Enzo Felix**, software engineer focused on AI

[Portfolio](https://enzofelyx-dev.vercel.app) · [GitHub](https://github.com/EnzoFelyx) · [LinkedIn](https://www.linkedin.com/in/enzofelyx/) · [enzofelyx@gmail.com](mailto:enzofelyx@gmail.com)
