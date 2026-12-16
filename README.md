# Assistente Inteligente Multimodal para Análise de Processos de Contratação Pública

Trabalho Orientado: Protótipo de Aplicação Interativa Multimodal.
Pós-Graduação em IA Generativa e Aplicações com LLMs, PUC Minas (IEC), Prof. Maurício Rodrigues da Silva.

**Integrante:** Henrique Aparecido da Mota

O servidor que monta um processo de contratação (Lei 14.133/2021) recebe documentos em PDF e, muitas vezes, digitalizados por foto: Estudo Técnico Preliminar (ETP), Termo de Referência (TR) e Edital. Divergências entre eles são comuns. Por exemplo, o ETP prevê 120 notebooks, o TR fala em 100 e o edital marca um prazo diferente do TR. Hoje a conferência é manual.

O assistente:

1. **lê PDFs e imagens** com o Gemini (multimodal) e extrai os campos do processo em formato estruturado e validado (Pydantic);
2. **aponta inconsistências** entre os documentos (quantidades, prazos, valores, modalidade e critério de julgamento);
3. **responde dúvidas** sobre o processo e a Lei 14.133/2021 com RAG, citando a fonte;
4. **registra tokens, latência e custo** de cada chamada e estima o custo mensal.

> ⚠️ Protótipo acadêmico. Não substitui a análise da assessoria jurídica nem do controle interno.

---

## Como rodar do zero

Pré-requisitos: Python 3.11 ou mais novo (testado no 3.13), e uma chave gratuita do Gemini em <https://aistudio.google.com/apikey>.

> **Windows:** clone numa pasta de caminho curto, como `C:\projetos`. O Streamlit instala arquivos em pastas muito profundas e, somado ao nome longo do repositório, o caminho pode passar de 260 caracteres. Nesse caso, o `pip install` falha com `WinError 206` ("O nome do arquivo ou a extensão é muito grande"). Outra saída é habilitar os caminhos longos do Windows.

```bash
git clone https://github.com/HMotaDev/Prot-tipo-de-Aplica-o-Interativa-Multimodal.git
cd Prot-tipo-de-Aplica-o-Interativa-Multimodal

python -m venv .venv
# Windows:  .venv\Scripts\activate
# Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt

# Configure a chave (o .env não vai para o GitHub)
cp .env.example .env        # Windows: copy .env.example .env
# edite o .env e preencha GEMINI_API_KEY

streamlit run app/assistente.py
```

O app abre em <http://localhost:8501>. Para testar sem ter documentos próprios, deixe marcados os exemplos sintéticos (ETP, TR e Edital de notebooks) e clique em **Analisar documentos**.

### Com Docker (opcional)

```bash
docker build -t assistente-contratacoes .
docker run --env-file .env -p 8501:8501 assistente-contratacoes
```

### Testes e avaliação

```bash
pytest -q                                          # 24 testes unitários, sem rede e sem chave
python avaliacao/avaliar_rag.py --busca lexical    # acerto@k da busca, sem custo
python avaliacao/avaliar_rag.py --busca embeddings # acerto@k com embeddings do Gemini
python avaliacao/avaliar.py                        # avaliação completa (usa a API)
python avaliacao/avaliar.py --prompt-extracao v1   # compara versões de prompt
python avaliacao/avaliar.py --modelo gemini-3.5-flash-lite  # compara modelos
```

No plano gratuito, use `--pausa 5` se aparecer erro de cota (429). Os resultados ficam em `avaliacao/resultados/`.

---

## Arquitetura

```mermaid
flowchart LR
    U[Usuário] --> UI[app/assistente.py<br/>Streamlit]
    UI --> DOC[src/multimodal/documentos.py<br/>valida tipo, tamanho, páginas<br/>texto via PyMuPDF]
    DOC -->|imagem ou PDF escaneado| TR[transcrição<br/>Gemini multimodal]
    DOC --> EX[src/analise/extracao.py<br/>Gemini + JSON Schema<br/>validação Pydantic]
    TR --> EX
    EX --> INC[src/analise/inconsistencias.py<br/>regras em Python]
    EX --> SEG[src/analise/seguranca.py<br/>alerta de injeção<br/>revisão humana]
    EX --> RAG[src/rag/<br/>chunks + índice numpy<br/>gemini-embedding-001 ou TF-IDF]
    BL[(dados/base_legal<br/>Lei 14.133 resumida)] --> RAG
    RAG --> ASS[src/rag/assistente.py<br/>memória de janela + citação]
    CLI[src/llm/cliente.py<br/>retentativa, erros, custo] -.-> TR & EX & RAG & ASS
    CLI --> LOG[(logs/uso.csv)]
```

