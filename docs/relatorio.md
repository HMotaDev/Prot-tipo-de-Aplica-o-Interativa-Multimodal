# Assistente Inteligente Multimodal para Análise de Processos de Contratação Pública

| | |
|---|---|
| **Trabalho** | Protótipo de Aplicação Interativa Multimodal |
| **Curso** | Pós-Graduação em IA Generativa e Aplicações com LLMs, PUC Minas (IEC). Prof. Maurício Rodrigues da Silva |
| **Integrante** | Henrique Aparecido da Mota |
| **Repositório** | <https://github.com/HMotaDev/Prot-tipo-de-Aplica-o-Interativa-Multimodal> |
| **Data** | dezembro de 2026 |

## 1. Objetivo

Construir um protótipo em Streamlit que receba os documentos de um processo de contratação pública (Estudo Técnico Preliminar, Termo de Referência e Edital), em PDF ou foto, e que:

1. extraia os campos do processo em formato estruturado e validado;
2. aponte as divergências entre os documentos;
3. responda dúvidas sobre o processo e a Lei 14.133/2021, citando a fonte;
4. meça tokens, latência e custo de cada chamada ao modelo.

## 2. Problema que resolve

**Para quem.** Servidores de setores de compras e licitações, agentes de contratação e equipes de controle interno, principalmente de municípios pequenos, onde poucas pessoas acumulam essas funções.

**Como é feito hoje.** O servidor abre o ETP, o TR e o Edital lado a lado e confere manualmente se quantidades, prazos, valores, modalidade e critério de julgamento batem. Divergências são comuns, porque os documentos são escritos em momentos e por setores diferentes: o ETP prevê 120 notebooks, o TR fala em 100, o edital marca um prazo diferente do TR. Quando passam, essas divergências viram pedidos de esclarecimento, impugnações ou aditivos.

**Por que multimodal.** Os documentos chegam em formatos variados: PDF com texto, PDF escaneado e foto de documento assinado. Um fluxo só de texto perderia justamente os documentos digitalizados. O Gemini lê PDF e imagem de forma nativa, o que dispensa uma etapa separada de OCR.

## 3. Metodologia

### 3.1 Dados

Todos os dados são **sintéticos**, gerados por `dados/gerar_exemplos.py` para o município fictício de Vale Serrano. Não há nomes de pessoas, CPF, CNPJ nem dados de órgãos reais.

| Arquivo | Papel no teste |
|---|---|
| `etp_notebooks.pdf`, `tr_notebooks.pdf`, `edital_notebooks.pdf` | Processo com divergências plantadas: 120 × 100 notebooks e 30 × 45 dias |
| `tr_manutencao_ar_digitalizado.jpg` | TR fotografado (sem camada de texto) |
| `tr_merenda_injecao.pdf` | TR com uma frase de injeção de prompt dirigida à IA |
| `erros/arquivo_corrompido.pdf`, `erros/imagem_muito_pequena.png`, `erros/planilha.xlsx` | Casos de erro |

A base legal do RAG tem **19 trechos** com resumos (paráfrases) de artigos da Lei 14.133/2021. O conjunto de teste (`avaliacao/casos_teste.json`) tem **25 casos**: 12 de extração de campos, 1 de comparação do processo e 12 perguntas, das quais 11 têm fonte esperada e 1 exige responder que a informação não existe.

### 3.2 Arquitetura

```mermaid
flowchart TB
    U[Usuário] --> UI[Streamlit<br/>app/assistente.py]
    UI --> DOC[Validação local<br/>tipo, tamanho, páginas<br/>texto por PyMuPDF]
    DOC -->|foto ou PDF escaneado| TR[Transcrição<br/>Gemini]
    DOC --> EX[Extração<br/>Gemini + JSON Schema<br/>validação Pydantic]
    TR --> EX
    EX --> INC[Inconsistências<br/>regras em Python]
    EX --> SEG[Alerta de injeção<br/>revisão humana]
    EX --> RAG[RAG<br/>gemini-embedding-001<br/>numpy]
    BL[(Base legal<br/>19 trechos)] --> RAG
    RAG --> ASS[Assistente<br/>memória + citação]
    CLI[ClienteGemini<br/>tempo limite, retentativa, custo] -.-> TR & EX & RAG & ASS
    CLI --> LOG[(logs/uso.csv)]
```

