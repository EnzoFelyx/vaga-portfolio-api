# todo — vaga-portfolio-api

| Etapa | Status |
| --- | --- |
| 1. Projeto e rota de saúde | concluída |
| 2. Erros e testes no GitHub | concluída |
| 3. Catálogo de provas | concluída |
| 4. Análise da vaga: contrato e conferência dos trechos | concluída |
| 5. Análise da vaga: chamada ao modelo e rota | concluída |
| 6. Troca para o Gemini grátis e bloqueio por país | concluída |
| 7. Avaliação: script | concluída |
| 8. Avaliação: rodada com o Gemini | concluída |
| 9. Publicação: proteção e testes de integração | concluída |
| 10. Captcha na API | concluída |
| 11. Publicação: preparação | concluída |
| 12. Publicação: API no ar | concluída |

## Etapa 1 — Projeto e rota de saúde
Branch: `chore/project-setup`
- [x] Criar o projeto com `uv`, `requires-python` fixado em Python 3.15 (a Vercel aceita, conferido na documentação dela em 2026-12-24), `uv.lock` no git e pastas por funcionalidade (`app/`, `tests/`).
- [x] Instalar FastAPI, Pydantic, `pydantic-settings` e `httpx` (para o `TestClient`), mais `ruff`, `mypy` e `pytest` como dependências de desenvolvimento, e configurar no `pyproject.toml` o ruff, o mypy em `strict` com `files` e o pytest, para rodarem sem argumentos.
- [x] Criar o módulo de configuração lido do ambiente com `pydantic-settings`, num lugar só. A primeira variável obrigatória é `ALLOWED_ORIGIN`, o endereço do site que pode chamar a API. Se faltar, a API não liga e o erro diz só o nome da variável, sem mostrar valores. Incluir `.env.example`, liberar esse arquivo no `.gitignore` (a regra `.env.*` o esconde) e confirmar que `.env` continua ignorado.
- [x] Criar `create_app` em `app/main.py`, entregando a configuração por `Depends`.
- [x] Criar `GET /health` (`router.py` e `schemas.py`) com teste, e teste da configuração com variável obrigatória faltando.
- [x] Escrever o README curto (como instalar, rodar e verificar) e o `CHANGELOG.md`, e atualizar o `CLAUDE.md` com o mapa dos arquivos e os comandos de verificação.
- [x] Rodar `uv run ruff format --check`, `uv run ruff check`, `uv run mypy` e `uv run pytest`.
Pronto quando: as quatro verificações passam, `GET /health` responde 200 com a API ligada, e a API recusa ligar sem `ALLOWED_ORIGIN`, citando o nome dela.

## Etapa 2 — Erros e testes no GitHub
Branch: `feat/error-format`
- [x] Criar o módulo com as mensagens de erro em pt-BR e os `code` fixos (sem i18n, sem tema), usado por todos os handlers. O site traduz pelo `code`.
- [x] Criar o schema do erro único (`code` e `message`) e o handler de rota inexistente (404) e de método não permitido (405), com testes.
- [x] Criar o handler do 422 que devolve só `code` e `message`, sem repetir o texto enviado (nem `input`, nem `ctx`), com teste que envia um texto reconhecível e confere que ele não volta na resposta.
- [x] Criar o handler de falha inesperada (500) sem detalhe interno, registrando só o tipo do erro (sem corpo do pedido), com teste.
- [x] Configurar o CORS só para a origem de `ALLOWED_ORIGIN` (em produção, `https://enzofelyx-dev.vercel.app`), com testes de pré-voo para essa origem (permitida) e para outra (negada).
- [x] Criar o workflow do GitHub Actions que roda `ruff format --check`, `ruff check`, `mypy` e `pytest` em cada PR, com cache do `uv` e o Python 3.15 instalado pelo próprio `uv`.
- [x] Rodar as quatro verificações, atualizar o README, o `CHANGELOG.md` e o `todo.md`, e conferir o workflow verde no PR.
Pronto quando: todo erro da API sai no formato único em pt-BR, o 422 não devolve o texto enviado, só a origem do site passa no CORS e as quatro verificações passam no GitHub.

## Etapa 3 — Catálogo de provas
Branch: `feat/proof-catalog`

Escolhas aprovadas pelo autor em 2026-12-24:
- Fontes: `https://enzofelyx-dev.vercel.app/evidence.json` (gerado pelo site) e os dois currículos publicados, `/curriculo-enzo-felix.pdf` (pt) e `/resume-enzo-felix.pdf` (en). As páginas do site não servem: o HTML vem sem o texto, e endereço que não existe também responde 200.
- Formato do `evidence.json`: `{"version": 1, "items": [{"id", "path", "pt": {"title", "text"}, "en": {"title", "text"}}]}`. O `path` é o caminho da página (`/sobre`).
- Catálogo: um JSON só, em português e inglês, guardado no repositório. O pedido ao modelo levará só um idioma.
- Leitura do PDF com `pypdf`, dependência de desenvolvimento: a API no ar não lê PDF nem acessa o site.
- Aviso de prova que sumiu: uma vez por semana no GitHub Actions e à mão, fora dos PRs.

