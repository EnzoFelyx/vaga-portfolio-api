# Briefing: vaga-portfolio-api
## Resumo
API pequena em Python com IA: a pessoa cola o texto de uma vaga e recebe cada requisito como "atende", "atende em parte" ou "não encontrei", com a prova no portfólio do autor (trecho exato e link). A tela fica no site do portfólio, em outro repositório, e não faz parte deste projeto.

## Requisitos
- Implementar API em Python 3.15 com FastAPI e Pydantic; uv para dependências, ruff, mypy strict e pytest.
- Validar as entradas com Pydantic, inclusive o tamanho do texto da vaga.
- Mandar o texto da vaga, junto com o catálogo de provas, ao Claude Haiku 5.5 pela API da Anthropic, atrás de um Protocol. Os testes automáticos usam um modelo falso e nunca gastam crédito.
- O modelo aponta, para cada requisito, uma prova do catálogo e o trecho exato; o código confere se o trecho existe naquela prova. Se não existir, o item vira "não encontrei".
- Expor endpoint de saúde GET /health e rota para análise de vagas com validação de entrada separada das instruções.
- Aplicar formato único de erro: code fixo e message em pt-BR, sem detalhe interno.
- Configurar CORS só para https://enzofelyx-dev.vercel.app.
- Catálogo de provas: arquivo com trechos do que já está publicado (site, estudos de caso e currículo), cada um com código e link, gerado por script. Cerca de 45 mil caracteres: cabe inteiro no pedido.
- Não guardar nem registrar em log o texto da vaga, porque pode ter dados pessoais.
- Sem banco de dados e sem busca por similaridade.
- Identificadores e rotas em inglês; mensagens para a pessoa em pt-BR.
- Hospedagem na Vercel, plano grátis, projeto separado do site, só na etapa de publicação.
- Repositório privado por enquanto. Verificações no GitHub Actions em cada PR.

## Telas e fluxos
- Fluxo de requisição: uma rota POST, com nome em inglês, recebe o texto da vaga e devolve a lista de requisitos com status, trecho e link da prova.
- Fluxo de erro: código HTTP certo e mensagem amigável em pt-BR quando a IA falha ou a entrada é inválida, sem repetir o texto enviado.

## Etapas do plano, nesta ordem
1. Projeto e rota de saúde: uv, ruff, mypy, pytest, create_app, configuração lida do ambiente num lugar só (se faltar algo obrigatório, a API não liga e diz o que falta), GET /health e README curto.
2. Erros e testes no GitHub: formato único de erro (code fixo e message em pt-BR, sem detalhe interno), erro 422 sem repetir o texto enviado, tratamento de rota inexistente e falha inesperada, CORS só para https://enzofelyx-dev.vercel.app e GitHub Actions rodando as quatro verificações.
3. Catálogo de provas: script que gera o arquivo a partir do site e do currículo, e teste que avisa se um link ou trecho deixou de existir.
4. Análise da vaga: chamada ao modelo, resposta em formato fechado, conferência dos trechos no código e testes com respostas falsas, incluindo texto que tenta dar ordens ao modelo.
5. Avaliação: 12 vagas anotadas à mão pelo autor, metas gravadas antes de rodar e relatório. Metas: pelo menos 85% dos requisitos certos, no máximo 3% de "atende" quando o certo é "não encontrei", 0 trechos inventados, 0 de 2 pegadinhas mudando o resultado.
6. Publicação: limite de uso por visitante, teto de gasto, API no ar e testes de integração contra o serviço rodando.
Etapa com mais de 7 tarefas deve ser dividida.

## Fica de fora
Tela, login, histórico de vagas, nota geral de 0 a 100, leitura de vaga por link e geração de carta ou currículo.

## Dúvidas em aberto
- Definir rota específica do endpoint para análise de vagas.
- Especificar limites de tamanho máximo de texto permitido na entrada da vaga e estratégia de fallback caso exceda.
- Abrir a conta de API paga (só na etapa 5).
- Mostrar ao visitante o que falta no perfil.
- Quando o repositório fica público.