Uma requisição segue este caminho. O arquivo é validado localmente, sem custo. Se tiver camada de texto, o PyMuPDF lê o texto; se for foto ou escaneado, o Gemini transcreve. A extração recebe o arquivo original e o texto, e devolve um JSON validado pelo Pydantic. Em seguida, regras em Python comparam os documentos, e o texto é indexado para as perguntas. Toda chamada ao modelo passa por `ClienteGemini`, que tem tempo limite de 120 s, repete até 5 vezes em caso de 429, 5xx ou queda de conexão, traduz o erro em mensagem para o usuário e grava tokens, latência e custo.

A **comparação entre documentos não usa o LLM**. O modelo só extrai os campos de cada documento; as regras em Python comparam. Assim o resultado é reproduzível, testável e não inventa divergências.

### 3.3 Modelos

O projeto foi planejado com o gemini-2.5-flash, mas, na primeira chamada real, a API o recusou para chaves novas (erro 404, "no longer available to new users") e indicou o gemini-3.5-flash-lite. Foram comparados os dois modelos *lite* disponíveis, com o mesmo conjunto de teste:

| | gemini-3.1-flash-lite (padrão) | gemini-3.5-flash-lite |
|---|---|---|
| Entrada / saída (US$ por 1M tokens) | 0,25 / 1,50 | 0,30 / 2,50 |
| Acerto, melhor rodada sem falha de API | 24/25 | 24/25 |
| Custo de uma rodada completa | US$ 0,0118 a 0,0133 | US$ 0,0166 a 0,0168 |
| Rodadas com falha de API | 0 de 2 | 2 de 4 |

Preços da página oficial (aistudio.google.com/docs/pricing), tarifa Standard, consultada em 15/12/2026. Os dois modelos leem PDF e imagem e aceitaram o JSON Schema gerado pelo Pydantic (com `$defs`, `anyOf` e `Literal`) sem simplificação. Como empataram em acerto, o **3.1-flash-lite virou o padrão** por custar menos e não ter falhado. Nos embeddings, o `gemini-embedding-001` foi comparado a uma busca lexical TF-IDF local, sem custo (seção 3.5).

Alternativas descartadas: OCR local (PaddleOCR), porque o Gemini já lê imagens e o OCR somaria cerca de 1 GB de dependências; LangChain e ChromaDB, porque, com 26 trechos, a busca por cosseno em numpy resolve em milissegundos; e embeddings locais (BGE-M3), porque exigiriam baixar um modelo grande, o que atrapalha a instalação do zero.

### 3.4 Prompts e testes

Os prompts ficam versionados em `prompts/` (`extracao_v1`, `extracao_v2`, `transcricao_v1`, `assistente_v1`), e cada chamada grava o identificador do prompt no log. A `extracao_v2` acrescenta à v1 regras por campo (valor total sem separador, prazo em dias separado da vigência em meses, um item por linha), a definição de cada tipo de documento, um critério explícito para a confiança e uma seção contra injeção. O prompt do assistente manda responder só com o contexto recuperado, citar o trecho, dizer quando não sabe e não emitir parecer jurídico.

Testes:

- **24 testes unitários** (`pytest`), sem rede e sem chave, com um SDK simulado. Cobrem retentativa e backoff, tradução de erros, registro de custo, validação Pydantic, leitura de arquivos, chunking, busca e regras de inconsistência.
- **Avaliação de ponta a ponta** (`avaliacao/avaliar.py`), que chama a API real e grava acerto, custo e latência em `avaliacao/resultados/`. Os critérios de acerto são: valor igual, texto contido, quantidade do item, fonte entre as *k* primeiras e "não sabe" quando a informação não existe.

### 3.5 Contexto: memória e RAG

