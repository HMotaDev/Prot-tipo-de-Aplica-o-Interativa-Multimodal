# Registro do uso de assistentes de IA

Este arquivo registra onde assistentes de IA ajudaram no projeto, o que foi aceito, corrigido ou rejeitado, e por quê. Todo o código foi revisado e os integrantes respondem por ele.

| Data | Ferramenta | Para quê | O que foi feito com a sugestão |
|---|---|---|---|
| 15/12/2026 | ChatGPT | Escolher o tema e conferir se a proposta atendia ao guia do trabalho | **Aceito:** tema de análise de processos de contratação pública (ETP, TR e Edital), com o checklist dos 7 requisitos e os 10 cenários de teste iniciais. |
| 15/12/2026 | ChatGPT | Arquitetura inicial | **Corrigido:** a proposta anterior usava React + FastAPI. O guia exige Gradio ou Streamlit, então a interface foi feita em Streamlit (o próprio ChatGPT apontou o problema ao reler o guia). |
| 15/12/2026 | ChatGPT | Pilha técnica sugerida: PaddleOCR, LangChain, ChromaDB e embeddings locais BGE-M3 | **Rejeitado.** O Gemini já lê PDF e imagem, então um OCR local seria redundante e pesado. Com poucas dezenas de trechos, numpy resolve a busca sem LangChain nem ChromaDB. Embeddings locais exigiriam baixar um modelo grande, ruim para instalar do zero e para publicar com 1 a 3 GB de memória; foram usados embeddings por API (`gemini-embedding-001`). |
| 15/12/2026 | Claude | Gerar a estrutura do repositório, o cliente Gemini, os esquemas, a interface e os testes | **Aceito com revisão.** O código foi lido, os testes rodados (`pytest`, 23 testes) e o fluxo da interface conferido com um cliente simulado. |
| 15/12/2026 | Claude | Comparar documentos com o próprio LLM | **Rejeitado:** a comparação entre ETP, TR e Edital ficou em regras Python sobre os campos extraídos. É reproduzível, testável e não inventa divergências. |
| 15/12/2026 | Claude | Regex de divisão de parágrafos (`chunking.py`) | **Corrigido:** a primeira versão usava um grupo de captura no `re.split`, o que inseria fragmentos soltos (como ".1") entre os trechos. Trocado por grupo não capturante. |
| 15/12/2026 | Claude | Formatação de valores em reais na descrição de inconsistências | **Corrigido:** a primeira versão trocava pontos e vírgulas na frase inteira, inclusive no percentual. Foi criada a função `brl()` só para o valor. |
| 15/12/2026 | Claude | Base legal para o RAG | **Aceito com ressalva:** os artigos foram resumidos (paráfrase), não copiados. Devem ser conferidos com o texto oficial no Planalto antes de qualquer uso real; os valores de dispensa foram omitidos de propósito porque mudam por decreto. |
| 15/12/2026 | Claude | Documentos de teste | **Aceito:** documentos sintéticos de um município fictício, sem nomes, CPF, CNPJ ou dados de clientes, como exigem as regras do trabalho. |
| 15/12/2026 | Claude (VS Code) | Instalar o ambiente no Python 3.13 do Windows | **Corrigido:** `pillow==13.0.0.post1` não existe no PyPI e quebrava o `pip install -r requirements.txt`. Fixado em `pillow==13.0.0`, a versão publicada mais próxima. As demais versões instalaram como estavam e os 23 testes passaram. |
| 15/12/2026 | Claude (VS Code) | Primeira chamada real à API (extração do `tr_notebooks.pdf`) | **Corrigido:** a API devolveu 404 para o `gemini-2.5-flash` ("no longer available to new users"), embora ele apareça na listagem de modelos. O padrão passou a ser o `gemini-3.5-flash-lite`, indicado pela própria API, com o mesmo preço (US$ 0,30 / 2,50 por 1M tokens, aistudio.google.com/docs/pricing). O preço do `gemini-3.5-flash` saiu da tabela porque não consta na página. O erro 404 agora mostra o motivo dado pela API. O esquema Pydantic (`$defs`, `anyOf` com null, `Literal`) foi aceito sem simplificação pelos três modelos testados. |

## Como manter

Acrescente uma linha a cada uso relevante (prompt reescrito, bug corrigido com ajuda da IA, sugestão descartada). Inclua principalmente o que foi **rejeitado ou corrigido** e o motivo.
