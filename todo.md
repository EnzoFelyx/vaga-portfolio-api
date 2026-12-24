# todo — vaga-portfolio-api

| Etapa | Status |
| --- | --- |
| 1. Projeto e rota de saúde | concluída |
| 2. Erros e testes no GitHub | em andamento (falta conferir o workflow no PR) |
| 3. Catálogo de provas | pendente |
| 4. Análise da vaga: contrato e conferência dos trechos | pendente |
| 5. Análise da vaga: chamada ao modelo e rota | pendente |
| 6. Avaliação | pendente |
| 7. Publicação: proteção e testes de integração | pendente |
| 8. Publicação: API no ar | pendente |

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
- [ ] Rodar as quatro verificações, atualizar o README, o `CHANGELOG.md` e o `todo.md`, e conferir o workflow verde no PR. (depois de abrir o PR)
Pronto quando: todo erro da API sai no formato único em pt-BR, o 422 não devolve o texto enviado, só a origem do site passa no CORS e as quatro verificações passam no GitHub.

## Etapa 3 — Catálogo de provas
Branch: `feat/proof-catalog`
- [ ] Definir o formato do arquivo do catálogo (decidir com o autor: JSON ou outro), com código estável, trecho, link e fonte de cada prova, e o schema Pydantic que o valida.
- [ ] Instalar só as bibliotecas que o script usar e criar o script que lê o site publicado e os estudos de caso (decidir com o autor: como obter o conteúdo, páginas publicadas ou arquivos do repositório do site, e qual biblioteca de leitura).
- [ ] Fazer o script ler o currículo (decidir com o autor: formato de origem, PDF ou texto) e gerar o arquivo único do catálogo, com cerca de 45 mil caracteres, que cabe inteiro no pedido.
- [ ] Criar o carregador do catálogo na API (validado por Pydantic, lido uma vez na partida), com teste de arquivo válido e de arquivo corrompido.
- [ ] Criar o teste que avisa se um link ou um trecho deixou de existir, separado dos testes comuns por um marcador, para não depender de rede nos PRs (decidir com o autor: onde e quando ele roda, por exemplo agendado no GitHub Actions).
- [ ] Documentar no README como regerar o catálogo, e conferir que o arquivo gerado só tem conteúdo já publicado.
- [ ] Rodar as quatro verificações e atualizar o `CHANGELOG.md` e o `todo.md`.
Pronto quando: o script gera o catálogo, o carregador o valida, o teste de links e trechos roda e aponta o que sumiu, e as quatro verificações passam.

## Etapa 4 — Análise da vaga: contrato e conferência dos trechos
Branch: `feat/analysis-contract`
- [ ] Definir o limite de tamanho do texto da vaga e o que fazer quando ele for excedido (decidir com o autor: recusar com erro em pt-BR ou cortar), e a rota do endpoint em inglês (decidir com o autor).
- [ ] Criar o schema de entrada com validação do tamanho, e o schema de saída (requisito, status, trecho e link da prova), com testes de vaga vazia, curta, no limite, acima do limite e com acentos. O status sai como código em inglês (`meets`, `partial`, `not_found`), e o site mostra "atende", "atende em parte" ou "não encontrei" no idioma da página.
- [ ] Criar o schema fechado da resposta do modelo (campos extras proibidos), validado por Pydantic, com testes de resposta válida e inválida.
- [ ] Criar o `Protocol` do cliente do modelo e o modelo falso usado nos testes, entregue por `Depends`.
- [ ] Criar a função pura que confere se o trecho apontado existe naquela prova do catálogo (decidir com o autor: comparação exata ou ignorando espaços e quebras de linha). Se o código da prova ou o trecho não existir, o item vira `not_found`, sem trecho nem link.
- [ ] Testar a conferência: trecho exato, trecho inventado, prova inexistente e trecho de outra prova.
- [ ] Rodar as quatro verificações e atualizar o `CHANGELOG.md` e o `todo.md`.
Pronto quando: a conferência troca por `not_found` todo trecho que não esteja na prova citada, a entrada é validada em todos os casos de tamanho e as quatro verificações passam.

## Etapa 5 — Análise da vaga: chamada ao modelo e rota
Branch: `feat/analysis-endpoint`
- [ ] Instalar o cliente da Anthropic (decidir com o autor: SDK oficial ou `httpx`), adicionar `ANTHROPIC_API_KEY` como variável obrigatória na configuração e fixar o modelo `claude-haiku-5-5` na configuração. Conferir a assinatura no pacote instalado. Até a conta existir (etapa 6), o `.env` local usa um valor de mentira.
- [ ] Implementar o cliente real atrás do `Protocol`: instruções fixas separadas do texto da vaga, que vai num bloco próprio e nunca é tratado como ordem; resposta em formato fechado (decidir com o autor: uso de ferramenta ou JSON); tempo limite na chamada.
- [ ] Registrar tokens e custo de cada chamada, sem registrar o texto da vaga.
- [ ] Criar o `service.py` que monta o pedido com o catálogo inteiro, chama o modelo, valida a resposta e confere os trechos.
- [ ] Criar a rota POST no `router.py`, com o modelo entregue por `Depends`, e mapear as falhas (tempo esgotado, resposta inválida, erro do provedor) para o formato único de erro, com código HTTP certo e mensagem em pt-BR.
- [ ] Testar com o modelo falso: resposta correta, trecho inventado, resposta fora do formato, falha do provedor, texto da vaga que tenta dar ordens ao modelo, e que o texto da vaga não aparece nos logs. Garantir que nenhum teste chama o modelo de verdade.
- [ ] Rodar as quatro verificações, atualizar o README, o `CHANGELOG.md` e o `todo.md`.
Pronto quando: a rota devolve os requisitos com status, trecho e link só com trechos conferidos, as falhas saem no formato único, nenhum teste gasta crédito e as quatro verificações passam.

