# Assistente Inteligente Multimodal para Análise de Processos de Contratação Pública

Trabalho Orientado: Protótipo de Aplicação Interativa Multimodal.
Pós-Graduação em IA Generativa e Aplicações com LLMs, PUC Minas (IEC), Prof. Maurício Rodrigues da Silva.

**Integrantes:** Henrique Aparecido da Mota *(complete com os demais integrantes do grupo)*

O servidor que monta um processo de contratação (Lei 14.133/2021) recebe documentos em PDF e, muitas vezes, digitalizados por foto: Estudo Técnico Preliminar (ETP), Termo de Referência (TR) e Edital. Divergências entre eles são comuns. Por exemplo, o ETP prevê 120 notebooks, o TR fala em 100 e o edital marca um prazo diferente do TR. Hoje a conferência é manual.

O assistente:

1. **lê PDFs e imagens** com o Gemini (multimodal) e extrai os campos do processo em formato estruturado e validado (Pydantic);
2. **aponta inconsistências** entre os documentos (quantidades, prazos, valores, modalidade e critério de julgamento);
3. **responde dúvidas** sobre o processo e a Lei 14.133/2021 com RAG, citando a fonte;
4. **registra tokens, latência e custo** de cada chamada e estima o custo mensal.

> ⚠️ Protótipo acadêmico. Não substitui a análise da assessoria jurídica nem do controle interno.

---

## Como rodar do zero

Pré-requisitos: Python 3.11 ou mais novo, e uma chave gratuita do Gemini em <https://aistudio.google.com/apikey>.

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
pytest -q                                          # 23 testes unitários, sem rede e sem chave
python avaliacao/avaliar_rag.py --busca lexical    # acerto@k da busca, sem custo
python avaliacao/avaliar_rag.py --busca embeddings # acerto@k com embeddings do Gemini
python avaliacao/avaliar.py                        # avaliação completa (usa a API)
python avaliacao/avaliar.py --prompt-extracao v1   # compara versões de prompt
python avaliacao/avaliar.py --modelo gemini-3.1-flash-lite  # compara modelos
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

**Caminho de uma requisição:** upload → validação local (sem custo) → texto por PyMuPDF ou transcrição pelo Gemini → extração estruturada (arquivo original + texto de apoio) → validação Pydantic → regras de revisão humana e de injeção → comparação entre documentos → índice RAG → perguntas com citação. Toda chamada ao modelo passa por `ClienteGemini`, que repete em caso de 429/5xx/queda de conexão (backoff exponencial, 3 tentativas), traduz o erro para uma mensagem compreensível e grava tokens, latência e custo em `logs/uso.csv`.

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
| `REGISTRO_IA.md` | Registro do uso de assistentes de IA |

---

## Decisões de projeto

### Modelo

| | gemini-2.5-flash (padrão) | gemini-3.1-flash-lite (alternativa) |
|---|---|---|
| Entrada (US$/1M tokens) | 0,30 | 0,25 |
| Saída (US$/1M tokens, inclui raciocínio) | 2,50 | 1,50 |
| Lê PDF e imagem direto | sim | sim |
| Saída em JSON Schema | sim | sim |
| Plano gratuito | sim | sim |

Preços da página oficial (<https://ai.google.dev/gemini-api/docs/pricing>), consultada em 15/12/2026.

O gemini-2.5-flash foi escolhido como padrão por ler PDF e foto nativamente, o que dispensa OCR separado. Ele também tem saída estruturada por JSON Schema, plano gratuito para o protótipo e custo baixo. O 3.1-flash-lite é ainda mais barato e entra na comparação pelo `avaliar.py`: se acertar o mesmo no conjunto de teste, vira o padrão. O 2.5-flash usa "raciocínio" por padrão; esses tokens são cobrados como saída e aparecem na coluna `tokens_raciocinio` do log.

### Por que não usar OCR separado, LangChain ou ChromaDB

- **OCR (PaddleOCR):** o Gemini já lê imagens e PDFs escaneados. Um OCR local acrescentaria cerca de 1 GB de dependências e uma etapa a mais para dar errado. PDFs com camada de texto passam pelo PyMuPDF (grátis e local); só imagens e escaneados são transcritos pelo modelo.
- **ChromaDB/LangChain:** a base tem poucas dezenas de trechos. Busca por cosseno em numpy leva milissegundos e não exige instalação extra. O índice de embeddings fica em cache em `dados/indice/`.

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
| Embeddings (gemini-embedding-001) | *rodar `avaliar_rag.py --busca embeddings`* | | |

A busca lexical errou a Q09 ("serviço contínuo pode vigorar"), porque o artigo usa "serviços e fornecimentos contínuos" e "vigência". É o tipo de sinônimo que os embeddings devem resolver.

### Extração e respostas

Preencha com a saída de `avaliacao/avaliar.py` (arquivos em `avaliacao/resultados/`):

| Modelo | Prompt de extração | Extração (12) | Processo (1) | Perguntas (12) | Custo total | Latência média da extração |
|---|---|---|---|---|---|---|
| gemini-2.5-flash | v1 | | | | | |
| gemini-2.5-flash | v2 | | | | | |
| gemini-3.1-flash-lite | v2 | | | | | |

## Custo

Fórmula usada no app (aba *Custos e uso*), com os custos médios medidos em `logs/uso.csv`:

```
custo_mensal = usuários × 22 dias úteis × (processos/dia × custo_por_processo + perguntas/dia × custo_por_pergunta)
custo_por_processo = 3 documentos × (custo_extração + 30% × custo_transcrição)
```

Estimativa prévia, antes da medição, para o cenário de **50 usuários, 2 processos e 10 perguntas por usuário por dia** com o gemini-2.5-flash:

- extração de um documento de 2 páginas: cerca de 3.000 tokens de entrada e 500 de saída, ou seja, 3.000 × 0,30/10⁶ + 500 × 2,50/10⁶ ≈ **US$ 0,0022**;
- pergunta: cerca de 2.500 tokens de entrada e 300 de saída ≈ **US$ 0,0015**;
- mês: 50 × 22 × (2 × 3 × 0,0022 + 10 × 0,0015) = 1.100 × 0,0282 ≈ **US$ 31**, ou cerca de **R$ 171** a R$ 5,50 por dólar.

Substitua esses números pelos medidos depois de rodar `avaliar.py`. Os tokens de raciocínio podem aumentar o custo de saída.

## Limitações e próximos passos

- A base legal tem 19 trechos com resumos de artigos selecionados. Um produto precisaria da lei completa, dos decretos e da jurisprudência do TCU, com atualização.
- A comparação de itens entre documentos usa sobreposição de palavras. Descrições muito diferentes do mesmo item podem passar despercebidas.
- Não há autenticação, nem histórico persistente, nem trilha de auditoria. O `logs/uso.csv` é local.
- Para dados reais de órgãos públicos, seria preciso usar a API paga ou o Vertex AI, que não usam os dados para treino, e avaliar a LGPD.

## Créditos

- Estrutura sugerida pelo guia do trabalho (Prof. Maurício Rodrigues da Silva).
- Documentos de exemplo gerados por `dados/gerar_exemplos.py`: são todos fictícios.
- Resumos da Lei 14.133/2021 parafraseados do texto oficial (planalto.gov.br).
- Desenvolvimento com apoio de assistentes de IA (ChatGPT e Claude), conforme `REGISTRO_IA.md`.