**Caminho de uma requisição:** upload → validação local (sem custo) → texto por PyMuPDF ou transcrição pelo Gemini → extração estruturada (arquivo original + texto de apoio) → validação Pydantic → regras de revisão humana e de injeção → comparação entre documentos → índice RAG → perguntas com citação. Toda chamada ao modelo passa por `ClienteGemini`, que tem tempo limite de 120 s, repete em caso de 429/5xx/queda de conexão (backoff exponencial de 2, 4, 8 e 16 s, 5 tentativas), traduz o erro para uma mensagem compreensível e grava tokens, latência e custo em `logs/uso.csv`.

### Estrutura do repositório

| Pasta | Conteúdo |
|---|---|
| `app/` | Interface Streamlit (só orquestra) |
| `src/llm/` | Cliente Gemini com retentativa, registro de uso e erros amigáveis |
| `src/multimodal/` | Leitura e validação de PDF e imagem |
| `src/analise/` | Extração estruturada, inconsistências, segurança e revisão humana |
| `src/rag/` | Chunking, índice vetorial, memória e assistente |
| `src/schemas.py` | Esquemas Pydantic das saídas |
| `prompts/` | Prompts versionados, com o histórico em `prompts/README.md` |
| `dados/exemplos/` | Documentos **sintéticos** (município fictício) e arquivos de erro |
| `dados/base_legal/` | Resumos didáticos de artigos da Lei 14.133/2021 |
| `avaliacao/` | Conjunto de teste (12 extrações, 1 processo, 12 perguntas) e scripts de medição |
| `testes/` | Testes unitários offline (pytest) |
| `docs/` | Relatório (`relatorio.md` e `relatorio.pdf`), prints e `gerar_pdf.py` (`pip install markdown`, depois `python docs/gerar_pdf.py`; usa o Chrome ou o Edge) |
| `REGISTRO_IA.md` | Registro do uso de assistentes de IA |

---

## Decisões de projeto

### Modelo

| | gemini-3.1-flash-lite (padrão) | gemini-3.5-flash-lite (alternativa) |
|---|---|---|
| Entrada (US$/1M tokens) | 0,25 | 0,30 |
| Saída (US$/1M tokens, inclui raciocínio) | 1,50 | 2,50 |
| Lê PDF e imagem direto | sim | sim |
| Saída em JSON Schema | sim | sim |
| Plano gratuito | sim | sim |
| Acerto no conjunto de teste (melhor rodada sem falha de API) | 24/25 | 24/25 |

