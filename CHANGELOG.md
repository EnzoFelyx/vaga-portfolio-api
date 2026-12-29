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
- Schemas Pydantic do `evidence.json` e do catálogo, com `id` único, `source` (`site` ou `resume`), `url` completa e `pt` e `en` opcionais por item; item sem nenhum dos dois idiomas é inválido (`0eaba9a`).
- Divisor do currículo em provas (`app/catalog/resume.py`): junta linhas quebradas, usa a seção (e o cargo, na experiência) como título e deixa de fora o cabeçalho com nome, cidade e contatos (`0eaba9a`).
- Script `scripts/generate_catalog.py` que gera `app/catalog/catalog.json` com saída estável; baixa do site por padrão e aceita `--sources <pasta>`; falha se achar e-mail no catálogo, inclusive quebrado em linhas ou com espaço junto do `@`, mas aceita nome de pacote com escopo como `@expo/ui` (`0eaba9a`).
- `app/catalog/catalog.json` gerado com `--sources .fontes`: provas do site e dos dois currículos, com o local (por exemplo "Remoto") no título das provas de experiência (`0eaba9a`).
- Testes do catálogo sem total fixo e sem ler `.fontes/`: conferem propriedades e testam a saída estável com fontes pequenas e inventadas (`tests/pdf_samples.py`), também no GitHub Actions (`0eaba9a`).
- Carregador do catálogo (`app/catalog/loader.py`): `create_app` valida o catálogo ao ligar e recusa ligar com arquivo ausente, corrompido ou com `id` repetido, dizendo o problema (`0eaba9a`).
- Conferência semanal: comparação pura por `id` (`app/catalog/compare.py`), teste de rede com o marcador `network` (fora do `pytest` comum) e workflow `.github/workflows/catalog-check.yml`, toda segunda às 12h UTC e à mão (`0eaba9a`).
- `pypdf` como dependência de desenvolvimento, para ler os currículos em PDF (`0eaba9a`).
- Contrato da análise em `app/analysis/schemas.py`: entrada com `text` (de 50 a 10.000 caracteres) e `language` (`pt` ou `en`), e saída com requisito, status (`meets`, `partial`, `not_found`), trecho e link (`93beb1a`).
- Erros `text_too_long` e `text_too_short` no formato único, com o limite na mensagem e sem repetir o texto enviado (`93beb1a`).
- Schema fechado da resposta do modelo, `Protocol` do cliente entregue por `Depends` e modelo falso para os testes (`93beb1a`).
- Conferência dos trechos (`app/analysis/verify.py`): trecho que não está na prova citada vira `not_found`, e o link vem sempre do catálogo (`93beb1a`).
- Rota `POST /analyses` (`app/analysis/router.py`): recebe a vaga e o `language`, monta o pedido com o catálogo do idioma e devolve os requisitos com status, trecho e link, só com trechos conferidos (`8e7f5c8`).
- Chamada real ao modelo `claude-haiku-5-5` pelo SDK oficial `anthropic`, dependência de produção: cliente assíncrono criado ao ligar a API e fechado ao desligar, saída em JSON schema validada de novo e limite de 60 s no total, contando as novas tentativas (`8e7f5c8`).
- Pedido ao modelo (`app/analysis/prompt.py`): instruções fixas e catálogo do idioma em ordem estável, com cache; a vaga vai no fim, delimitada, escapada e tratada como dado (`8e7f5c8`).
- Configuração de `ANTHROPIC_API_KEY` (obrigatória, e o erro cita só o nome da variável) e `ANTHROPIC_MODEL` (padrão `claude-haiku-5-5`) (`8e7f5c8`).
- Erros `model_timeout` (504), `model_invalid_response` (502) e `model_unavailable` (503), no formato único e com mensagem em pt-BR (`8e7f5c8`).
- Log de cada chamada ao modelo com tokens, custo estimado e duração, também quando a resposta é descartada, sem texto da vaga, resposta, chave nem corpo do erro do provedor. Preços em `app/analysis/pricing.py` (`8e7f5c8`).
- Testes da análise sem rede e sem chave de verdade, com modelo falso e transporte falso (`httpx2.MockTransport`) (`8e7f5c8`).
- Bloqueio por país (`app/region/`): quem está no Espaço Econômico Europeu, na Suíça ou no Reino Unido recebe 403 `region_not_available`, sem nenhum pedido ao modelo. País ausente ou inválido também é bloqueado (`b1a9672`).
- Rota `GET /analyses/availability`, para o site avisar antes de a pessoa colar a vaga (`b1a9672`).
- Configuração de `ENVIRONMENT` e `ALLOW_ANY_COUNTRY`, para liberar o país só em ambiente local (`b1a9672`).