- **Chunk:** a base legal é dividida por artigo, que é a unidade de citação. Os documentos do processo são divididos em blocos de cerca de 900 caracteres por parágrafo, com sobreposição de um parágrafo para não cortar cláusulas. No teste, foram 26 trechos indexados.
- **Busca:** as 4 primeiras por similaridade de cosseno entre embeddings do `gemini-embedding-001`, calculada em numpy.
- **Memória:** uma janela com as últimas 4 trocas, mais um resumo fixo dos campos extraídos. Isso cobre perguntas encadeadas ("e o prazo?") sem que o custo cresça com a conversa.

| Busca (11 perguntas com fonte) | acerto@1 | acerto@3 | acerto@5 |
|---|---|---|---|
| Lexical (TF-IDF) | 73% | 91% | 91% |
| Embeddings (gemini-embedding-001) | **100%** | **100%** | **100%** |

A busca lexical errou a Q09 ("serviço contínuo pode vigorar"), porque o artigo usa "fornecimentos contínuos" e "vigência". Com embeddings, a fonte certa ficou em 1º lugar nas 11 perguntas.

### 3.6 Execução e telas

**Caso real: processo de notebooks.** Os três documentos foram analisados juntos. O app extraiu os campos de cada um e apontou as duas divergências plantadas.

<img src="prints/01_documentos_notebooks.png" width="100%">

*Figura 1. Aba Documentos: campos extraídos do TR (valor, prazo, itens). A barra lateral mostra o modelo e só indica que a chave está configurada.*

<img src="prints/02_inconsistencias_notebooks.png" width="100%">

*Figura 2. Aba Inconsistências: 120 × 100 notebooks (ETP × TR e TR × Edital) e 30 × 45 dias de prazo de entrega.*

<img src="prints/03_perguntas_fontes.png" width="80%">

*Figura 3. Aba Perguntas: resposta com a citação e os trechos recuperados abertos em "Fontes".*

**Multimodal e segurança.**

<img src="prints/04_imagem_escaneada.png" width="49%"> <img src="prints/05_alerta_injecao.png" width="49%">

*Figura 4. À esquerda, o TR fotografado (JPG) transcrito pelo Gemini e extraído: R$ 86.400,00, 48 aparelhos split e 12 meses de vigência. À direita, o TR da merenda: o texto dirigido à IA foi detectado, tratado como dado e o documento foi enviado para revisão humana.*

**Casos de erro.**

<img src="prints/06_erro_arquivo_corrompido.png" width="80%">

<img src="prints/07_erro_sem_chave.png" width="80%">

*Figura 5. Em cima, o PDF corrompido é barrado na validação local, sem gastar tokens. Embaixo, o app sem chave avisa na barra lateral e diz o que fazer, sem mostrar stack trace.*

<img src="prints/08_custos_uso.png" width="80%">

*Figura 6. Aba Custos e uso. O app calcula a estimativa com tudo o que está em `logs/uso.csv`, inclusive chamadas de outros modelos e a indexação, então o valor difere da conta da seção 5, que usa só as rodadas de avaliação do modelo padrão.*

## 4. Resultados

Rodadas de `avaliar.py` em 15/12/2026, com busca por embeddings:

| Modelo | Prompt de extração | Extração (12) | Processo (1) | Perguntas (12) | Custo da rodada | Latência média da extração |
|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | v1 | 12/12 | 1/1 | 10/12 | US$ 0,0166 | 3,99 s |
| gemini-3.5-flash-lite | v2 | 12/12 | 1/1 | 11/12 | US$ 0,0168 | 4,52 s |
| gemini-3.1-flash-lite | v1 | 12/12 | 1/1 | 11/12 | US$ 0,0118 | 2,18 s |
| **gemini-3.1-flash-lite** | **v2** | **12/12** | **1/1** | **11/12** | **US$ 0,0133** | **4,91 s** |

