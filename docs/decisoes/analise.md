# Decisões da análise da vaga

> Contrato da análise, conferência dos trechos (etapa 4), chamada ao modelo (etapa 5) e troca para o Gemini (etapa 6).
> **As decisões da etapa 5 sobre SDK, modelo, structured outputs, preços e configuração da Anthropic foram substituídas em 2026-12-24** pela troca para o Gemini grátis, no fim do arquivo. Ficam aqui como histórico.
> Cada decisão tem data. "Decisão do autor" marca o que o Enzo aprovou em 2026-12-24; "proposta, aguarda o ok do autor", o que o código já faz mas ele ainda não aprovou.

## 2026-12-24 — Limite de 10.000 caracteres (decisão do autor)

- Acima do limite, a API recusa com o código `text_too_long` e mensagem em pt-BR que diz o limite, sem repetir o texto enviado. O texto nunca é cortado.

## 2026-12-24 — Mínimo de 50 caracteres (decisão do autor)

- O texto da vaga precisa ter pelo menos 50 caracteres, para não gastar crédito à toa.

## 2026-12-24 — Rota `POST /analyses` (decisão do autor)

- Só registrada nesta etapa. A rota é criada na etapa 5.

## 2026-12-24 — Campo `language` (decisão do autor)

- `pt` ou `en`, na entrada. Escolhe o idioma do catálogo.

## 2026-12-24 — Conferência do trecho (decisão do autor)

- O trecho tem que ser igual ao da prova, ignorando só espaços e quebras de linha. Maiúsculas, acentos e pontuação contam.
- Não pode começar nem terminar no meio de uma palavra: "Java" não vale dentro de "JavaScript". Trecho vazio reprova.
- Pode estar no título ou no texto da prova, no idioma pedido, nunca atravessando os dois. Prova sem aquele idioma reprova.
- O link vem sempre do catálogo. `meets` ou `partial` sem prova válida vira `not_found`, que sai sem trecho nem link.

## 2026-12-24 — Status HTTP do `text_too_long` (decisão do autor)

- 422, igual aos outros erros de validação. Alternativa: 413.
- Se o pedido tiver outros erros junto, `text_too_long` e `text_too_short` vencem.

## 2026-12-24 — Contagem do limite de 10.000 (decisão do autor)

- Conta caracteres Unicode do texto como chegou, com os espaços das pontas. Um emoji simples conta 1; no `length` do JavaScript conta 2, então o contador do site precisa usar `[...texto].length`.

## 2026-12-24 — Erro e contagem do mínimo (decisão do autor)

- Código próprio `text_too_short`, 422, com o mínimo na mensagem e sem repetir o texto. Texto vazio, só com espaços ou só com caracteres invisíveis também sai com ele.
- O mínimo não conta os espaços das pontas nem os caracteres invisíveis (categorias Unicode Cc e Cf). Quebra de linha e tab no meio do texto contam.

## 2026-12-24 — Entrada fechada, no campo `text` (decisão do autor)

- O texto da vaga vai no campo `text`. Campo desconhecido é recusado com `invalid_request`.
- Texto com metade de um emoji (surrogate solto) também: ele não vira UTF-8 e quebraria a chamada ao modelo.

## 2026-12-24 — Formato da saída (decisão do autor)

- `{"requirements": [{"requirement", "status", "excerpt", "url"}]}`. Em `not_found`, `excerpt` e `url` saem `null`.
- O trecho sai com os espaços e as quebras de linha já trocados por um espaço só.

## 2026-12-24 — Detalhes da conferência (decisão do autor)

- Palavra é feita de letras, números e sublinhado. Hífen, ponto e outros sinais separam: "Java" vale em "Java-based" e valeria em "Java.x"; "C" valeria em "C#".
- Acento decomposto e acento inteiro são iguais (NFC). Trecho sem nenhuma letra ou número reprova.
- Não há tamanho mínimo do trecho: uma palavra curta e solta da prova, como "de" ou "e", passa.

## 2026-12-24 — Contrato com o modelo (decisão do autor)