- Avaliação da análise (`evaluation/` e `scripts/evaluate.py`): roda as vagas de teste contra o modelo, grava cada chamada na hora, continua de onde parou, não mistura versões e recusa repetir as vagas reservadas; pontuação pelas metas, comparação da pegadinha, ligação manual em `links.json` e relatório em Markdown. Testada só com modelo falso (`6f9b823`).
- `DailyQuotaExhaustedError`, `check_model_text` e `THINKING_LEVEL`, peças da API reaproveitadas pela avaliação; a rota responde igual (`6f9b823`).
- Avaliação com o Gemini: respostas e relatórios das 8 vagas de ajuste (`16f363b`) e das 4 reservadas (`305b869`), com as quatro metas atingidas nos dois grupos. Relatório em `docs/avaliacao.md`, com o limite do status `partial`.
- Registro do teste de duas regras de `partial` nas instruções, descartado (`9f4cb7b`).
- Limite de 10 análises por visitante e de 150 no total por dia, com contagem no Redis da Upstash por REST. O visitante é o IP (com HMAC de dia + IP, sem IP em log). O dia vira à meia-noite de America/Los_Angeles, com função pura da regra dos EUA (`3a113a4`).
- Corpo acima de 128 KB recebe 413 `body_too_large`, por middleware ASGI puro dentro do CORS (`3a113a4`).
- Variáveis `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` e `USAGE_HMAC_SECRET`, obrigatórias fora de ambiente local (`3a113a4`).
- Testes de integração em `tests/integration/`, com o uvicorn de verdade, IA falsa e Redis falso por HTTP, no `pytest` comum (`3a113a4`).
- Captcha Cloudflare Turnstile em `POST /analyses` (`app/captcha/`): campo opcional `captcha_token` (até 2048 caracteres), conferido no `siteverify` só com `secret` e `response`, com limite de 2 s e com o hostname igual ao host de `ALLOWED_ORIGIN` (`52b6500`).
- Variável `TURNSTILE_SECRET_KEY`, obrigatória fora de `development` e `test`; em `development` e `test`, sem ela o captcha fica desligado (`52b6500`).
- Erro `captcha_failed` (403), com a mensagem em pt-BR para recarregar a página (`52b6500`).
- Falha da Cloudflare (rede, tempo limite, 5xx, 429 ou resposta fora do formato) não derruba a análise: fica um aviso no log só com o tipo do problema, e os limites por dia seguem valendo (`52b6500`).
- Testes do captcha com a Cloudflare falsa por HTTP (`tests/fake_turnstile.py`), unitários e de integração com o uvicorn (`52b6500`).
- Ponto de entrada da Vercel em `app/asgi.py` e `vercel.json`: região na Virgínia, até 70 s por pedido, pacote sem testes nem documentos e publicação só pela `main` (`b6efa40`).
- Tarefa semanal que lê a contagem pela API no ar, para a Upstash não apagar o banco grátis; desligada até existir a variável `API_URL` no repositório (`b6efa40`).
- Testes do ponto de entrada em produção: liga com todas as variáveis e recusa ligar sem cada uma delas (`b6efa40`).
- API publicada em `https://vaga-portfolio-api.vercel.app`, com a regra de limite no firewall e a chamada semanal ligadas. O que foi conferido no ar está em `docs/decisoes/publicacao.md`.
- 24 provas do próprio projeto no catálogo, da página `/apps/vaga-x-portfolio` do site: agora a análise encontra Python e FastAPI (`db96455`).
- README novo, com o link para usar, o diagrama e o resultado da avaliação, versão em inglês e licença MIT, para abrir o repositório.