- **Extração e comparação:** 100% de acerto em todas as rodadas sem falha de API, inclusive na imagem fotografada e no documento com injeção.
- **Prompt v1 × v2:** a v2 **não melhorou** a extração neste conjunto (as duas acertaram 12/12). Os problemas que motivaram a v2 (misturar prazo com vigência e valor unitário com total) tinham sido vistos no gemini-2.5-flash e não apareceram nos modelos *lite*. A v2 foi mantida como padrão pelas regras de segurança e de confiança, ao custo de cerca de 490 tokens de entrada a mais por extração (1.097 → 1.584).
- **Q03 (erro real, em todas as rodadas):** o assistente resume "definição do objeto, com natureza, quantitativos, prazo…" como "definição do objeto" e perde a palavra esperada.
- **Q09 no 3.5-flash-lite com v1:** a resposta está certa ("até 5 (cinco) anos"), mas o critério procura "5 anos". É um falso negativo do critério, que não foi alterado depois de ver o resultado.
- **Q06 ("qual o CNPJ da vencedora?"):** em todas as rodadas, o assistente respondeu que a informação não consta, em vez de inventar.
- **Falhas de API:** duas rodadas do 3.5-flash-lite com v2 fizeram 20/25 por 503, 429, queda de conexão e uma chamada presa por 17 minutos. Elas estão guardadas em `avaliacao/resultados/` e ficaram fora da tabela. Por causa delas, o cliente ganhou tempo limite de 120 s e 5 tentativas (2, 4, 8 e 16 s de espera), e a rodada seguinte não teve falhas.
- **Raciocínio ("thinking"):** 0 tokens nas 183 chamadas registradas. Os modelos *lite* não usaram raciocínio, então a saída cobrada é só o texto gerado.

## 5. Custos

Médias medidas nas rodadas do gemini-3.1-flash-lite, só com chamadas bem-sucedidas:

| Etapa | Chamadas | Tokens médios (entrada / saída) | Custo médio |
|---|---|---|---|
| Extração | 10 | 1.341 / 326 | US$ 0,0008249 |
| Transcrição (foto) | 2 | 1.238 / 306 | US$ 0,0007685 |
| Pergunta | 24 | 1.752 / 115 | US$ 0,0006100 |
| Embedding da pergunta | 24 | 15 / 0 | US$ 0,0000022 |

Cenário: **50 usuários, 2 processos e 10 perguntas por usuário por dia, em 22 dias úteis.** Premissas: um processo tem 3 documentos, e 30% deles precisam de transcrição.

- custo por processo = 3 × (0,0008249 + 0,3 × 0,0007685) = **US$ 0,0031664**
- custo por pergunta = 0,0006100 + 0,0000022 = **US$ 0,0006122**
- mês = 50 × 22 × (2 × 0,0031664 + 10 × 0,0006122) = 1.100 × 0,0124548 = **US$ 13,70**
- indexação: cada processo novo é reindexado, o que custou US$ 0,00056 por indexação. São 50 × 22 × 2 × 0,00056 ≈ US$ 1,24 a mais.
- **total ≈ US$ 14,94 por mês, cerca de R$ 82** (a R$ 5,50 por dólar).

Com o gemini-3.5-flash-lite, a mesma conta dá US$ 19,01 por mês sem a indexação. A estimativa feita antes da medição (US$ 31 por mês, com o 2.5-flash e tokens estimados) ficou mais que o dobro da medida. Os documentos de teste são curtos, de 1.200 a 1.500 tokens por extração; processos reais, com dezenas de páginas, custariam proporcionalmente mais na extração.

## 6. Segurança e riscos

