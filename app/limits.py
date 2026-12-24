"""Limites da API, num lugar neutro (usados pela análise, pela contagem e pelos erros)."""

# Limite do texto da vaga, em caracteres. Acima disso a API recusa; o texto nunca é cortado.
MAX_JOB_TEXT_LENGTH = 10_000
# Mínimo do texto da vaga, sem contar espaços nas pontas nem caracteres invisíveis.
MIN_JOB_TEXT_LENGTH = 50
# Tipo do erro de validação que o handler traduz para o código `text_too_long`.
TEXT_TOO_LONG_ERROR_TYPE = "text_too_long"
# Idem, para o código `text_too_short`.
TEXT_TOO_SHORT_ERROR_TYPE = "text_too_short"

# Corpo do pedido, em bytes. O texto da vaga (10.000 caracteres) cabe com folga mesmo escapado
# em JSON (até 12 bytes por caractere); acima disso o pedido é recusado antes da rota.
MAX_BODY_BYTES = 128 * 1024

# Tamanho máximo do código do captcha (o Turnstile documenta até 2.048 caracteres).
MAX_CAPTCHA_TOKEN_LENGTH = 2048

# Análises por visitante e por dia. O visitante é o IP (IPv6 agrupado em /64).
VISITOR_DAILY_LIMIT = 10
# Análises no total, por dia. Cada análise faz até 3 tentativas no Gemini (a chamada tenta de novo
# em falha passageira): 150 x 3 = 450, abaixo de 500 chamadas por dia, o limite do plano grátis
# relatado por usuário (número não oficial; o autor confere no AI Studio, etapa 11).
DAILY_LIMIT = 150