### Corrigido

- Passos da candidatura, como enviar o currículo ou checar o e-mail, não saem mais como requisito da vaga (`aa3b943`).
- A análise insiste mais quando o Gemini está sobrecarregado: até 5 tentativas (eram 3), com esperas que dobram de 2 a 16 s, dentro dos mesmos 60 s (`d7dbe02`).

### Alterado

- Provas do SuperOrion no catálogo com o funcionamento atual: um agente principal, e os outros só quando a etapa pede (`69be4e6`).
- Provas do Orion Match no catálogo com os resultados medidos da página nova (`14c14a5`).
- Provas do SuperOrion no catálogo com a medição em etapas grandes: 9 de 9 execuções certas, contra 7 de 9 do Claude Code sozinho (`99f42f1`).
- Provas do SuperOrion no catálogo com os currículos novos (11 de 11 tarefas) e a busca só em projetos da mesma área (`f481c7b`).
- Prova da avaliação do SuperOrion no catálogo passa de "7 de 7" para "11 de 11", como no site (`da744dd`).
- Catálogo com 195 provas: entram os projetos independentes na experiência do Sobre, e saem "desktop" e "estudo como levar IA para produção" (`d60ff21`).
- Provas da formatura na FATEC com o ano certo, 2024 (`a7d47fa`).
- Catálogo com 191 provas (eram 219): saem os trechos cortados dos estudos de caso do site (`2c9283b`).
- README em PT com o mesmo tamanho e as mesmas seções do EN, os dois com privacidade e autor. A referência para rodar e operar a API foi para `docs/referencia.md` (`cbb1b47`).
- O projeto passa a se chamar Orion Match. As 24 provas dele no catálogo têm o nome e o endereço novos (`/apps/orion-match`), e os READMEs também (`ed22abe`). O repositório e o endereço da API não mudam.
- Catálogo com 219 provas (eram 213): entram a avaliação do SuperOrion, o Orion Match como projeto feito com ele e os currículos novos, com Python, FastAPI e OpenTelemetry (`ad754d1`).
- A análise usa o Gemini no plano grátis (`gemini-3.5-flash-lite`, SDK `google-genai`) no lugar do Claude Haiku 5.5. `GEMINI_API_KEY` e `GEMINI_MODEL` substituem `ANTHROPIC_API_KEY` e `ANTHROPIC_MODEL` (`b1a9672`).
- O pedido vai com `store=False`, e a API não insiste quando a cota do dia acabou (`b1a9672`).
- O log de cada chamada mostra os tokens de raciocínio e não tem mais custo (`b1a9672`).
- README com o aviso de que o Google pode usar o texto da vaga no plano grátis (`b1a9672`).
- Análise acima do limite do visitante ou do dia: 429 `rate_limited` e 503 `daily_limit_reached`. `DailyQuotaExhaustedError` ganhou o mesmo código (`3a113a4`).
- `GET /analyses/availability` ganhou o campo `reason` (`"region"`, `"daily_limit"` ou nulo) (`3a113a4`).
- Falha da contagem não derruba a análise: fica um aviso no log só com o tipo do erro (`3a113a4`).
- `MissingSettingsError` substitui `UsageSettingsError` e junta os nomes faltantes da contagem e do captcha no erro de configuração (`52b6500`).
- Ordem em `create_analysis`: corpo, país, texto, captcha, contagem e IA. Pedido recusado no captcha não conta nem chama a IA (`52b6500`).

### Removido

- Dependência `anthropic` e `app/analysis/pricing.py` (`b1a9672`).
