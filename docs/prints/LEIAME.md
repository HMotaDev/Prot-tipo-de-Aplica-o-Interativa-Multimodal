# Prints do relatório

Capturas do app (`streamlit run app/assistente.py`, modelo gemini-3.1-flash-lite) usadas em `docs/relatorio.md`,
tiradas em 15/12/2026 com chamadas reais à API. O navegador (Chrome, via Playwright) foi automatizado para clicar
como um usuário, e as capturas foram recortadas para tirar áreas vazias.
Nenhuma mostra a chave da API. A barra lateral só exibe "Chave da API configurada". O print sem chave foi feito
com `GEMINI_API_KEY=sua-chave-aqui` só no processo do app, sem alterar o `.env`.

| Arquivo | Tela |
|---|---|
| `01_documentos_notebooks.png` | Aba Documentos: ETP, TR e Edital de notebooks analisados |
| `02_inconsistencias_notebooks.png` | Aba Inconsistências: 120 × 100 notebooks e 30 × 45 dias |
| `03_perguntas_fontes.png` | Aba Perguntas: resposta com as fontes abertas |
| `04_imagem_escaneada.png` | TR digitalizado (foto JPG) transcrito e extraído |
| `05_alerta_injecao.png` | Alerta de injeção de prompt no `tr_merenda_injecao.pdf` |
| `06_erro_arquivo_corrompido.png` | Erro amigável para `arquivo_corrompido.pdf` |
| `07_erro_sem_chave.png` | App sem chave configurada |
| `08_custos_uso.png` | Aba Custos e uso com a estimativa mensal |
