"""Interface Streamlit — só orquestra o que está em src/.

Rodar:  streamlit run app/assistente.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from src import config, prompts  # noqa: E402
from src.analise import extracao, inconsistencias  # noqa: E402
from src.analise.inconsistencias import brl  # noqa: E402
from src.llm.cliente import ClienteGemini  # noqa: E402
from src.llm.erros import ErroAplicacao  # noqa: E402
from src.monitoring import uso  # noqa: E402
from src.multimodal import documentos  # noqa: E402
from src.rag import assistente  # noqa: E402

st.set_page_config(page_title="Assistente de Contratações Públicas", page_icon="📑", layout="wide")

# Na publicação (Streamlit Cloud), as chaves de Secrets viram variáveis de ambiente.
try:
    for chave in ("GEMINI_API_KEY", "GEMINI_MODELO"):
        if chave in st.secrets:
            import os
            os.environ.setdefault(chave, str(st.secrets[chave]))
except Exception:  # noqa: BLE001 - sem secrets.toml localmente
    pass

estado = st.session_state
estado.setdefault("resultados", {})  # nome -> ResultadoDocumento
estado.setdefault("erros", {})  # nome -> ErroAplicacao
estado.setdefault("indice", None)
estado.setdefault("memoria", assistente.Memoria())
estado.setdefault("chat", [])


def mostrar_erro(e: ErroAplicacao, prefixo: str = "") -> None:
    st.error(f"{prefixo}{e.mensagem}" + (f"\n\n**O que fazer:** {e.dica}" if e.dica else ""), icon="⚠️")


# ------------------------------------------------------------------ barra lateral
with st.sidebar:
    st.header("Configuração")
    modelos = list(dict.fromkeys([config.modelo_configurado(), config.MODELO_PADRAO, config.MODELO_ALTERNATIVO]))
    modelo = st.selectbox("Modelo Gemini", modelos, help="Preço e justificativa no README.")
    versao_extracao = st.selectbox("Versão do prompt de extração", prompts.versoes_disponiveis("extracao")[::-1])
    busca = st.radio("Busca do RAG", ["embeddings", "lexical"], horizontal=True,
                     help="lexical = TF-IDF local, sem custo; embeddings = gemini-embedding-001")
    if config.ler_chave():
        st.success("Chave da API configurada", icon="🔑")
    else:
        st.warning("Chave da API não configurada. Veja o README (arquivo .env).", icon="🔑")
    st.caption("Use apenas documentos públicos, sintéticos ou anonimizados: o conteúdo é enviado à API do Google.")


@st.cache_resource(show_spinner=False)
def obter_cliente(modelo: str) -> ClienteGemini:
    return ClienteGemini(modelo=modelo)


def cliente_ou_erro() -> ClienteGemini | None:
    try:
        return obter_cliente(modelo)
    except ErroAplicacao as e:
        mostrar_erro(e)
        return None


st.title("📑 Assistente de Análise de Processos de Contratação Pública")
st.caption("Envie ETP, Termo de Referência e Edital (PDF ou foto). O assistente extrai os campos, "
           "aponta inconsistências entre os documentos e responde dúvidas com base nos documentos e na Lei 14.133/2021.")

aba_docs, aba_inc, aba_chat, aba_custos = st.tabs(
    ["1 · Documentos", "2 · Inconsistências", "3 · Perguntas", "4 · Custos e uso"])

# ------------------------------------------------------------------ 1. documentos
with aba_docs:
    col_up, col_ex = st.columns([3, 2])
    with col_up:
        enviados = st.file_uploader("Documentos do processo", type=[e.strip(".") for e in config.TIPOS_ACEITOS],
                                    accept_multiple_files=True)
    with col_ex:
        st.write("Sem documentos à mão?")
        exemplos = sorted(p.relative_to(config.PASTA_EXEMPLOS).as_posix()
                          for p in config.PASTA_EXEMPLOS.rglob("*") if p.is_file())
        escolhidos = st.multiselect("Usar exemplos sintéticos", exemplos,
                                    default=["etp_notebooks.pdf", "tr_notebooks.pdf", "edital_notebooks.pdf"])

    arquivos = [(f.name, f.getvalue()) for f in (enviados or [])]
    arquivos += [(n, (config.PASTA_EXEMPLOS / n).read_bytes()) for n in escolhidos]

    if st.button("Analisar documentos", type="primary", disabled=not arquivos):
        cliente = cliente_ou_erro()
        if cliente:
            estado.resultados, estado.erros = {}, {}
            estado.indice, estado.chat, estado.memoria = None, [], assistente.Memoria()
            progresso = st.progress(0.0)
            for i, (nome, dados) in enumerate(arquivos, 1):
                with st.spinner(f"Lendo {nome}…"):
                    try:
                        doc = documentos.carregar(nome, dados)
                        doc = extracao.transcrever(doc, cliente)
                        estado.resultados[nome] = extracao.extrair(doc, cliente, versao_extracao)
                    except ErroAplicacao as e:
                        estado.erros[nome] = e
                progresso.progress(i / len(arquivos))
            progresso.empty()

    for nome, e in estado.erros.items():
        mostrar_erro(e, f"**{nome}:** ")

    for nome, r in estado.resultados.items():
        x = r.extracao
        rotulo = f"{'🟠' if r.precisa_revisao else '🟢'} {nome} — {x.tipo_documento} (confiança {x.confianca:.0%})"
        with st.expander(rotulo, expanded=True):
            if r.alertas_injecao:
                st.error("Este documento contém texto que tenta dar instruções ao sistema de IA. "
                         "O conteúdo foi tratado como dado e não foi obedecido.\n\n> " + r.alertas_injecao[0], icon="🛡️")
            if r.precisa_revisao:
                st.warning("Enviar para revisão humana: " + "; ".join(r.motivos_revisao), icon="👤")
            c1, c2, c3 = st.columns(3)
            c1.metric("Valor estimado", brl(x.valor_estimado) if x.valor_estimado is not None else "não informado")
            c2.metric("Prazo de entrega", f"{x.prazo_entrega_dias} dias" if x.prazo_entrega_dias else "não informado")
            c3.metric("Vigência", f"{x.vigencia_meses} meses" if x.vigencia_meses else "não informada")
            st.markdown(f"**Objeto:** {x.objeto or '—'}  \n**Órgão:** {x.orgao or '—'}  \n"
                        f"**Modalidade:** {x.modalidade or '—'}  \n**Critério de julgamento:** {x.criterio_julgamento or '—'}")
            if x.quantitativos:
                st.dataframe([i.model_dump() for i in x.quantitativos], hide_index=True, width="stretch")
            if x.fundamentos_legais:
                st.caption("Fundamentos citados: " + "; ".join(x.fundamentos_legais))
            if x.campos_nao_encontrados:
                st.caption("Não encontrado no documento: " + ", ".join(x.campos_nao_encontrados))
            if x.observacoes:
                st.info(x.observacoes)
            with st.popover("Ver texto lido"):
                st.text(r.documento.texto[:5000] or "(sem texto)")

# -------------------------------------------------------------- 2. inconsistências
with aba_inc:
    if len(estado.resultados) < 2:
        st.info("Analise pelo menos dois documentos do mesmo processo (ex.: ETP, TR e Edital) para compará-los.")
    else:
        achados = inconsistencias.comparar({n: r.extracao for n, r in estado.resultados.items()})
        if not achados:
            st.success("Nenhuma divergência encontrada entre quantidades, prazos, valores, modalidade e critério de julgamento.")
        icones = {"alta": "🔴", "media": "🟡", "baixa": "⚪"}
        for a in achados:
            st.markdown(f"{icones[a.severidade]} **{a.campo.capitalize()}** — {a.descricao}  \n"
                        f"<small>Documentos: {' × '.join(a.documentos)}</small>", unsafe_allow_html=True)
        st.caption("A comparação é feita por regras em Python sobre os campos extraídos (não pelo LLM), "
                   "para ser reproduzível. Confira sempre no documento original.")

# ------------------------------------------------------------------- 3. perguntas
with aba_chat:
    st.caption(f"Respostas com base nos documentos analisados e em resumos de artigos da Lei 14.133/2021. "
               f"Memória: últimas {assistente.JANELA_TROCAS} trocas. Não é parecer jurídico.")
    for papel, texto, fontes in estado.chat:
        with st.chat_message(papel):
            st.markdown(texto)
            if fontes:
                with st.expander("Fontes"):
                    for t, nota in fontes:
                        st.markdown(f"**{t.titulo}** (similaridade {nota:.2f})\n\n{t.texto[:600]}…")

    pergunta = st.chat_input("Ex.: Quais modalidades de licitação a lei prevê? Quantos notebooks o TR prevê?")
    if pergunta:
        cliente = cliente_ou_erro()
        if cliente:
            estado.chat.append(("user", pergunta, []))
            try:
                if estado.indice is None or estado.indice.modo != busca:
                    with st.spinner("Indexando documentos e base legal…"):
                        textos = {n: r.documento.texto for n, r in estado.resultados.items()}
                        estado.indice = assistente.montar_indice(textos, cliente, modo=busca)
                with st.spinner("Consultando…"):
                    r = assistente.responder(pergunta, estado.indice, cliente, estado.memoria,
                                             {n: x.extracao for n, x in estado.resultados.items()})
                texto = r.resposta.resposta
                if not r.resposta.encontrou_resposta:
                    texto = "ℹ️ " + texto
                estado.chat.append(("assistant", texto, r.fontes_citadas()))
            except ErroAplicacao as e:
                estado.chat.append(("assistant", f"⚠️ {e.mensagem} {e.dica}", []))
            st.rerun()
    if estado.chat and st.button("Limpar conversa"):
        estado.chat, estado.memoria = [], assistente.Memoria()
        st.rerun()

# ------------------------------------------------------------------ 4. custos e uso
with aba_custos:
    linhas = uso.ler()
    if not linhas:
        st.info("Ainda não há chamadas registradas em logs/uso.csv.")
    else:
        r = uso.resumo(linhas)
        c1, c2, c3 = st.columns(3)
        c1.metric("Chamadas registradas", r["chamadas"])
        c2.metric("Falhas", r["falhas"])
        c3.metric("Custo total", f"US$ {r['custo_total_usd']:.4f}")
        st.subheader("Média por etapa")
        st.dataframe([{"etapa": k, "chamadas": v["chamadas"], "custo médio (US$)": round(v["custo_medio_usd"], 6),
                       "latência média (s)": round(v["latencia_media_s"], 2),
                       "tokens entrada": v["tokens_entrada"], "tokens saída": v["tokens_saida"]}
                      for k, v in r["por_etapa"].items()], hide_index=True, width="stretch")

        st.subheader("Estimativa mensal")
        etapas = r["por_etapa"]
        def media(etapa: str) -> float:
            return etapas.get(etapa, {}).get("custo_medio_usd", 0.0)
        # Premissas: um processo = 3 documentos (ETP, TR, Edital); ~30% deles escaneados (precisam de transcrição).
        custo_analise = 3 * (media("extracao") + 0.3 * media("transcricao"))
        custo_pergunta = media("pergunta") + media("embeddings")
        c1, c2, c3 = st.columns(3)
        usuarios = c1.number_input("Usuários", 1, 10_000, 50)
        analises = c2.number_input("Processos analisados por usuário/dia", 0.0, 100.0, 2.0)
        perguntas = c3.number_input("Perguntas por usuário/dia", 0.0, 500.0, 10.0)
        est = uso.estimativa_mensal(custo_analise, custo_pergunta, usuarios, analises, perguntas)
        st.markdown(
            f"**Conta:** {usuarios} usuários × 22 dias úteis × ({analises:g} processos × US$ {custo_analise:.5f} "
            f"+ {perguntas:g} perguntas × US$ {custo_pergunta:.5f}) = **US$ {est['custo_usd']:.2f}/mês** "
            f"(≈ R$ {est['custo_brl']:.2f} a US$ 1 = R$ {config.COTACAO_USD_BRL:.2f}).")
        with st.expander("Registro bruto (últimas 50 chamadas)"):
            st.dataframe(linhas[-50:], hide_index=True, width="stretch")