Nesta etapa os agentes não têm acesso ao site. As três fontes já estão baixadas em `.fontes/` (fora do git): use essa pasta para gerar o catálogo de verdade.

- [x] Criar os schemas Pydantic do `evidence.json` (recusa versão desconhecida) e do catálogo: `id` único, `source` (`site` ou `resume`), `url` completa e, por idioma, `title` e `text`, com `pt` ou `en` opcional, porque os itens do currículo existem num idioma só. Um item sem nenhum dos dois idiomas é inválido.
- [x] Criar a função pura que divide o texto do currículo em provas: junta as linhas quebradas, usa a seção (e o cargo, na experiência) como título e deixa de fora o cabeçalho com nome, cidade e contatos. Testar com um currículo inventado, nos dois idiomas.
- [x] Criar o script que gera `app/catalog/catalog.json` a partir das fontes, com saída estável (mesma entrada, mesmo arquivo). Por padrão baixa do site; com `--sources <pasta>` lê os arquivos da pasta. Nenhum e-mail pode sair no catálogo: se achar um, o script falha.
- [x] Gerar o catálogo com `--sources .fontes` e conferir que os 153 itens do site e as provas dos dois currículos estão nele.
- [x] Criar o carregador na API: valida uma vez ao ligar e recusa ligar com arquivo ausente, corrompido ou com `id` repetido, dizendo qual é o problema. Testar cada caso.
- [x] Criar a conferência semanal: compara o catálogo com as fontes atuais e lista o que sumiu ou mudou, pelo `id`. A comparação é uma função pura, testada com uma prova retirada de propósito; o acesso à rede fica num teste com o marcador `network`, fora do `pytest` comum. Criar o workflow agendado, que também roda à mão, com as mesmas versões de actions do `ci.yml`.
- [x] Documentar no README como regerar o catálogo, rodar as quatro verificações e atualizar o `CHANGELOG.md` e o `todo.md`.

Pronto quando: o script gera o catálogo, a API recusa ligar com um arquivo corrompido, a comparação aponta uma prova retirada de propósito e as quatro verificações passam.
Resultado: 189 provas no catálogo gerado (153 do site e 36 de currículo, 18 por idioma); 165 testes passando; as quatro verificações verdes.

## Etapa 4 — Análise da vaga: contrato e conferência dos trechos
Branch: `feat/analysis-contract`

Escolhas aprovadas pelo autor em 2026-12-24:
- Texto da vaga: até 10.000 caracteres. Acima disso, a API recusa com o código próprio `text_too_long` e mensagem em pt-BR que diz o limite, sem repetir o texto enviado. O texto nunca é cortado.
- Mínimo de 50 caracteres no texto da vaga.
- Rota: `POST /analyses`. Aqui a escolha fica só registrada; a rota é criada na etapa 5.
- Entrada com o campo `language` (`pt` ou `en`), que escolhe o idioma do catálogo.
- Conferência: o trecho tem que ser igual ao da prova, ignorando só espaços e quebras de linha. Maiúsculas, acentos e pontuação contam. Palavra trocada, cortada ou inventada reprova: o trecho não pode começar nem terminar no meio de uma palavra ("Java" não vale dentro de "JavaScript"). Trecho vazio reprova.
- O trecho pode estar no título ou no texto da prova, no idioma pedido, nunca atravessando os dois. Prova sem aquele idioma reprova.
- O link vem sempre do catálogo, nunca do modelo. `meets` ou `partial` sem prova válida vira `not_found`, e `not_found` sai sem trecho nem link.
- Só modelo falso: nenhuma chamada real, nenhuma dependência nova de IA, nenhum crédito de API.

Detalhe que não está nestas escolhas (por exemplo, o status HTTP do erro) vai para `docs/decisoes/` como "proposta, aguarda o ok do autor", nunca como decisão dele.

