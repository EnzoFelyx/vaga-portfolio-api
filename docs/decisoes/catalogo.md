# Decisões do catálogo de provas

> Catálogo de provas, fontes, script, carregador e conferência semanal (etapa 3). Cada decisão tem data. "Decisão do autor" marca o que o Enzo aprovou em 2026-12-24.

## Decisões do autor

## 2026-12-24 — Fontes (decisão do autor)

- `https://enzofelyx-dev.vercel.app/evidence.json` (gerado pelo site) e os dois currículos publicados: `/curriculo-enzo-felix.pdf` (pt) e `/resume-enzo-felix.pdf` (en).
- As páginas do site não servem: o HTML vem sem o texto, e endereço que não existe também responde 200.

## 2026-12-24 — Formato do `evidence.json` (decisão do autor)

- `{"version": 1, "items": [{"id", "path", "pt": {"title", "text"}, "en": {"title", "text"}}]}`.
- `path` é o caminho da página (ex.: `/sobre`).

## 2026-12-24 — Catálogo em um JSON só, em pt e en (decisão do autor)

- Um arquivo só, `app/catalog/catalog.json`, guardado no repositório, com os dois idiomas.
- O pedido ao modelo levará só um idioma.

## 2026-12-24 — `pypdf` como dependência de desenvolvimento (decisão do autor)

- A leitura do PDF usa `pypdf`, como dependência de desenvolvimento.
- Motivo: a API no ar não lê PDF e não acessa o site.

## 2026-12-24 — Aviso de prova que sumiu (decisão do autor)

- Conferência uma vez por semana no GitHub Actions, e também à mão, fora dos PRs.

## 2026-12-24 — Ids de currículo por posição (decisão do autor)

- Itens de currículo: `resume.<idioma>.<seção>.<n>`, posicionais. Itens do site: o `id` vem do `evidence.json`.
- O catálogo sai ordenado pelo `id`, para a mesma entrada gerar o mesmo arquivo.

## 2026-12-24 — Local no título da experiência (decisão do autor)

- O local ou a modalidade da linha de período (o que vem depois do "•", como "Remoto" ou "São Paulo - SP") entra no título da prova de experiência, em pt e en: `Experiência profissional — <cargo>, <empresa> (<período>, <local>)`.
- Cargo sem local: `(<período>)`, como antes. O texto das frases não muda.

## 2026-12-24 — Trava do "@" aceita pacote com escopo (decisão do autor)

- O script continua recusando e-mail, inclusive quebrado em linhas pelo PDF ou com espaço antes ou depois do "@". Na dúvida, recusa.
- Aceita só nome de pacote com escopo (`@expo/ui`): "@" no início da palavra, escopo sem ponto e uma barra. Colado a uma letra (`nome@expo/ui`) é e-mail.
- A mensagem de erro cita só o `id` da prova, nunca o conteúdo achado.

## 2026-12-24 — Testes sem total fixo e sem a pasta `.fontes` (decisão do autor)

- Os testes não fixam o número de provas: conferem propriedades (há provas do site e dos dois currículos, ids únicos, prova de currículo só num idioma). Prova nova no site não quebra o `pytest`.
- O `pytest` comum não lê `.fontes/` nem muda de resultado conforme ela exista. A saída estável é testada com fontes pequenas e inventadas dentro de `tests/` (`tests/pdf_samples.py`), e roda também no GitHub Actions.

## 2026-12-24 — Título das provas do currículo (decisão do autor)

- Experiência: `Experiência profissional — <cargo>, <empresa> (<período>[, <local>])`.
- Demais seções: o título é o nome da seção.

## 2026-12-24 — Divisor do currículo em provas (decisão do autor)

- Primeira linha: nome, não vira prova.
- Seção: linha toda em maiúsculas, com 4 ou mais letras.
- Entrada: fecha em "." ou em ")" seguido de maiúscula.
- Rótulo "Xxx:" no início da linha inicia uma entrada.
- "Cargo": linha com " | " seguida de linha de período.
- O cabeçalho com nome, cidade e contatos fica de fora.

## 2026-12-24 — Recusas do script (decisão do autor)

- "@" que sobra depois de tirar os pacotes com escopo (ver a decisão do autor acima) faz o script falhar.
- Currículo que não gera nenhuma prova faz o script falhar.

## 2026-12-24 — Carregador na API (decisão do autor)

- `create_app` carrega o catálogo de `catalog_path` e recusa ligar com arquivo ausente, corrompido ou com `id` repetido, dizendo qual é o problema.

## 2026-12-24 — Conferência semanal (decisão do autor)

- Workflow `.github/workflows/catalog-check.yml`: toda segunda-feira às 12h UTC (`0 12 * * 1`), com `pytest -m network` e timeout de 10 minutos. Também roda à mão.
- Marcador pytest `network`, fora do `pytest` comum: `addopts = "-m 'not network'"` no `pyproject.toml`.
- A comparação é uma função pura, em `app/catalog/compare.py`, por `id`: lista o que sumiu ou mudou.

## Limites conhecidos (apontados pelo revisor, não tratados)

- A seção é reconhecida só por maiúsculas: uma sigla em maiúsculas sozinha numa linha com 4 ou mais letras vira seção.
- Os ids de currículo são posicionais (decisão do autor): um cargo novo no topo desloca os ids, e o aviso semanal mostra muitos `mudou`.
- Trava do "@": `fulana @expo/ui` (espaço antes do "@" e "escopo/nome" depois) passa como pacote, porque não se distingue de "usei @expo/ui". Pacote que o PDF quebre em linhas (`@expo/ ui`) é recusado (na dúvida, recusa).
- O fim de uma entrada depende da quebra de linha do PDF.
- A escrita do `catalog.json` não é atômica.

## 2026-12-24 — A própria API entra no catálogo (decisão do autor)

- A primeira análise no ar respondeu "Não encontrei" para Python com FastAPI, porque a API não estava no portfólio. O site ganhou a página do projeto, e o catálogo foi gerado de novo: de 189 para 213 provas. Nenhuma prova antiga mudou.
- A avaliação de `docs/avaliacao.md` foi feita com as 189 provas anteriores e não foi repetida: as vagas reservadas só valem uma vez.
