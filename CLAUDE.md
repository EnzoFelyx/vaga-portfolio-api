# CLAUDE.md — vaga-portfolio-api

> Regras do projeto. Este arquivo vence as regras centrais.
> Regras centrais: as do SuperOrion, já carregadas pela configuração global do Claude Code.
> Módulo da área (Backend): `backend.md`, junto das regras centrais.
> Este arquivo é o índice e fica curto (abaixo de ~15 KB). Detalhes e decisões por assunto vão em `docs/contexto/` e `docs/decisoes/`; leia só o que a tarefa usa.

## Sobre

- Ideia: API que compara uma vaga com o portfólio e mostra a prova de cada requisito
- Briefing aprovado: `docs/briefing.md`. Leia antes de começar; é o resumo do contexto do cliente, não releia os arquivos originais.
- Plano: `todo.md`, por etapas, uma branch e um PR por etapa.

## Decisões

> Só o que vale para o projeto todo. Decisão de um assunto vai para `docs/decisoes/<tema>.md`, listado no mapa abaixo.

- 2026-12-24 — Projeto criado com `orion new`, área Backend (decisão do autor).

## Mapa dos arquivos

- `docs/briefing.md`: contexto do cliente.

## Verificações

- Antes de dizer que está pronto: lint, typecheck e testes (comandos definidos na etapa 1 do `todo.md`).