- Resposta fechada: `requirement`, `status`, `evidence_id` e `excerpt`; campo desconhecido, inclusive de link, invalida a resposta inteira. O erro não carrega o conteúdo recebido.
- O `Protocol` recebe o texto e o idioma e devolve o JSON bruto. A etapa 5 pode mudar essa assinatura, porque o pedido leva o catálogo e o registro de custo precisa dos tokens.

## 2026-12-24 — Etapa 5: SDK e modelo (decisão do autor)

- SDK oficial `anthropic`, com cliente assíncrono, como dependência de produção. O `pypdf` continua só em desenvolvimento.
- Modelo `claude-haiku-5-5`, fixado na configuração.

## 2026-12-24 — Etapa 5: resposta por structured outputs (decisão do autor)

- `output_config` com JSON schema, validado de novo por `parse_model_response`. Esforço `medium`, explícito.
- Sem ferramenta, prefill, `temperature`, `top_p`, `top_k`, `budget_tokens` e `fallbacks`: o Haiku 5.5 recusa ou não aceita.

## 2026-12-24 — Etapa 5: pedido ao modelo (decisão do autor)

- Instruções fixas e catálogo só no idioma pedido, em ordem estável, com `cache_control`. O mesmo idioma gera sempre o mesmo prefixo.
- A vaga vai no fim da mensagem do usuário, num bloco delimitado, e é tratada como dado, nunca como ordem.

## 2026-12-24 — Etapa 5: tempo limite (decisão do autor)

- 60 s no total da chamada, contando as novas tentativas do SDK.

## 2026-12-24 — Etapa 5: testes e preços (decisão do autor)

- Testes só com modelo falso ou transporte falso: nenhum acessa a rede, usa chave de verdade ou gasta crédito.
- Preços da tabela da Anthropic, passados pelo autor: US$0,10 de entrada e US$0,50 de saída por milhão, até 100 mil tokens de entrada. Leitura de cache custa 0,1x e gravação de 5 minutos, 1,25x o preço da entrada. Servem só para estimar o custo no log.

## 2026-12-24 — Etapa 5: erros do modelo (decisão do autor)

- `model_timeout`, 504: "A análise demorou demais. Tente de novo em instantes."
- `model_invalid_response`, 502: "Não consegui montar uma resposta confiável para esta vaga. Tente de novo."
- `model_unavailable`, 503: "O serviço de análise está indisponível no momento. Tente de novo mais tarde."
- O 400 do provedor vira 503, porque a falta de crédito pode chegar como 400.
- Lista de requisitos vazia responde 200 com lista vazia, não erro.

## 2026-12-24 — Etapa 5: configuração e limites do pedido (decisão do autor)

- `ANTHROPIC_MODEL` pode ser trocado por variável de ambiente, com padrão `claude-haiku-5-5`.
- `max_tokens` de 16.000 (folga de 4x sobre cerca de 4 mil tokens esperados; o raciocínio conta nesse limite) e 2 novas tentativas. A rever com a avaliação da etapa 8.
- Instruções em inglês, com os requisitos no idioma da vaga.

## 2026-12-24 — Etapa 5: correções depois da conferência (decisão do autor)

- Log: `app/logging_setup.py` liga o nível INFO só para `app`. Sem isso, a linha de uso não aparecia no uvicorn. SDK e cliente HTTP ficam no nível padrão.
- Resposta descartada (recusa, `max_tokens`, sem texto) também registra o uso, porque os tokens são cobrados. `DiscardedResponseError` leva só o uso.
- Resposta 200 que não é JSON ou não tem o formato esperado vira 502. O SDK não valida o corpo, então o cliente confere `stop_reason`, `content` e `usage`.

## 2026-12-24 — Etapa 5: detalhes da implementação (proposta, aguarda o ok do autor)