Preços da página oficial (<https://aistudio.google.com/docs/pricing>, antiga ai.google.dev/gemini-api/docs/pricing), tarifa Standard, consultada em 15/12/2026.

O projeto foi planejado com o gemini-2.5-flash, mas a API recusa esse modelo para chaves novas (erro 404: "no longer available to new users") e indica o gemini-3.5-flash-lite no lugar, que tem o mesmo preço. Os dois modelos *lite* leem PDF e foto nativamente, o que dispensa OCR separado, e aceitam o JSON Schema gerado pelo Pydantic sem simplificação. Na avaliação, empataram em acerto (24/25). O 3.1-flash-lite virou o padrão porque custa menos por rodada (US$ 0,0118 a 0,0133, contra 0,0166 a 0,0168) e não teve falhas de API, enquanto o 3.5-flash-lite teve 503 e queda de conexão em 2 de 4 rodadas. Nenhum dos dois usou tokens de raciocínio: a coluna `tokens_raciocinio` ficou em 0 nas 183 chamadas registradas.

### Por que não usar OCR separado, LangChain ou ChromaDB

- **OCR (PaddleOCR):** o Gemini já lê imagens e PDFs escaneados. Um OCR local acrescentaria cerca de 1 GB de dependências e uma etapa a mais para dar errado. PDFs com camada de texto passam pelo PyMuPDF (grátis e local); só imagens e escaneados são transcritos pelo modelo.
- **ChromaDB/LangChain:** a base tem poucas dezenas de trechos. Busca por cosseno em numpy leva milissegundos e não exige instalação extra. O índice de embeddings fica em cache em `dados/indice/`, por conjunto de documentos.

### Inconsistências por regra, não por LLM

O LLM extrai os campos de cada documento; a comparação entre documentos é feita em Python. Assim a lista de divergências é reproduzível, testável (`testes/test_offline.py`) e não "alucina" uma inconsistência que não existe.

### Contexto: RAG + memória de janela

- **Chunk:** a base legal é dividida por artigo, que é a unidade de citação. Os documentos do processo são divididos em blocos de cerca de 900 caracteres por parágrafo, com sobreposição de um parágrafo.
- **Busca:** top-4 por cosseno com `gemini-embedding-001`. O modo lexical (TF-IDF local) serve de linha de base e de alternativa sem custo.
- **Memória:** janela deslizante com as últimas 4 trocas, mais um resumo fixo dos campos extraídos. As perguntas costumam ser curtas e encadeadas ("e o prazo?"); quatro trocas cobrem esse encadeamento sem fazer o custo crescer com a conversa. Um resumo por LLM custaria uma chamada a mais por turno sem ganho visível nesse uso.

### Segurança

- A chave fica só no `.env` ou nos Secrets da plataforma. Ela não aparece em log, tela ou repositório, e o `.gitignore` bloqueia o `.env`.
- **Dados que saem do computador:** o conteúdo dos documentos vai para a API do Google. No plano gratuito ele pode ser usado pelo Google para melhorar produtos. Por isso o projeto usa apenas documentos sintéticos.
- **Injeção de prompt:** o conteúdo do documento vai delimitado como dado, e os prompts mandam ignorar instruções dentro dele. Uma heurística alerta o usuário e manda o documento para revisão humana. O exemplo `tr_merenda_injecao.pdf` testa esse caso.
- **Alucinação:** a resposta só pode usar o contexto recuperado e precisa citar o trecho. Sem informação, o assistente diz que não encontrou (`encontrou_resposta=false`). A confiança baixa ou a falta de campo essencial marcam o documento para revisão humana.
- **Erros:** chave ausente ou inválida, cota esgotada, API fora do ar, sem internet, arquivo corrompido, tipo não suportado, imagem pequena, PDF com senha ou longo demais e saída fora do esquema geram mensagens com o que fazer (veja `src/llm/erros.py` e `src/multimodal/documentos.py`).

---

## Resultados

### Recuperação (acerto@k), 11 perguntas com fonte esperada

| Busca | acerto@1 | acerto@3 | acerto@5 |
|---|---|---|---|
| Lexical (TF-IDF) | 73% | 91% | 91% |
| Embeddings (gemini-embedding-001) | 100% | 100% | 100% |

A busca lexical errou a Q09 ("serviço contínuo pode vigorar"), porque o artigo usa "serviços e fornecimentos contínuos" e "vigência". Com embeddings, a fonte esperada ficou em 1º lugar nas 11 perguntas, inclusive na Q09 (`avaliacao/resultados/rag_embeddings_20261215_195516.json`).

### Extração e respostas

Saída de `avaliacao/avaliar.py` em 15/12/2026 (arquivos em `avaliacao/resultados/`), com busca por embeddings. O custo total é o de uma rodada completa: 25 casos, cerca de 31 chamadas.

| Modelo | Prompt de extração | Extração (12) | Processo (1) | Perguntas (12) | Custo total | Latência média da extração | Arquivo |
|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | v1 | 12/12 | 1/1 | 10/12 | US$ 0,0166 | 3,99 s | `20261215_195630_..._v1.json` |
| gemini-3.5-flash-lite | v2 | 12/12 | 1/1 | 11/12 | US$ 0,0168 | 4,52 s | `20261215_204715_..._v2.json` |
| gemini-3.1-flash-lite | v1 | 12/12 | 1/1 | 11/12 | US$ 0,0118 | 2,18 s | `20261215_204949_..._v1.json` |
| **gemini-3.1-flash-lite (padrão)** | **v2 (padrão)** | **12/12** | **1/1** | **11/12** | **US$ 0,0133** | **4,91 s** | `20261215_195908_..._padrao.json` |

**O que as falhas mostram:**

- **Q03 (erro em todas as rodadas):** a resposta sobre o termo de referência resume "definição do objeto, com natureza, quantitativos, prazo..." como "definição do objeto" e perde a palavra esperada. É um erro do prompt do assistente, registrado como limitação.
- **Q09 no 3.5-flash-lite com v1:** a resposta está certa ("até 5 (cinco) anos"), mas o critério procura o texto "5 anos". É um falso negativo do critério. O caso de teste e o critério não foram alterados depois de ver o resultado.
- **Duas rodadas do 3.5-flash-lite com v2 fizeram 20/25** por falhas da API (503, 429, uma chamada presa por 17 min e uma queda de conexão), e não por respostas erradas. Elas estão em `avaliacao/resultados/` (`20261215_195744` e `20261215_200420`) e ficaram fora da tabela. Por causa delas, o cliente ganhou tempo limite de 120 s e 5 tentativas; a rodada seguinte não teve falhas.
- **Versão do prompt:** neste conjunto, a v2 **não melhorou** a extração (12/12 nas duas versões e nos dois modelos). As diferenças na etapa de perguntas vêm da variação do modelo, porque o prompt do assistente é o mesmo nas duas rodadas.
- **Raciocínio ("thinking"):** 0 tokens nas 183 chamadas registradas. Os modelos *lite* não usaram raciocínio, então a saída cobrada é só o texto gerado.

## Custo

Fórmula usada no app (aba *Custos e uso*):

```
custo_mensal = usuários × 22 dias úteis × (processos/dia × custo_por_processo + perguntas/dia × custo_por_pergunta)
custo_por_processo = 3 documentos × (custo_extração + 30% × custo_transcrição)
custo_por_pergunta = custo_resposta + custo_embedding_da_pergunta
```

O valor de 30% é uma **premissa**: a fração de documentos escaneados ou em foto que precisam de transcrição. Os custos unitários são as **médias medidas** nas rodadas da avaliação (só chamadas com sucesso, arquivos `avaliacao/resultados/uso_*.csv`).

**Com o gemini-3.1-flash-lite (padrão):**

| Etapa | Chamadas | Tokens médios (entrada / saída) | Custo médio | Latência média |
|---|---|---|---|---|
| Extração | 10 | 1.341 / 326 | US$ 0,0008249 | 3,55 s |
| Transcrição (imagem) | 2 | 1.238 / 306 | US$ 0,0007685 | 1,96 s |
| Pergunta | 24 | 1.752 / 115 | US$ 0,0006100 | 2,72 s |
| Embedding da pergunta | 24 | 15 / 0 | US$ 0,0000022 | 0,47 s |

- custo_por_processo = 3 × (0,0008249 + 0,3 × 0,0007685) = **US$ 0,0031664**
- custo_por_pergunta = 0,0006100 + 0,0000022 = **US$ 0,0006122**
- **50 usuários, 2 processos e 10 perguntas por usuário por dia, 22 dias úteis:**
  50 × 22 × (2 × 0,0031664 + 10 × 0,0006122) = 1.100 × 0,0124548 = **US$ 13,70 por mês**, cerca de **R$ 75** a R$ 5,50 por dólar.

**Com o gemini-3.5-flash-lite (alternativa)**, pelas mesmas contas: extração US$ 0,0012502, transcrição US$ 0,0011514 e pergunta US$ 0,0007704 (com o embedding). Isso dá 3 × (0,0012502 + 0,3 × 0,0011514) = US$ 0,0047868 por processo e **US$ 19,01 por mês** (cerca de R$ 105).

A estimativa feita antes da medição, com o gemini-2.5-flash e tokens chutados (US$ 31 por mês), ficou mais que o dobro da medida. Os documentos sintéticos são curtos (de 1.200 a 1.500 tokens de entrada por extração), então processos reais, com documentos de dezenas de páginas, devem custar proporcionalmente mais na extração.

**Fora da fórmula do app:** indexar a base legal e os documentos para o RAG custou US$ 0,00056 numa chamada de embeddings (3.756 tokens, base legal + 5 documentos de exemplo). O cache em `dados/indice/` usa o hash do conjunto inteiro de textos, então só evita repetir o **mesmo** processo: cada processo novo é reindexado. Somando essa parcela, 50 × 22 × 2 × 0,00056 ≈ US$ 1,24, o total vai a cerca de **US$ 14,94 por mês** (R$ 82). Indexar a base legal uma vez e só os documentos a cada processo reduziria essa parcela.

## Limitações e próximos passos

- A base legal tem 19 trechos com resumos de artigos selecionados. Um produto precisaria da lei completa, dos decretos e da jurisprudência do TCU, com atualização.
- A comparação de itens entre documentos usa sobreposição de palavras. Descrições muito diferentes do mesmo item podem passar despercebidas.
- O app compara todos os documentos analisados entre si. Analisar documentos de processos diferentes juntos gera divergências falsas: analise um processo por vez.
- A avaliação tem 25 casos sintéticos e uma rodada por configuração. O assistente ainda resume listas da lei (Q03), e o critério "texto contido" não aceita números por extenso ("5 (cinco) anos").
- Não há autenticação, nem histórico persistente, nem trilha de auditoria. O `logs/uso.csv` é local.
- Para dados reais de órgãos públicos, seria preciso usar a API paga ou o Vertex AI, que não usam os dados para treino, e avaliar a LGPD.

## Créditos

- Estrutura sugerida pelo guia do trabalho (Prof. Maurício Rodrigues da Silva).
- Documentos de exemplo gerados por `dados/gerar_exemplos.py`: são todos fictícios.
- Resumos da Lei 14.133/2021 parafraseados do texto oficial (planalto.gov.br).
- Desenvolvimento com apoio de assistentes de IA (ChatGPT e Claude), conforme `REGISTRO_IA.md`.