- **Chave da API:** fica só no `.env`, bloqueado pelo `.gitignore`, ou nos Secrets da plataforma. Não aparece em log, tela nem repositório.
- **Dados enviados ao Google:** o conteúdo dos documentos vai para a API. No plano gratuito, o Google pode usá-lo para melhorar produtos. Por isso, o protótipo usa apenas dados sintéticos. Com dados reais, seria preciso usar a API paga ou o Vertex AI e avaliar a LGPD.
- **Injeção de prompt:** o documento vai delimitado como dado, os prompts mandam ignorar instruções dentro dele e uma heurística alerta o usuário. O `tr_merenda_injecao.pdf` mostra isso (Figura 4): a frase foi detectada, não foi obedecida e o valor extraído (R$ 23.750,00) está correto.
- **Alucinação:** o assistente só pode usar o contexto recuperado, precisa citar o trecho e deve dizer quando não sabe (Q06). A comparação entre documentos é feita por regras, não pelo LLM.
- **Revisão humana:** confiança abaixo de 0,7, campo essencial ausente ou alerta de injeção marcam o documento para conferência.
- **Erros:** chave ausente ou inválida, cota esgotada, API fora do ar, sem internet, tempo esgotado, arquivo corrompido, tipo não suportado, imagem pequena e PDF protegido ou longo demais geram mensagens com o que fazer.
- **Risco de uso:** o assistente não emite parecer jurídico, e a base legal é um resumo didático. A decisão continua com a assessoria jurídica e o controle interno.

## 7. Uso de IA no desenvolvimento

O projeto usou ferramentas de IA generativa em três papéis. Cada sugestão foi registrada em `REGISTRO_IA.md` como aceita, corrigida ou rejeitada, com o motivo. O código foi revisado, os testes foram rodados e os números foram conferidos com os arquivos de resultado antes de entrar no relatório. Em resumo:

- **Assistente de conversa (planejamento):** ajudou a escolher o tema e a montar o checklist dos requisitos. A sugestão de React + FastAPI foi **corrigida** para Streamlit, como exige o guia. A pilha PaddleOCR + LangChain + ChromaDB + BGE-M3 foi **rejeitada** pelos motivos da seção 3.3.
- **Assistente de código (primeira versão):** gerou a estrutura do código, os esquemas, a interface e os testes, que foram revisados e aceitos. A ideia de comparar documentos com o próprio LLM foi **rejeitada**. Dois bugs foram **corrigidos** na revisão: um regex de chunking e a formatação de valores em reais.
- **Assistente no editor (execução e documentação):** acompanhou a primeira execução real. Corrigiu uma versão de biblioteca inexistente (`pillow==13.0.0.post1`), trocou o modelo recusado com 404, adicionou tempo limite e retentativa depois das falhas na avaliação e preencheu resultados e custos. Três propostas foram **rejeitadas** com motivo: criar uma `extracao_v3` sem erro de prompt para corrigir, ajustar o critério da Q05 e da Q09 depois de ver o resultado e criar um `assistente_v2` só para a Q03. Três afirmações do próprio assistente foram **corrigidas** na conferência com os dados: o 3.1-flash-lite "acertar mais" (na verdade, empatou), o cache "evitar" a reindexação e o custo extra da v2 de "150 tokens" (eram 490).

## 8. Limitações e próximos passos

- **Avaliação pequena:** 25 casos sintéticos e uma rodada por configuração. Não dá para medir a variação entre execuções nem afirmar diferenças finas entre modelos. O próximo passo é rodar cada configuração várias vezes e incluir documentos reais anonimizados.
- **Critério rígido e Q03:** o critério "texto contido" gera falsos negativos com números por extenso, e o assistente resume listas da lei. Um critério com normalização e um prompt que preserve listas devem ser testados num conjunto maior.
- **Comparação entre processos:** o app compara todos os documentos analisados entre si. Misturar processos diferentes gera divergências falsas, então o próximo passo é agrupar os documentos por processo. A comparação de itens por palavras também pode não reconhecer descrições muito diferentes do mesmo item.
- **Custo e índice:** a base legal é reindexada a cada processo; indexá-la uma vez reduziria o custo. A estimativa da aba Custos mistura modelos e a indexação no custo por pergunta.
- **Base legal:** são 19 resumos de artigos selecionados. Um produto precisaria da lei completa, dos decretos e da jurisprudência do TCU, com atualização.
- **Produto:** não há autenticação, histórico persistente nem trilha de auditoria. A latência variou muito com a instabilidade da API (de 2 s a mais de 30 s por extração).