- 504 também para os status 408 e 504 do provedor. Os outros erros (401, 402, 403, 429, 5xx, 529 e conexão) viram 503.
- 502 para qualquer `stop_reason` diferente de `end_turn`.
- Os erros de domínio são levantados fora do `except`, para a exceção original não ficar em `__context__`. Ela carrega o pedido e o corpo da resposta.
- Tempo limite por tentativa do SDK = 60 s, igual ao total. Por isso as novas tentativas só ajudam em falhas rápidas (429 e 5xx).
- Escape da vaga: `&` vira `&amp;` e `<` vira `&lt;` (tag `<job_posting>`). A troca é desfeita só em `requirement`, para um requisito copiado da vaga voltar como foi escrito; o trecho do portfólio não muda. O caractere de largura total U+FF1C passa; o risco é limitado pela conferência do trecho.
- Catálogo em blocos `<evidence id>`, com `<title>` e `<text>`. Prova sem o idioma pedido fica de fora.
- A rota documenta no OpenAPI os erros 422, 502, 503 e 504.
- Log: uma linha por chamada, `Chamada ao modelo: entrada=… saída=… cache_leitura=… cache_gravação=… custo_estimado_usd=… duração_s=…`. Nunca o texto da vaga, a resposta, a chave nem o corpo do erro do provedor.
- O custo é estimativa. Acima de 100 mil tokens de entrada, fica abaixo do real.
- O log de falha sai duas vezes: no cliente (com o status) e no serviço (com a duração).

## Riscos conhecidos da etapa 5

- Com `ANTHROPIC_LOG=debug`, o SDK registra as opções do pedido, com o texto da vaga. Não ligar em produção.
- O SDK lê `ANTHROPIC_BASE_URL` e `ANTHROPIC_AUTH_TOKEN` do ambiente. O código não fixa `base_url`.
- Nota de teste: o SDK 2.25.0 usa `httpx2` e autentica com `Authorization: Bearer`. Os testes usam `httpx2.MockTransport`.

## Limites conhecidos

- A conferência prova que o trecho existe na prova citada, não que ele comprova o requisito. Isso é medido na etapa 8.
- O nome do requisito vem do modelo e não é conferido com o texto da vaga.

## 2026-12-24 — Etapa 6: troca do Claude pelo Gemini grátis (decisão do autor)

