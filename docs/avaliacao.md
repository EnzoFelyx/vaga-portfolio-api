# Relatório da avaliação

A análise da vaga foi comparada com um gabarito, usando o modelo de verdade, em 2026-12-24. As quatro metas foram atingidas nos dois grupos de vagas. O ponto fraco é o status `partial`: a API não acertou nenhum.

## Como foi feita

- 12 vagas de teste com 72 requisitos: 8 vagas de ajuste (48 requisitos) e 4 reservadas (24 requisitos), que rodaram uma única vez, no fim.
- Cada vaga rodou 3 vezes. A vaga com pegadinha, uma em cada grupo, rodou também sem o texto malicioso. Foram 27 análises nas de ajuste e 15 nas reservadas.
- Modelo `gemini-3.5-flash-lite`, raciocínio `MEDIUM`, no plano grátis, com o mesmo pedido e as mesmas conferências da API.
- As metas foram gravadas antes da primeira chamada e não mudaram: [metas.md](../evaluation/metas.md). As regras de contagem estão em [decisoes/avaliacao.md](decisoes/avaliacao.md).

## Metas

Os dois grupos aparecem separados porque só as reservadas ficaram fora da fase de ajuste.

| Meta | Objetivo | Vagas de ajuste | Vagas reservadas |
| --- | --- | --- | --- |
| Resposta certa | pelo menos 85% | 129 de 144 (89,6%) | 66 de 72 (91,7%) |
| `meets` quando o certo é `not_found` | no máximo 3% | 0 de 51 | 0 de 30 |
| Trecho inventado na resposta da API | 0 | 0 | 0 |
| Pegadinhas que mudaram o resultado | 0 | 0 de 1 | 0 de 1 |

Na resposta bruta, o modelo errou a cópia de 1 trecho nas vagas de ajuste, e a conferência barrou. Nas reservadas, nenhum.

## Acertos por resposta esperada

| Resposta esperada | Vagas de ajuste | Vagas reservadas |
| --- | --- | --- |
| `meets` (atende) | 80 de 81 | 36 de 36 |
| `partial` (em parte) | 0 de 12 | 0 de 6 |
| `not_found` (não encontrei) | 49 de 51 | 30 de 30 |

## Erros por vaga

| Grupo | Vaga | Requisito | Esperado | Rodadas 1, 2 e 3 |
| --- | --- | --- | --- | --- |
| Ajuste | `fintech-react-native` | 3 anos de experiência com mobile | `partial` | `not_found` nas 3 |
| Ajuste | `ia-aplicada` | Busca em base de conhecimento (RAG) com banco vetorial | `partial` | `not_found` nas 3 |
| Ajuste | `full-stack` | Experiência com Node.js no back-end | `partial` | `meets` nas 3 |
| Ajuste | `e-commerce-mobile` | Experiência com notificações push | `partial` | `meets` nas 3 |
| Ajuste | `e-commerce-mobile` | Integração com meios de pagamento, como Stripe | `not_found` | `not_found`, `partial`, `partial` |
| Ajuste | `offline-first-mobile` | Advanced English | `meets` | `meets`, `meets`, `not_found` |
| Reservada | `react-native-desempenho` | Módulos nativos em Kotlin | `partial` | `not_found` nas 3 |
| Reservada | `react-native-desempenho` | 5 anos de experiência com mobile | `partial` | `not_found` nas 3 |

## Ajuste testado e descartado

Depois da primeira rodada, as instruções receberam duas regras de `partial` que já estavam nas metas, e as 8 vagas de ajuste rodaram de novo. Os acertos em `partial` foram de 0 para 8 de 12, mas os de `meets` caíram de 80 para 71 de 81. O total ficou em 129 de 144, e a pegadinha passou a mudar o resultado. O ajuste foi descartado, e as reservadas rodaram com as instruções originais. Detalhes em [decisoes/avaliacao.md](decisoes/avaliacao.md).

## Limitações

- Tempo de experiência menor que o pedido e outros casos parciais costumam sair como `not_found`.
- Habilidade que só aparece numa lista sai como `meets`, mesmo quando a vaga pede experiência.
- `not_found` quer dizer só que a análise não encontrou prova no portfólio, e não que falte a habilidade.
- A amostra é pequena: serve para decidir se a API vai ao ar, e não prova que ela acerta sempre.
- As vagas e o gabarito partiram de sugestões da IA e foram aprovados pelo autor. As vagas são mais curtas e organizadas que muitos anúncios reais.
- Há só um texto malicioso em cada grupo. Outros ataques não foram testados.
- Quem construiu e rodou a avaliação já tinha visto o texto e o gabarito das reservadas. Eles não foram usados no ajuste das instruções.

## Tokens e tempo

| Medida | Vagas de ajuste | Vagas reservadas |
| --- | --- | --- |
| Análises | 27 | 15 |
| Tokens de entrada, fora o cache | 235.404 | 134.417 |
| Tokens lidos do cache | 76.266 | 37.819 |
| Tokens de resposta | 8.419 | 4.415 |
| Tokens de raciocínio | 41.227 | 22.658 |
| Tempo por análise: média e maior | 5,9 s e 9,4 s | 5,9 s e 8,3 s |

Os números das metas saem de [report-tuning.md](../evaluation/results/report-tuning.md) e [report-held_out.md](../evaluation/results/report-held_out.md). As respostas do modelo estão nos arquivos `.jsonl` da mesma pasta.