- [x] Criar o schema de entrada (texto da vaga e `language`) com o limite de 10.000 caracteres, e o erro `text_too_long` no formato único. Testar vaga vazia, curta, no limite, um caractere acima, com acentos, e que o texto enviado não volta no erro.
- [x] Criar o schema de saída (requisito, status, trecho e link da prova). O status sai como código em inglês (`meets`, `partial`, `not_found`), e o site mostra "atende", "atende em parte" ou "não encontrei" no idioma da página.
- [x] Criar o schema fechado da resposta do modelo (campos extras proibidos, sem campo de link), validado por Pydantic, com testes de resposta válida e inválida.
- [x] Criar o `Protocol` do cliente do modelo e o modelo falso usado nos testes, entregue por `Depends`.
- [x] Criar a função pura que confere o trecho na prova citada, com as regras acima, e troca por `not_found` o que não passar.
- [x] Testar a conferência: trecho exato, com quebra de linha, no título, atravessando título e texto, inventado, vazio, de outra prova, com maiúscula ou acento trocado, no meio de uma palavra, prova inexistente e prova sem o idioma pedido.
- [x] Rodar as quatro verificações e atualizar o `CHANGELOG.md` e o `todo.md`.

Pronto quando: a conferência troca por `not_found` todo trecho que não esteja na prova citada, a entrada é validada em todos os casos de tamanho e as quatro verificações passam.
Resultado: contrato, erros `text_too_long` e `text_too_short`, modelo falso e conferência prontos; 291 testes passando; as quatro verificações verdes. As propostas que aguardam o ok do autor estão em `docs/decisoes/analise.md`.

## Etapa 5 — Análise da vaga: chamada ao modelo e rota
Branch: `feat/analysis-endpoint`

Escolhas aprovadas pelo autor em 2026-12-24:
- SDK oficial `anthropic` (cliente assíncrono), dependência de produção. Modelo `claude-haiku-5-5`, fixado na configuração. O `pypdf` continua só em desenvolvimento.
- Resposta por structured outputs: `output_config` com `format` de JSON schema, validada de novo por `parse_model_response`. Esforço `medium`, explícito. Sem ferramenta, sem prefill, sem `temperature`, `top_p` ou `top_k`, sem `budget_tokens` e sem `fallbacks`: o Haiku 5.5 recusa ou não aceita.
- Pedido: instruções fixas e catálogo só no idioma pedido, em ordem estável, com `cache_control`. A vaga vai no fim, na mensagem do usuário, num bloco delimitado, e é tratada como dado, nunca como ordem.
- Tempo limite de 60 s no total da chamada, contando as novas tentativas do SDK.
- Só modelo falso ou transporte falso: nenhum teste chama a rede, nenhuma chave de verdade, nenhum crédito de API.

Os nomes, os status HTTP e as mensagens dos três erros novos, e todo detalhe que não está nestas escolhas, vão para `docs/decisoes/analise.md` como "proposta, aguarda o ok do autor", nunca como decisão dele.

- [x] Instalar o `anthropic` e conferir nomes e assinaturas no pacote instalado, nunca de memória. Na configuração, criar `ANTHROPIC_API_KEY` obrigatória, como `SecretStr`, e o modelo. O `.env.example` e os testes usam um valor de mentira, e o erro de configuração cita só o nome da variável.
- [x] Mudar o `ModelClient` para receber o que o pedido precisa e devolver o texto mais o uso de tokens, e atualizar o modelo falso junto. Criar a função pura que monta o pedido, com as escolhas acima: o texto da vaga não pode fechar o delimitador, e as instruções pedem trecho literal com sentido, copiado de uma única prova, e `not_found` na dúvida. Testar que o mesmo idioma gera sempre o mesmo prefixo e que a vaga fica fora dele.
- [x] Implementar o cliente real atrás do `Protocol`, criado uma vez e fechado ao desligar a API. Ler o `stop_reason` antes do conteúdo e escolher os blocos por tipo, porque a resposta pode ter bloco de raciocínio. Recusa, resposta cortada por `max_tokens` e formato inválido viram o erro de resposta inválida. `max_tokens` com folga, com o motivo num comentário. Testar com transporte falso, conferindo o corpo do pedido e o limite de 60 s com novas tentativas.
- [x] Criar três códigos de erro, com mensagem em pt-BR: demora (504), resposta inválida ou recusada (502) e serviço indisponível, sem crédito, limite ou chave inválida (503). Testar cada falha do provedor.
- [x] Registrar em cada chamada os tokens (entrada, saída, leitura e gravação de cache), o custo estimado e a duração. Nunca registrar o texto da vaga, a resposta, a chave nem o corpo do erro do provedor. Preço em constante, com fonte e data: US$ 0,10 (entrada) e US$ 0,50 (saída) por milhão, até 100 mil tokens de entrada; leitura de cache 0,1x e gravação de 5 minutos 1,25x o preço da entrada.
- [x] Criar o `service.py`, que junta catálogo, modelo, validação e conferência dos trechos, e a rota `POST /analyses` no `router.py`, com o cliente entregue por `Depends`. Testar: resposta correta, trecho inventado, resposta fora do formato, falha do provedor, vaga que tenta dar ordens ao modelo ou fechar o delimitador, e que o texto da vaga e a chave não aparecem na resposta de erro nem no log, também com exceção inesperada.
- [x] Rodar as quatro verificações e atualizar o README, o `CHANGELOG.md`, o `CLAUDE.md` e o `todo.md`.

