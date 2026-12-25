"""Ponto de entrada da Vercel, que procura uma variável `app` pronta (`tool.vercel.entrypoint`).

Importar este arquivo monta a API e exige todas as variáveis de ambiente. Localmente e nos testes,
use `create_app`.
"""

from app.main import create_app

app = create_app()
