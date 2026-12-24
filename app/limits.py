"""Limites de entrada da API, num lugar neutro (usado pela análise e pelos erros)."""

# Limite do texto da vaga, em caracteres. Acima disso a API recusa; o texto nunca é cortado.
MAX_JOB_TEXT_LENGTH = 10_000
# Mínimo do texto da vaga, sem contar espaços nas pontas nem caracteres invisíveis.
MIN_JOB_TEXT_LENGTH = 50
# Tipo do erro de validação que o handler traduz para o código `text_too_long`.
TEXT_TOO_LONG_ERROR_TYPE = "text_too_long"
# Idem, para o código `text_too_short`.
TEXT_TOO_SHORT_ERROR_TYPE = "text_too_short"