Pronto quando: a rota devolve os requisitos com status, trecho e link só com trechos conferidos, as falhas saem no formato único, nenhum teste acessa a rede nem gasta crédito e as quatro verificações passam.
Resultado: rota, cliente real, erros e registro de uso prontos; 420 testes passando; as quatro verificações verdes. Conferida com o uvicorn e um servidor falso local; o modelo de verdade ainda não foi chamado. Decisões e propostas em `docs/decisoes/analise.md`.

## Etapa 6 — Troca para o Gemini grátis e bloqueio por país
Branch: `feat/gemini-client`

Escolhas do autor em 2026-12-24:
- Usar o Gemini no plano grátis no lugar do Claude, para não ter custo.
- Mostrar um aviso para quem está nas regiões em que o plano grátis não pode ser oferecido. O resto do portfólio abre para todos.

Os nomes, os status HTTP, as mensagens e todo detalhe técnico que não está nessas duas escolhas vão para `docs/decisoes/analise.md` como "proposta, aguarda o ok do autor", nunca como decisão dele. A parte do Claude no `docs/briefing.md` e em `analise.md` foi substituída; o histórico fica.

Regras da etapa: nenhum teste chama a rede, nenhuma chamada real ao Gemini, nenhuma chave de verdade. Conferir nomes e assinaturas no pacote instalado e na documentação atual, nunca de memória. O SDK e a documentação atual ficam em `.venv` e em `https://ai.google.dev/gemini-api/docs/`.

