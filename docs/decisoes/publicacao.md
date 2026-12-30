# Decisões da publicação (etapa 11)

> Escolhas aprovadas pelo autor em 2026-12-24.

## Vercel

- 2026-12-24 — A API é um projeto próprio na Vercel, no plano grátis, separado do site. A Vercel aceita o Python 3.15 e instala pelo `uv.lock` (documentação conferida em 2026-12-24).
- 2026-12-24 — Ponto de entrada em `app/asgi.py`, com `tool.vercel.entrypoint` no `pyproject.toml`: a Vercel exige uma variável `app` pronta, e o resto do projeto segue com `create_app`.
- 2026-12-24 — `vercel.json`:
  - região `iad1` (Virgínia, EUA), a mesma do banco da Upstash;
  - `maxDuration` de 70 s, acima do pior caso (60 s da IA, 2 s do captcha e 2 s da contagem). Se a Vercel cortasse antes, a pessoa veria o erro dela no lugar do nosso;
  - testes, avaliação, scripts e documentos ficam fora do pacote;
  - só a `main` publica. As prévias de PR ficam desligadas: elas falhariam sem as variáveis de produção, e o captcha e o CORS só aceitam o site publicado.

## Upstash

- 2026-12-24 — O banco grátis é apagado após cerca de 30 dias sem pedido, com avisos por e-mail antes (FAQ da Upstash). O workflow semanal ganhou a tarefa `keep-redis-alive`, que chama `GET /analyses/availability`: a rota lê a contagem, sem IA e sem gastar limite. Fica desligada até existir a variável `API_URL` no repositório.
- Lacuna: se a leitura do Redis falhar, a rota responde "disponível" mesmo assim, então a tarefa não avisa que o banco sumiu. O aviso fica no log da API.

## Limite extra no firewall da Vercel

- 2026-12-24 — Recomendado: uma regra, a única que o plano grátis permite, no painel do projeto (Firewall > Configure > New Rule): caminho que começa com `/analyses`, limite de 30 pedidos por minuto por IP, resposta 429. Barra rajadas antes de a API rodar; os limites por dia continuam na API.
- A resposta da regra sai sem os cabeçalhos do CORS, então o site mostra o erro de conexão, e não o de limite. Aceitável: ninguém chega a 30 pedidos por minuto usando a tela.

## Conferido sem publicar

- `vercel build` (CLI 69.10.0) terminou com o Python 3.15 e sem dependência de desenvolvimento no pacote (86 MB de um limite de 500 MB).
- O pacote gerado, ligado com chaves de mentira, respondeu certo em `/health`, na disponibilidade (Brasil e Alemanha), com texto vazio (422), sem captcha (403) e no pré-voo do CORS.

## Conferido no ar (etapa 12)

- 2026-12-24 — API publicada pelo autor em `https://vaga-portfolio-api.vercel.app`, com as seis variáveis de produção. A página `/vaga` do site foi aberta no mesmo dia.
- Regra "Limite da analise" criada no firewall, como recomendado acima, e variável `API_URL` cadastrada no GitHub. O workflow semanal rodou à mão e as duas tarefas passaram.
- Limite do `gemini-3.5-flash-lite` no AI Studio: 500 chamadas por dia, acima das 450 do pior caso (150 análises com 3 tentativas). O teto de 150 continua.
- Sem gastar a IA: `/health` 200; texto curto 422 `text_too_short`; sem captcha e com captcha inventado 403 `captcha_failed`; rota inexistente 404. Um `x-vercel-ip-country: DE` enviado pelo cliente foi ignorado: a Vercel sobrescreve o cabeçalho.
- Primeira análise de verdade, feita pelo autor na página: 5 requisitos com prova e 2 "Não encontrei". No log, captcha, contagem no Redis e Gemini responderam sem aviso nem erro (6,4 s na IA).
- 2026-12-30 — `x-vercel-forwarded-for` e `x-real-ip`: a [documentação da Vercel](https://vercel.com/docs/headers/request-headers) diz que os dois são idênticos ao `x-forwarded-for`, que ela sobrescreve para impedir IP forjado. A API responde direto pela Vercel, sem proxy na frente, então o código fica como está. Não foi medido no ar: nenhuma rota mostra o IP lido, e forjar o cabeçalho só teria efeito visível numa análise com captcha.
- Ainda não conferido no ar: o cabeçalho do CORS (a página funciona, mas não foi medido à parte), o 429 da regra do firewall e o bloqueio a partir de um país real da lista.

## Repositório público

- 2026-12-24 — Repositório aberto, com licença MIT e README em português e inglês (decisão do autor). Antes, os arquivos, os 51 commits e os textos dos PRs foram conferidos: nenhum segredo, e o `.env` nunca entrou no git. O briefing diz "privado por enquanto"; esta decisão o substitui.