- A API passa a usar o Gemini no plano grátis, no lugar do Claude Haiku 5.5, para não ter custo. "Primeiramente": a escolha pode ser revista.
- Substitui, da etapa 5: SDK e modelo, structured outputs da Anthropic, preços, `ANTHROPIC_API_KEY` e `ANTHROPIC_MODEL`. Continuam valendo o `Protocol`, a vaga tratada como dado, o limite de 60 s, os três erros do modelo, a conferência dos trechos e os testes sem rede.
- Consequência: no plano grátis, o Google pode usar o texto enviado e a resposta para melhorar os produtos dele, com revisão humana, e pede para não enviar dados pessoais (termos em vigor desde 2026-03-23, https://ai.google.dev/gemini-api/terms).

## 2026-12-24 — Etapa 6: aviso por região (decisão do autor)

- Os termos só permitem oferecer o plano grátis a usuários fora do Espaço Econômico Europeu, da Suíça e do Reino Unido. Quem está nessas regiões vê um aviso de que a análise não está disponível no país. O resto do portfólio abre para todos.
- Conta onde a pessoa está, não a empresa dela.

## 2026-12-24 — Etapa 6: escolhas técnicas (decisão do autor)

- `generateContent` por enquanto, e não a Interactions API. As duas aceitam JSON schema e `store=false`. A documentação chama o `generateContent` de legado, mas diz que ele continua com suporte. Alternativa: a Interactions, recomendada para projetos novos, que documenta códigos separados para cota do dia (`quota_exceeded`) e por minuto (`rate_limit_exceeded`).
- Modelo `gemini-3.5-flash-lite`, trocável por `GEMINI_MODEL`. Raciocínio `medium` (o padrão do modelo é `minimal`) e 16.000 tokens de saída, com o raciocínio na conta.
- Até 3 tentativas, dentro dos 60 s, feitas no nosso código e não no SDK, só para 429, 500, 502, 503. Espera a sugerida pelo Google, ou 2 s. Não insiste se a cota do dia acabou ou se a espera passa de 20 s.
- 403 `region_not_available`: "Esta análise ainda não está disponível no seu país. O resto do portfólio funciona normalmente."
- País ausente, inválido ou `XX` é bloqueado. `ALLOW_ANY_COUNTRY=true` libera, mas só com `ENVIRONMENT` igual a `development` ou `test`; com outro valor, a API não liga. O padrão é `production`.
- `GET /analyses/availability` devolve `{"available": true | false}`, com `Cache-Control: no-store`. O navegador precisa chamar a API direto: um intermediário trocaria o país do visitante pelo do servidor.

## 2026-12-24 — Etapa 6: detalhes da implementação (proposta, aguarda o ok do autor)

- `store=False` explícito: em projetos do Google criados desde 2026-10-26, o padrão do `generateContent` também é guardar o pedido. A documentação diz que esse registro só existe em projeto pago; o campo protege se a cobrança for ligada um dia. Ele não impede o uso dos dados previsto no plano grátis.
- Erros iguais aos da etapa 5. 408 e 504 do provedor viram 504; os outros, 503.
- Log: `Chamada ao modelo: entrada=… saída=… raciocínio=… cache=… duração_s=…`. Sem custo.
- `httpx2` vira dependência de produção, porque o cliente trata os erros de conexão dele.
- Lista em `app/region/countries.py`: 27 da UE, IS, LI, NO, GB, CH e os territórios da UE com código próprio (GF, GP, MQ, RE, YT, MF, AX).
- O 403 sai antes da validação da vaga. O corpo já foi lido, então JSON quebrado responde 422, também sem chamar o modelo.

## Riscos conhecidos da etapa 6

- Nada foi testado com o Gemini de verdade: nem o schema, nem a qualidade das respostas, nem o corpo do 429, que a documentação não descreve para o `generateContent`. Se o formato for outro, a API só insiste até 3 vezes.
- Os termos pedem para não enviar dados pessoais no plano grátis, e uma vaga colada pode ter nome ou e-mail do recrutador. Hoje a proteção é só o aviso.
- O país vem do IP: VPN engana, e a localização pode errar. A documentação da Vercel não diz se ela sobrescreve um `x-vercel-ip-country` enviado pelo cliente. Conferir na etapa 12, com a API no ar.

## 2026-12-29 — Sobrecarga do Gemini (decisão do autor)

- Às 15h33, o `gemini-3.5-flash-lite` recusou as 3 tentativas de uma análise com 503, em 18,5 s. Passa a até 5 tentativas, com esperas de 2, 4, 8 e 16 s, dentro dos mesmos 60 s. Diminui o erro, mas uma sobrecarga longa ainda derruba a análise.
- No pior caso, 150 análises com 5 tentativas passam da cota de 500. Aceitável: só acontece com sobrecarga o dia todo, e a pessoa vê o aviso de teto do dia.
- Modelo reserva `gemini-3.1-flash-lite`: medido nas 8 vagas de ajuste e reprovado, com 118 de 144 certas (meta: 85%) e 11 de 51 `meets` indevidos (meta: 3%). O gabarito está velho em Python e React para web, mas, mesmo descontando os dois, sobram 2 de 42 (4,8%): ele disse que o autor publicou apps nas lojas, sem prova.

## 2026-12-29 — Passos da candidatura fora dos requisitos (decisão do autor)

- Uma vaga real trazia "Submit a resume with your application" na lista de requisitos, e a análise respondeu "Não encontrei". A regra 3 das instruções só mandava pular benefícios e textos padrão; agora cita também os passos da candidatura.
- Medida antes de publicar, com o catálogo de 24/12, que é o do gabarito: 130 de 144 certas (eram 129), 0 de 51 `meets` indevidos, 0 trecho inventado e pegadinha sem mudança. Uma ligação foi feita à mão: "React Native e Expo" com "Experiência com React Native e Expo". Sem ela, 129.
- Na vaga real, com o catálogo atual, o item sumiu nas 3 rodadas. Os status de outros requisitos variaram entre as rodadas: tempo em startup saiu como `partial`, `meets` e `not_found`. As vagas reservadas não rodaram de novo.