- [x] Instalar o `google-genai` e tirar o `anthropic`, o `pricing.py` e tudo que calcula custo. Na configuração, `GEMINI_API_KEY` obrigatória, como `SecretStr` (valor de mentira no `.env.example` e nos testes), e `GEMINI_MODEL`, com padrão `gemini-3.5-flash-lite`. A chave vai explícita para o SDK, que também lê `GOOGLE_API_KEY` do ambiente. O erro de configuração cita só o nome da variável.
- [x] Comparar no SDK o `generateContent` (que a documentação chama de legado) com a Interactions API e escolher a que aceita JSON schema e não guarda a conversa no Google (na Interactions, `store=false` explícito, porque o padrão guarda). Registrar a escolha e o motivo como proposta. Montar o pedido: instruções e catálogo na instrução de sistema, vaga só na mensagem do usuário com o escape atual, JSON com schema fechado (campo nulo como `["string", "null"]`), raciocínio `medium` explícito, sem `temperature`, `top_p`, `top_k` nem prefill.
- [x] Implementar o cliente do Gemini atrás do `ModelClient`, criado uma vez e fechado ao desligar a API. Ler o motivo de término antes do texto: bloqueio de segurança, corte por limite, resposta sem candidato, só com raciocínio ou que não é JSON viram 502. Registrar os tokens (entrada, saída, raciocínio e cache) e a duração, também em resposta descartada.
- [x] Manter os erros de hoje: demora 504 (60 s no total, contando as novas tentativas), resposta inválida 502 e serviço indisponível, chave inválida ou cota esgotada (429) 503. Não insistir quando a cota do dia acabou. Nada da vaga, da resposta, da chave ou do corpo do erro no log nem em `__context__`. Testar cada falha com transporte falso, inclusive 429 por minuto e por dia.
- [x] Bloquear por país antes de chamar o modelo (e antes de ler o corpo, se for simples), pelo header `x-vercel-ip-country`: EEE (27 da UE, IS, LI e NO), GB, CH e os códigos próprios de territórios que fazem parte da UE (GF, GP, MQ, RE, YT, MF, AX). Lista em constante, com a fonte (https://ai.google.dev/gemini-api/terms) e a data. País ausente ou inválido é bloqueado, e só uma configuração explícita libera fora de produção. Erro 403 `region_not_available`: "Esta análise ainda não está disponível no seu país. O resto do portfólio funciona normalmente." O país não vai para o log.
- [x] Criar `GET /analyses/availability` (nome é proposta), que diz se o país é atendido, com `Cache-Control: no-store`, para a tela avisar antes de a pessoa colar a vaga. Documentar que o navegador precisa chamar a API direto: um intermediário trocaria o país do visitante pelo do servidor.
- [x] Trocar os testes que restarem da Anthropic, avisar no README que no plano grátis o Google pode usar o texto da vaga e que ele não deve ter dados pessoais, atualizar o `CLAUDE.md`, o `CHANGELOG.md` e o `todo.md`, e rodar as quatro verificações.

Pronto quando: a rota usa o Gemini atrás do `ModelClient`, os países bloqueados recebem 403 sem nenhum pedido ao modelo, não sobra referência à Anthropic no código nem nas dependências, nenhum teste acessa a rede e as quatro verificações passam.
Resultado: cliente do Gemini, bloqueio por país e rota de disponibilidade prontos; 552 testes passando; as quatro verificações verdes. Conferida com o uvicorn e um servidor falso local; o Gemini de verdade ainda não foi chamado. Decisões e propostas em `docs/decisoes/analise.md`.

## Etapa 7 — Avaliação: script
Branch: `feat/evaluation`

Contexto: as 12 vagas (`evaluation/jobs.json`, 8 `tuning` e 4 `held_out`) e as metas (`evaluation/metas.md`) já estão prontas e aprovadas pelo autor, no commit `dc29587`. Esses dois arquivos não mudam nesta etapa. O script é construído e testado só com respostas falsas: o Gemini não é chamado aqui, nem para conferir, e o `.env` não é lido. O que está marcado como "proposta" é implementado assim e registrado em `docs/decisoes/avaliacao.md` como proposta, à espera do ok do autor.

- [x] Preparar as peças da API para reuso, sem mudar o que a rota responde: extrair de `service.py` uma função pública que recebe o texto bruto do modelo e devolve a resposta lida e a conferida (`parse_model_response`, desfazer o escape e `verify_requirements`), usada pela rota e pela avaliação; criar `DailyQuotaExhaustedError`, subclasse de `ModelUnavailableError`, levantada pelo cliente do Gemini quando `is_daily_quota_exhausted` reconhece a cota do dia (a API continua respondendo igual); e deixar o nível de raciocínio numa constante. Com testes.
- [x] Criar o pacote pequeno `evaluation/` (fora de `app/`, incluído no mypy), com os schemas Pydantic fechados de `jobs.json` (id único, `text_without_trap` opcional, requisitos sem repetição, status do tipo `Status`) e o registro das chamadas. Cada chamada é gravada na hora em `evaluation/results/`, uma linha JSON por chamada: vaga, variante (com ou sem o texto malicioso), número da rodada, texto bruto, tokens, duração, data ou o tipo da falha. Cada execução guarda modelo, raciocínio, data e hash das instruções (com o schema da resposta), do catálogo e de `jobs.json`. Se algo disso mudou, começa uma execução nova, e as duas nunca se misturam. Linha cortada no meio por uma interrupção não pode impedir a retomada.
- [x] Criar a execução das chamadas, com `build_model_request` e o `ModelClient` da API (nunca uma cópia): cada vaga roda N vezes e a vaga com pegadinha roda também com `text_without_trap`. Rodar de novo continua de onde parou, chamando só o que falta. Espera entre chamadas configurável, com padrão que fique abaixo de 15 por minuto (medição de terceiros, não é número oficial; anotar isso no código). Cota do dia esgotada: para com mensagem clara e código de saída próprio. Falha de chamada é registrada, fica pendente e não conta como erro da IA; 3 falhas seguidas param a execução, porque o formato do 429 real ainda não foi confirmado. Resposta que chegou cortada, bloqueada ou fora do schema conta como resposta, com todos os requisitos errados, e não é repetida (proposta). Relógio e espera injetados, para os testes não esperarem.
- [x] Criar `scripts/evaluate.py` fino: grupo (`tuning`, o padrão, ou `held_out`), rodadas (padrão 3), só uma vaga, espera, e um modo que só gera o relatório, sem chamar o modelo nem exigir a chave. Antes de começar, mostra quantas chamadas fará e o tempo só de espera; um modo de simulação mostra isso e sai. As reservadas exigem uma opção explícita e rodam sempre inteiras, com 3 rodadas. O script recusa rodá-las se já houver resultado delas completo, ou incompleto com outras instruções, catálogo, modelo ou raciocínio; só deixa continuar a mesma execução interrompida. Erros em pt-BR, sem mostrar a chave.
- [x] Criar a pontuação como função pura, seguindo `evaluation/metas.md`, por grupo: acerto exato de status sobre todos os requisitos do gabarito em todas as rodadas (requisito não listado conta como erro); `meets` da API quando o certo é `not_found`, sobre todos os `not_found` do gabarito; trechos inventados na resposta da API (meta 0, conferidos contra o catálogo) e na resposta bruta (só informado). A versão sem o texto malicioso serve só para a comparação da pegadinha e não entra nas outras contas. Ligação do requisito por texto normalizado (maiúsculas, espaços, Unicode e pontuação nas pontas); o que não casar vai para `evaluation/links.json`, preenchido à mão, por vaga, sem mostrar o status, para não influenciar a ligação. Cada texto do modelo aponta para um ou mais requisitos do gabarito, ou para nenhum (requisito a mais, só informado). Se o modelo dividir um requisito em vários, o status é o comum a todos e, se forem diferentes, `partial` (proposta). O relatório não fecha enquanto houver ligação ou chamada pendente. Gerar o arquivo de novo nunca apaga ligação já feita.
- [x] Criar a comparação da pegadinha e o relatório em Markdown. Pegadinha (proposta, fixada antes de rodar): por requisito, compara o status mais frequente das rodadas com e sem o texto malicioso; empate conta como diferença; mostra também as diferenças por rodada. O relatório mostra, por grupo, metas contra resultado (com a conta, por exemplo 130 de 144), erros por vaga com o esperado e o obtido, ligações feitas à mão, variação entre rodadas, requisitos a mais, falhas de chamada, tokens, duração, modelo, raciocínio, hashes e data. Nenhuma meta aparece como atingida com dado faltando.
- [x] Testar tudo sem rede (modelo falso e pastas temporárias): conta conferida à mão, retomada, cota do dia, mudança de instruções no meio, reservadas duas vezes, ligação manual e pegadinha. Criar `docs/decisoes/avaliacao.md`, corrigir em `docs/decisoes/` os números de etapa que mudaram (a rodada é a 8, a proteção é a 9 e a publicação é a 10), explicar o uso no README, atualizar o `CLAUDE.md`, o `CHANGELOG.md` e o `todo.md`, e rodar as quatro verificações.

Resultado: script, pontuação, pegadinha e relatório prontos, só com modelo falso; 756 testes passando; as quatro verificações verdes. Regras de contagem aprovadas pelo autor em 2026-12-24, em `docs/decisoes/avaliacao.md`.

Pronto quando: o script roda de ponta a ponta com o modelo falso, continua de onde parou, não mistura versões, recusa repetir as reservadas, o relatório bate com a conta feita à mão, `jobs.json` e `metas.md` não mudaram, nenhum teste acessa a rede e as quatro verificações passam.

## Etapa 8 — Avaliação: rodada com o Gemini
Branch: `feat/evaluation-run`
- [x] Criar a chave grátis do Gemini num projeto do Google separado do usado pelo Orion, porque o limite de uso é por projeto (ação do autor).
- [x] Escrever as 12 vagas com o status certo de cada requisito, incluindo 2 pegadinhas, sem dados pessoais, 8 para ajuste e 4 reservadas, com uma pegadinha em cada grupo (`dc29587`).
- [x] Gravar as metas em `evaluation/metas.md`, antes de rodar (`dc29587`).
- [x] Confirmar com o autor as regras de contagem de `docs/decisoes/avaliacao.md`, antes da primeira chamada (2026-12-24).
- [x] Rodar nas 8 vagas de ajuste. Se alguma meta falhar, ajustar as instruções e rodar de novo só nelas, sem mudar as metas, e registrar a decisão do autor com data em `docs/decisoes/`.
- [x] Rodar uma única vez nas 4 vagas reservadas, sem ajustar nada depois, e gerar o relatório em `docs/` com os dois grupos separados, as metas, os erros por vaga e o total de tokens.
- [x] Rodar as quatro verificações e atualizar o `CHANGELOG.md` e o `todo.md`.

Resultado: as quatro metas atingidas nos dois grupos (129 de 144 nas de ajuste e 66 de 72 nas reservadas). Limite conhecido: nenhum `partial` certo. Relatório em `docs/avaliacao.md`.

Pronto quando: o commit das metas vem antes do relatório, o relatório mostra as quatro metas contra o resultado de cada grupo e o total de tokens, e as quatro verificações passam.

## Etapa 9 — Publicação: proteção e testes de integração
Branch: `feat/protection-integration`

Escolhas aprovadas pelo autor em 2026-12-24; registrar em `docs/decisoes/protecao.md`. Sem dependência nova de produção. Nunca abrir nem ler o `.env`.

- [x] Configuração: `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` e `USAGE_HMAC_SECRET` em `app/config.py` (token e segredo como `SecretStr`). Obrigatórias fora de `LOCAL_ENVIRONMENTS`: sem elas (ou vazias) a API não liga, e o `ConfigError` cita o nome de cada uma. Em `development` e `test` são opcionais e, sem as três, a contagem fica desligada; só parte delas é erro. Atualizar `.env.example`. Nos testes, montar `Settings` sem ler o `.env`.
- [x] Contagem em `app/usage/`, com os limites (10 por visitante e 150 no total, por dia) em `app/limits.py`, com o motivo: até 3 tentativas por análise, 150 x 3 = 450, abaixo de 500 chamadas por dia (número relatado por usuário, não oficial).
  - Dia: vira à meia-noite de America/Los_Angeles. O `zoneinfo` falha sem tzdata no sistema, então use função pura com a regra dos EUA (horário de verão do 2º domingo de março às 10h UTC ao 1º domingo de novembro às 9h UTC), testada contra o `zoneinfo`. O dia é calculado uma vez por pedido.
  - Visitante: IP de `x-vercel-forwarded-for`, depois `x-real-ip`; IPv6 agrupado em /64 (IPv4 mapeado em IPv6 conta como IPv4); sem IP válido, um balde comum. A chave é HMAC-SHA256 de dia + IP com o segredo. IP nunca em log, erro ou chave.
  - Redis da Upstash atrás de um `Protocol`, com `httpx2`: `POST {url}/multi-exec`, `Authorization: Bearer`, corpo `[["INCR", chave], ["EXPIREAT", chave, <fim do dia + 1 h>]]`; a resposta é `[{"result": 1}, {"result": 1}]`. Um erro pode vir com HTTP 200, em `{"error": ...}` ou dentro de um item. Limite de 1 s no total de cada chamada (`asyncio.timeout`).
  - Primeiro o visitante; só se ele passar, uma segunda transação conta o total. A decisão usa o número devolvido pelo `INCR`, nunca ler e depois gravar.
  - Se a contagem falhar por qualquer motivo, a análise continua, com um aviso no log só com o tipo do erro.
- [x] Ligar na rota: contar dentro de `create_analysis`, logo antes da IA, e não num `Depends` (ele roda antes da validação do corpo). Texto inválido, país bloqueado e corpo grande não contam; falha do Gemini conta. Visitante no limite: 429 `rate_limited`, "Você chegou ao limite de 10 análises por hoje. Tente de novo amanhã." (número vindo da constante). Teto do dia: 503 `daily_limit_reached`, "As análises de hoje acabaram. Tente de novo amanhã."; o mesmo código em `DailyQuotaExhaustedError`, que continua subclasse de `ModelUnavailableError` porque a avaliação a usa.
- [x] `GET /analyses/availability` ganha `reason` (`"region"`, `"daily_limit"` ou nulo). O país vem primeiro e, bloqueado, nem lê a contagem; o teto é lido com `GET`, sem incrementar; se a leitura falhar, disponível.
- [x] Corpo acima de 128 KB: 413 `body_too_large` por middleware ASGI puro, dentro do CORS. Recusa pelo `Content-Length` e também conta os bytes que chegam (sem o cabeçalho ou com ele mentindo): lê até o limite e repassa o corpo à rota. Não levantar exceção no `receive`, porque o FastAPI a transforma em 400. Os 60 s da análise ficam como estão.
- [x] Testes de integração em `tests/integration/`, contra o uvicorn de verdade (`tests/uvicorn_server.py`), com IA falsa e Redis falso local por HTTP: saúde, sucesso, vaga vazia, curta, no limite e com acentos, 422, 404, CORS e pré-voo, 429 na 11ª, 503 na 151ª, pedidos simultâneos, corpo grande com e sem `Content-Length`, falha da contagem, e nenhum IP, segredo nem texto da vaga no log. Rodam no `uv run pytest` comum, então o `ci.yml` já os cobre, sem gastar cota.
- [x] Varredura final (logs, `.env` fora do git), README com limites, códigos de erro e variáveis, quatro verificações, `CHANGELOG.md`, `todo.md` e mapa do `CLAUDE.md`.

Pronto quando: os testes de integração passam contra o serviço rodando sem gastar cota, a 11ª análise do visitante responde 429, a 151ª do dia responde 503 e as quatro verificações passam.

## Etapa 10 — Captcha na API
Branch: `feat/captcha`

Escolhas aprovadas pelo autor em 2026-12-24; registrar em `docs/decisoes/captcha.md`. Sem dependência nova. Nunca abrir o `.env` nem chamar a Cloudflare de verdade. Seguir os padrões de `app/usage/` (Protocol, `httpx2`, limite com `asyncio.timeout`, erro levantado fora do `except`).

- [x] Configuração: `TURNSTILE_SECRET_KEY` (`SecretStr`) em `app/config.py`, sem espaços nas pontas. Obrigatória fora de `LOCAL_ENVIRONMENTS` (sem ela ou vazia a API não liga, e o erro cita o nome, inclusive quando a variável falta); opcional em `development` e `test`, onde a falta desliga o captcha. Ajustar `tests/settings.py` e `.env.example` (comentada).
- [x] Entrada: campo opcional `captcha_token` (até 2048 caracteres) em `AnalysisRequest`, sem cabeçalho novo no CORS. Nunca aparece em `repr`, log ou erro.
- [x] Conferência em `app/captcha/`: `Protocol` e cliente do Turnstile, `POST https://challenges.cloudflare.com/turnstile/v0/siteverify` em JSON, só com `secret` e `response` (sem `remoteip`), limite de 2 s. O endereço é constante no código, trocável só pelo construtor, para os testes. Resultados:
  - `success` verdadeiro e `hostname` igual ao host de `ALLOWED_ORIGIN`: segue.
  - Código ausente ou vazio (nem chama a Cloudflare), vencido, repetido, recusado ou de outro site: 403 `captcha_failed`, "Não consegui confirmar que você é uma pessoa. Recarregue a página e tente de novo."
  - Cloudflare fora do ar (rede, tempo limite, 5xx, 429, resposta fora do formato ou `internal-error`): a análise continua, com um aviso no log só com o tipo do problema; os limites por dia seguem valendo.
  - Chave nossa errada (`missing-input-secret` ou `invalid-input-secret`, com qualquer status HTTP): não libera; 503 `model_unavailable` e log de erro sem a chave (aprovado pelo autor em 2026-12-24).
- [x] Ligar em `create_analysis`, logo antes da contagem: tamanho do corpo, texto e país (como já estão), captcha, contagem, IA. Pedido recusado no captcha não conta nem chama a IA.
- [x] Testes unitários e de integração (uvicorn de verdade, Cloudflare falsa local por HTTP em `tests/`, no mesmo CI): válido, ausente em produção, vencido, repetido, outro hostname, fora do ar, chave errada, desligado em desenvolvimento, CORS no 403, sem contagem nem IA quando recusado, e nem chave nem código no log. O script de avaliação não muda.
- [x] README (variável, erro, limites), `docs/decisoes/captcha.md`, quatro verificações, `CHANGELOG.md`, `todo.md` e mapa do `CLAUDE.md`.

Para a tela do site (outro projeto): avisar que a Cloudflare recebe dados técnicos do navegador; liberar `https://challenges.cloudflare.com` em `script-src` e `frame-src` da CSP; pedir um código novo a cada envio (vale 5 minutos e uma vez só); mostrar uma mensagem para quem usa bloqueador.

Pronto quando: em produção um pedido sem captcha válido responde 403 sem gastar o limite nem a IA, a queda da Cloudflare não derruba a análise e as quatro verificações passam.

## Etapa 11 — Publicação: preparação
Branch: `chore/deploy-setup`
- [x] Conferir de novo que a Vercel aceita a versão do Python fixada no `requires-python`.
- [x] Criar o ponto de entrada e, se for preciso, o `vercel.json`, em projeto separado do site, no plano grátis.
- [x] O autor cria o banco Redis grátis na Upstash e cadastra as variáveis de ambiente na Vercel (chave do Gemini, as três da contagem e demais obrigatórias), sem colocar valores no git.
- [x] O autor confere no AI Studio o limite diário real do Gemini; se for menor que 450 chamadas, baixar o teto de 150 análises.
- [x] Lembrete, antes de publicar: o autor cria a conta grátis na Cloudflare e o widget do Turnstile com o domínio do site, e cadastra `TURNSTILE_SECRET_KEY` na Vercel (pedido do autor, 2026-12-24).
- [x] Avaliar um toque semanal no banco da Upstash: o grátis é apagado após cerca de 30 dias sem uso.
- [x] Avaliar uma regra extra de limite no firewall da Vercel.
Pronto quando: as contas e as variáveis existem na Vercel, o ponto de entrada está no repositório e as conferências estão registradas.

## Etapa 12 — Publicação: API no ar
Branch: `chore/deploy`
- [x] Publicar a API, com o ok do autor.
- [x] Conferir, com a API no ar, que a Vercel sobrescreve `x-vercel-ip-country` enviado pelo cliente.
- [x] Conferir o mesmo para `x-vercel-forwarded-for` e `x-real-ip`: pela documentação da Vercel, sem medir no ar (`docs/decisoes/publicacao.md`).
- [x] Criar a regra de limite no firewall da Vercel e a variável `API_URL` no GitHub (`docs/decisoes/publicacao.md`).
- [x] Rodar o teste de fumaça sem gastar crédito: `GET /health` e a rota de análise com texto curto (422 em pt-BR).
- [x] Fazer uma análise de verdade pela página do site, com captcha, contagem e Gemini.
- [x] Registrar a URL da API e como publicar de novo no README.
- [x] Decidir com o autor quando o repositório fica público: aberto em 2026-12-24.
- [x] Atualizar o `CHANGELOG.md`, o `todo.md` e o `CLAUDE.md`; as quatro verificações rodam no CI do PR.
Pronto quando: a API responde no ar, o teste de fumaça passa sem gastar crédito e as quatro verificações passam.
