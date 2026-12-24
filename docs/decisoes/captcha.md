# Decisões do captcha (etapa 10)

> Escolhas aprovadas pelo autor em 2026-12-24.

## Decisões do autor

- 2026-12-24 — O captcha é o **Turnstile da Cloudflare** (decisão do autor). Sem dependência nova: a conferência usa o `httpx2` que o projeto já tem.
- 2026-12-24 — `TURNSTILE_SECRET_KEY` (`SecretStr`, sem espaços nas pontas) é obrigatória fora de `development` e `test`: sem ela, ou vazia, a API não liga, e o erro cita o nome, inclusive quando a variável falta. Nesses dois ambientes, a falta desliga o captcha (decisão do autor).
- 2026-12-24 — `POST /analyses` aceita o campo opcional `captcha_token` (até 2.048 caracteres), sem cabeçalho novo no CORS (decisão do autor).
- 2026-12-24 — A conferência é `POST https://challenges.cloudflare.com/turnstile/v0/siteverify` em JSON, só com `secret` e `response` (sem `remoteip`: o IP não vai para a Cloudflare), com limite de 2 s (decisão do autor).
- 2026-12-24 — Válido exige `success` verdadeiro e `hostname` igual ao host de `ALLOWED_ORIGIN` (decisão do autor).
- 2026-12-24 — Código ausente, vazio, vencido, repetido, recusado ou de outro site: 403 `captcha_failed`, "Não consegui confirmar que você é uma pessoa. Recarregue a página e tente de novo." Código ausente ou vazio nem chama a Cloudflare (decisão do autor).
- 2026-12-24 — Cloudflare fora do ar (rede, tempo limite, 5xx, 429, resposta fora do formato, `internal-error`): a análise continua, com um aviso no log só com o tipo do problema; os limites por dia seguem valendo (decisão do autor).
- 2026-12-24 — Ordem em `create_analysis`: corpo, país, texto, captcha, contagem, IA. O país já vinha antes do texto desde a etapa 6; nenhum dos dois conta nem chama a IA. Pedido recusado no captcha não conta nem chama a IA (decisão do autor).

## Extra aprovado pelo autor em 2026-12-24

- **Chave nossa recusada** (`missing-input-secret` ou `invalid-input-secret`, com qualquer status HTTP): não libera. Responde 503 `model_unavailable` e grava um erro no log, sem a chave. Motivo: liberar deixaria o captcha desligado sem ninguém perceber.

## Implementação

- `app/captcha/verifier.py`: `Protocol` `CaptchaVerifier`, `TurnstileVerifier` (endereço constante `SITEVERIFY_URL`, trocável só pelo construtor, para os testes) e a dependência `CaptchaVerifierDep`.
- O verificador é criado em `create_app` e lido sem `getattr` com padrão: a falta dele com a chave configurada nunca vira "captcha desligado" em silêncio. Só a configuração decide (`Settings.captcha_secret()`).
- Recusa com status 4xx (menos 429) também é 403: tratá-la como queda da Cloudflare deixaria passar um código inventado.
- `MissingSettingsError` (antes `UsageSettingsError`) junta os nomes faltantes da contagem e do captcha numa só mensagem.
- Mesmo padrão de `app/usage/store.py`: `asyncio.timeout` e tempo limite do cliente, erro levantado fora do `except`.
- `captcha_token` é `SecretStr`: nunca aparece em `repr`, log nem erro. Mensagens e logs levam só o tipo do problema.
- Testes: `tests/fake_turnstile.py` (Cloudflare falsa por HTTP); `make_client` põe o verificador `None`, e os testes do captcha colocam o falso depois. O script de avaliação não passa pela rota e não muda.

## Limitações

- A Cloudflare pode levar cerca de 5 s para reconhecer um código repetido (documentação do Turnstile); nesse intervalo valem os limites por dia.
- O `hostname` precisa ser igual ao host de `ALLOWED_ORIGIN`: preview da Vercel ou outro domínio leva 403 sem pista no log.
- Com a Cloudflare fora do ar, o captcha pode ser contornado (aceito: os limites por dia seguem valendo).

## Para a tela do site (outro projeto)

- Avisar que a Cloudflare recebe dados técnicos do navegador.
- Liberar `https://challenges.cloudflare.com` em `script-src` e `frame-src` da CSP.
- Pedir um código novo a cada envio (vale 5 minutos e uma vez só).
- Mostrar uma mensagem para quem usa bloqueador.