## Etapa 6 — Avaliação
Branch: `feat/evaluation`
- [ ] Abrir a conta de API paga, com crédito pré-pago e sem recarga automática (ação do autor).
- [ ] O autor anota à mão 12 vagas (decidir com o autor: formato do arquivo), incluindo 2 pegadinhas, sem dados pessoais, com o status certo de cada requisito. Separar 8 para ajustar as instruções e 4 reservadas para a rodada final, com uma pegadinha em cada grupo.
- [ ] Gravar as metas num arquivo e fazer um commit só com elas, antes de rodar: pelo menos 85% dos requisitos certos, no máximo 3% de `meets` quando o certo é `not_found`, 0 trechos inventados e 0 de 2 pegadinhas mudando o resultado.
- [ ] Criar o script de avaliação, fora do `pytest`, que chama o modelo de verdade, roda cada vaga três vezes, para quando atingir o teto de gasto e registra tokens e custo de cada chamada.
- [ ] Rodar nas 8 vagas de ajuste. Se alguma meta falhar, ajustar as instruções e rodar de novo só nelas, sem mudar as metas, e registrar a decisão do autor com data em `docs/decisoes/`.
- [ ] Rodar uma única vez nas 4 vagas reservadas, sem ajustar nada depois, e gerar o relatório em `docs/` com os dois grupos separados, as metas, os erros por vaga e o custo total.
- [ ] Rodar as quatro verificações e atualizar o `CHANGELOG.md` e o `todo.md`.
Pronto quando: o commit das metas vem antes do relatório, o relatório mostra as quatro metas contra o resultado de cada grupo e o custo, e as quatro verificações passam.

## Etapa 7 — Publicação: proteção e testes de integração
Branch: `feat/protection-integration`
- [ ] Criar o limite de uso por visitante, com resposta 429 no formato único e mensagem em pt-BR (decidir com o autor: regra da própria Vercel ou no código, e onde guardar a contagem, já que o projeto não tem banco).
- [ ] Criar o teto de gasto (decidir com o autor: limite no painel da Anthropic, limite no código ou os dois) e confirmar o tamanho máximo do corpo e o tempo limite da chamada ao modelo.
- [ ] Testar o limite de uso e o teto de gasto, incluindo a mensagem amigável ao estourar.
- [ ] Criar os testes de integração contra o serviço rodando de verdade, trocando só o modelo pago por um falso: saúde, análise com sucesso, vaga vazia, curta, no limite de tamanho e com acentos, 422, rota inexistente, CORS e 429.
- [ ] Rodar os testes de integração no GitHub Actions (decidir com o autor: no mesmo workflow ou em outro).
- [ ] Fazer a varredura final: logs sem texto da vaga nem chave, `.env` fora do git e README atualizado com limites e variáveis.
- [ ] Rodar as quatro verificações e os testes de integração, e atualizar o `CHANGELOG.md` e o `todo.md`.
Pronto quando: os testes de integração passam contra o serviço rodando sem gastar crédito, o limite de uso responde 429 e as quatro verificações passam no GitHub.

## Etapa 8 — Publicação: API no ar
Branch: `chore/deploy`
- [ ] Conferir de novo que a Vercel aceita a versão do Python fixada no `requires-python`.
- [ ] Criar o ponto de entrada e, se for preciso, o `vercel.json`, em projeto separado do site, no plano grátis.
- [ ] O autor cadastra as variáveis de ambiente na Vercel (chave da Anthropic e demais obrigatórias), sem colocar valores no git.
- [ ] Publicar a API, com o ok do autor.
- [ ] Rodar o teste de fumaça sem gastar crédito: `GET /health`, a rota de análise com vaga vazia (422 em pt-BR) e o cabeçalho de CORS da origem permitida.
- [ ] Registrar a URL da API e como publicar de novo no README, e anotar a decisão sobre quando o repositório fica público (decidir com o autor).
- [ ] Rodar as quatro verificações e atualizar o `CHANGELOG.md`, o `todo.md` e o `CLAUDE.md`.
Pronto quando: a API responde no ar, o teste de fumaça passa sem gastar crédito e as quatro verificações passam.
