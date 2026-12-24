# Decisões da análise da vaga

> Contrato da análise e conferência dos trechos (etapa 4). Cada decisão tem data. "Decisão do autor" marca o que o Enzo aprovou em 2026-12-24; "proposta, aguarda o ok do autor", o que o código já faz mas ele ainda não aprovou.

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

## Propostas

### 2026-12-24 — Status HTTP do `text_too_long` (proposta, aguarda o ok do autor)

- 422, igual aos outros erros de validação. Alternativa: 413.
- Se o pedido tiver outros erros junto, `text_too_long` e `text_too_short` vencem.

### 2026-12-24 — Contagem do limite de 10.000 (proposta, aguarda o ok do autor)

- Conta caracteres Unicode do texto como chegou, com os espaços das pontas. Um emoji simples conta 1; no `length` do JavaScript conta 2, então o contador do site precisa usar `[...texto].length`.

### 2026-12-24 — Erro e contagem do mínimo (proposta, aguarda o ok do autor)

- Código próprio `text_too_short`, 422, com o mínimo na mensagem e sem repetir o texto. Texto vazio, só com espaços ou só com caracteres invisíveis também sai com ele.
- O mínimo não conta os espaços das pontas nem os caracteres invisíveis (categorias Unicode Cc e Cf). Quebra de linha e tab no meio do texto contam.

### 2026-12-24 — Entrada fechada, no campo `text` (proposta, aguarda o ok do autor)

- O texto da vaga vai no campo `text`. Campo desconhecido é recusado com `invalid_request`.
- Texto com metade de um emoji (surrogate solto) também: ele não vira UTF-8 e quebraria a chamada ao modelo.

### 2026-12-24 — Formato da saída (proposta, aguarda o ok do autor)

- `{"requirements": [{"requirement", "status", "excerpt", "url"}]}`. Em `not_found`, `excerpt` e `url` saem `null`.
- O trecho sai com os espaços e as quebras de linha já trocados por um espaço só.

### 2026-12-24 — Detalhes da conferência (proposta, aguarda o ok do autor)

- Palavra é feita de letras, números e sublinhado. Hífen, ponto e outros sinais separam: "Java" vale em "Java-based" e valeria em "Java.x"; "C" valeria em "C#".
- Acento decomposto e acento inteiro são iguais (NFC). Trecho sem nenhuma letra ou número reprova.
- Não há tamanho mínimo do trecho: uma palavra curta e solta da prova, como "de" ou "e", passa.

### 2026-12-24 — Contrato com o modelo (proposta, aguarda o ok do autor)

- Resposta fechada: `requirement`, `status`, `evidence_id` e `excerpt`; campo desconhecido, inclusive de link, invalida a resposta inteira. O erro não carrega o conteúdo recebido.
- O `Protocol` recebe o texto e o idioma e devolve o JSON bruto. A etapa 5 pode mudar essa assinatura, porque o pedido leva o catálogo e o registro de custo precisa dos tokens.

## Limites conhecidos

- A conferência prova que o trecho existe na prova citada, não que ele comprova o requisito. Isso é medido na etapa 6.
- O nome do requisito vem do modelo e não é conferido com o texto da vaga.
