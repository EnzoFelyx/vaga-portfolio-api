"""Países em que a análise não é oferecida, porque o plano grátis do Gemini não permite.

Fonte: termos adicionais da Gemini API (https://ai.google.dev/gemini-api/terms), em vigor desde
2026-03-23 e conferidos em 2026-12-24: o plano grátis não pode ser oferecido a usuários no Espaço
Econômico Europeu, na Suíça e no Reino Unido. Revisar esta lista se os termos mudarem.
"""

# 27 países da União Europeia.
EU_COUNTRIES = frozenset(
    [
        "AT",
        "BE",
        "BG",
        "HR",
        "CY",
        "CZ",
        "DK",
        "EE",
        "FI",
        "FR",
        "DE",
        "GR",
        "HU",
        "IE",
        "IT",
        "LV",
        "LT",
        "LU",
        "MT",
        "NL",
        "PL",
        "PT",
        "RO",
        "SK",
        "SI",
        "ES",
        "SE",
    ]
)
# Islândia, Liechtenstein e Noruega completam o Espaço Econômico Europeu.
EEA_EXTRA_COUNTRIES = frozenset(["IS", "LI", "NO"])
# Reino Unido e Suíça, nomeados à parte nos termos.
OTHER_COUNTRIES = frozenset(["GB", "CH"])
# Territórios que fazem parte da UE e têm código ISO próprio: Guiana Francesa, Guadalupe,
# Martinica, Reunião, Mayotte, São Martinho (parte francesa) e Åland.
EU_TERRITORIES = frozenset(["GF", "GP", "MQ", "RE", "YT", "MF", "AX"])

BLOCKED_COUNTRIES = EU_COUNTRIES | EEA_EXTRA_COUNTRIES | OTHER_COUNTRIES | EU_TERRITORIES
