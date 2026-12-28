"""Dashboard: mercado formal de dados e TI no Brasil (Novo CAGED).

Uso: python -m streamlit run dashboard/app.py
"""
import sys
from pathlib import Path

import duckdb
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import PROCESSED  # noqa: E402
from src.estilo import (AZUL, CINZA, CORES_GRUPO, CORES_SEXO, ESCOLARIDADE, FAIXAS,  # noqa: E402
                        GRADE, LARANJA, TEXTO, TEXTO2, com_sinal, numero, reais)

PAINEL = PROCESSED / "painel"
MIN_N = 30  # medianas com menos admissões que isso não são exibidas

st.set_page_config(page_title="Mercado de dados e TI no Brasil", page_icon="📊", layout="wide")


@st.cache_resource
def conexao():
    con = duckdb.connect()
    for t in ("fluxo", "salarios", "mercado"):
        con.execute(f"CREATE TABLE {t} AS SELECT * FROM '{(PAINEL / f'{t}.parquet').as_posix()}'")
    return con


def consulta(sql: str, params: list | None = None):
    return conexao().cursor().execute(sql, params or []).df()


def grafico(fig, altura=380, legenda=False, chave=None, eixo_x=None):
    fig.update_layout(
        height=altura, margin=dict(l=8, r=24, t=16, b=8), plot_bgcolor="white", paper_bgcolor="white",
        font=dict(color=TEXTO2, size=13), showlegend=legenda, separators=",.",
        legend=dict(orientation="h", y=1.08, x=0), hoverlabel=dict(bgcolor="white", font_color=TEXTO),
        bargap=0.3)
    fig.update_xaxes(gridcolor=GRADE, zerolinecolor=CINZA, automargin=True)
    fig.update_yaxes(gridcolor=GRADE, zerolinecolor=CINZA, automargin=True)
    if eixo_x:
        fig.update_xaxes(**eixo_x)
        fig.update_yaxes(showgrid=False)
    st.plotly_chart(fig, width="stretch", key=chave, config={"displayModeBar": False})


def barras_h(df, valor, rotulo, texto, cor=AZUL, altura=None, chave=None):
    df = df.iloc[::-1]
    fig = go.Figure(go.Bar(x=df[valor], y=df[rotulo], orientation="h", text=[texto(v) for v in df[valor]],
                           textposition="outside", cliponaxis=False, marker_color=cor,
                           marker_cornerradius=4, hovertemplate="%{y}: %{text}<extra></extra>"))
    # Folga para o rótulo; o eixo some porque cada barra já traz o valor.
    menor, maior = min(0, df[valor].min()), max(0, df[valor].max())
    folga = 0.22 * ((maior - menor) or 1)
    grafico(fig, altura or max(220, 34 * len(df) + 40), chave=chave,
            eixo_x=dict(visible=False, range=[menor - (folga if menor < 0 else 0), maior + folga]))


st.title("Mercado de trabalho em dados e TI no Brasil")
lim = consulta("SELECT min(mes) a, max(mes) b FROM fluxo").iloc[0]
st.caption(f"Empregos com carteira assinada · Novo CAGED (MTE), {lim.a:%m/%Y} a {lim.b:%m/%Y}, com ajustes · "
           f"salários em reais de {lim.b:%m/%Y} (INPC)")

ocup = consulta("SELECT grupo, ocupacao, sum(admissoes) n FROM fluxo GROUP BY ALL ORDER BY n DESC")
ufs = consulta("SELECT DISTINCT uf FROM fluxo WHERE uf <> 'NI' ORDER BY uf").uf.tolist()
anos = list(range(lim.a.year, lim.b.year + 1))
f1, f2, f3, f4 = st.columns([2, 3, 2, 2])
grupos = f1.multiselect("Área", list(CORES_GRUPO), placeholder="Todas")
opcoes = ocup[ocup.grupo.isin(grupos)] if grupos else ocup
ocupacoes = f2.multiselect("Ocupação (CBO)", opcoes.ocupacao.tolist(), placeholder="Todas")
uf_sel = f3.multiselect("UF", ufs, placeholder="Todas")
periodo = f4.select_slider("Período", anos, value=(anos[0], anos[-1]))

cond, par = ["year(mes) BETWEEN ? AND ?"], [int(periodo[0]), int(periodo[1])]
for coluna, valores in (("grupo", grupos), ("ocupacao", ocupacoes), ("uf", uf_sel)):
    if valores:
        cond.append(f"list_contains(?, {coluna})")
        par.append(valores)
ONDE = " WHERE " + " AND ".join(cond)

tot = consulta(f"SELECT coalesce(sum(admissoes),0) a, coalesce(sum(desligamentos),0) d FROM fluxo{ONDE}", par).iloc[0]
sal = consulta(f"SELECT median(salario_real) m, count(*) n FROM salarios{ONDE}", par).iloc[0]
if tot.a == 0:
    st.info("Nenhuma admissão com esses filtros. Amplie a seleção.")
    st.stop()
mulheres = consulta(f"SELECT 100.0*sum(admissoes) FILTER (sexo='Mulher')/sum(admissoes) p FROM fluxo{ONDE}", par).p[0]
k = st.columns(4)
k[0].metric("Admissões", numero(tot.a))
k[1].metric("Saldo (admissões − desligamentos)", com_sinal(tot.a - tot.d))
k[2].metric("Salário mediano de admissão", reais(sal.m) if sal.n >= MIN_N else "–")
k[3].metric("Mulheres nas admissões", f"{numero(mulheres, 1)}%")

aba1, aba2, aba3, aba4, aba5 = st.tabs(["Evolução", "Onde estão as vagas", "Salários", "Gênero e raça", "Sobre os dados"])

with aba1:
    serie = consulta(f"""SELECT mes, sum(admissoes)::INT adm, sum(desligamentos)::INT des, (sum(admissoes)-sum(desligamentos))::INT saldo
                         FROM fluxo{ONDE} GROUP BY mes ORDER BY mes""", par)
    st.subheader("Admissões e desligamentos por mês")
    fig = go.Figure()
    for col, nome, cor in (("adm", "Admissões", AZUL), ("des", "Desligamentos", LARANJA)):
        fig.add_scatter(x=serie.mes, y=serie[col], name=nome, line=dict(color=cor, width=2),
                        hovertemplate="%{y:,.0f}")
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(hoverformat="%m/%Y", tickformat="%Y", dtick="M12")
    fig.update_yaxes(tickformat=",.0f", rangemode="tozero")
    grafico(fig, legenda=True, chave="serie")
    a, b = st.columns(2)
    with a:
        st.subheader("Saldo mensal")
        fig = go.Figure(go.Bar(x=serie.mes, y=serie.saldo, marker_color=[AZUL if v >= 0 else LARANJA for v in serie.saldo],
                               hovertemplate="%{x|%m/%Y}: %{y:,.0f}<extra></extra>"))
        fig.update_xaxes(tickformat="%Y", dtick="M12")
        fig.update_yaxes(tickformat=",.0f")
        grafico(fig, 340, chave="saldo")
        st.caption("Azul: mais admissões que demissões. Laranja: o contrário.")
    with b:
        st.subheader("Ocupações que mais contratam")
        top = consulta(f"SELECT ocupacao, sum(admissoes)::INT n FROM fluxo{ONDE} GROUP BY 1 ORDER BY 2 DESC LIMIT 10", par)
        barras_h(top, "n", "ocupacao", numero, chave="top_ocup")

with aba2:
    a, b = st.columns(2)
    with a:
        st.subheader("Saldo por UF")
        d = consulta(f"SELECT uf, (sum(admissoes)-sum(desligamentos))::INT saldo FROM fluxo{ONDE} AND uf<>'NI' GROUP BY 1 ORDER BY 2 DESC", par)
        barras_h(d, "saldo", "uf", com_sinal, cor=[AZUL if v >= 0 else LARANJA for v in d.saldo[::-1]],
                 altura=max(220, 24 * len(d) + 40), chave="saldo_uf")
    with b:
        st.subheader("Municípios com maior saldo")
        d = consulta(f"""SELECT municipio || ' (' || uf || ')' lugar, sum(admissoes)::INT "Admissões", (sum(admissoes)-sum(desligamentos))::INT saldo
                         FROM fluxo{ONDE} AND municipio<>'Não identificado' GROUP BY 1 ORDER BY 3 DESC LIMIT 15""", par)
        barras_h(d, "saldo", "lugar", com_sinal, chave="saldo_mun")
    st.caption("O município é o do estabelecimento que contrata. Vagas remotas aparecem na cidade da empresa.")

with aba3:
    st.subheader("Salário mediano de admissão por ocupação")
    d = consulta(f"""SELECT ocupacao, quantile_cont(salario_real,.25) p25, median(salario_real) med, quantile_cont(salario_real,.75) p75, count(*) n
                     FROM salarios{ONDE} GROUP BY 1 HAVING count(*)>={MIN_N} ORDER BY med DESC""", par)
    r = d.iloc[::-1]
    fig = go.Figure()
    fig.add_bar(y=r.ocupacao, x=r.p75 - r.p25, base=r.p25, orientation="h", marker_color="#cce3fd",
                marker_cornerradius=4, name="Metade central (P25 a P75)", hoverinfo="skip")
    fig.add_scatter(y=r.ocupacao, x=r.med, mode="markers", marker=dict(color=AZUL, size=10), name="Mediana",
                    customdata=[[reais(x.p25), reais(x.med), reais(x.p75), numero(x.n)] for x in r.itertuples()],
                    hovertemplate="%{y}<br>Mediana %{customdata[1]}<br>P25 %{customdata[0]} · P75 %{customdata[2]}<br>%{customdata[3]} admissões<extra></extra>")
    fig.update_xaxes(tickprefix="R$ ", tickformat=",.0f", rangemode="tozero")
    grafico(fig, max(260, 28 * len(d) + 80), legenda=True, chave="sal_ocup")
    cols = st.columns(3)
    for coluna, titulo, campo, ordem in ((cols[0], "Por escolaridade", "escolaridade", ESCOLARIDADE),
                                         (cols[1], "Por idade", "faixa_etaria", FAIXAS), (cols[2], "Por UF (10 maiores)", "uf", None)):
        with coluna:
            st.subheader(titulo)
            d = consulta(f"SELECT {campo} c, median(salario_real) med FROM salarios{ONDE} AND {campo} NOT IN ('NI','Não identificada') "
                         f"GROUP BY 1 HAVING count(*)>={MIN_N} ORDER BY 2 DESC", par)
            d = d.set_index("c").reindex([o for o in ordem if o in set(d.c)]).reset_index() if ordem else d.head(10)
            barras_h(d, "med", "c", reais, chave=f"sal_{campo}")
    st.caption("O CAGED não informa anos de experiência; a idade é só uma aproximação.")

with aba4:
    a, b = st.columns(2)
    with a:
        st.subheader("Participação das mulheres nas admissões")
        d = consulta(f"SELECT year(mes) ano, 100.0*sum(admissoes) FILTER (sexo='Mulher')/sum(admissoes) p FROM fluxo{ONDE} GROUP BY 1 ORDER BY 1", par)
        m = consulta("SELECT year(mes) ano, 100.0*sum(admissoes) FILTER (sexo='Mulher')/sum(admissoes) p FROM mercado WHERE year(mes) BETWEEN ? AND ? GROUP BY 1 ORDER BY 1", par[:2])
        fig = go.Figure()
        for q, nome, cor in ((d, "Seleção em dados/TI", LARANJA), (m, "Todo o mercado formal", CINZA)):
            fig.add_scatter(x=q.ano, y=q.p, name=nome, mode="lines+markers", line=dict(color=cor, width=2),
                            marker_size=8, hovertemplate="%{y:.1f}%")
        fig.update_layout(hovermode="x unified")
        fig.update_xaxes(dtick=1)
        fig.update_yaxes(ticksuffix="%", rangemode="tozero")
        grafico(fig, legenda=True, chave="mulheres")
    with b:
        st.subheader("Salário mediano de admissão por gênero")
        d = consulta(f"SELECT year(mes) ano, sexo, median(salario_real) med FROM salarios{ONDE} AND sexo IN ('Homem','Mulher') GROUP BY ALL HAVING count(*)>={MIN_N} ORDER BY 1", par)
        fig = go.Figure()
        for s, cor in CORES_SEXO.items():
            q = d[d.sexo == s]
            fig.add_scatter(x=q.ano, y=q.med, name=s, mode="lines+markers", line=dict(color=cor, width=2), marker_size=8,
                            text=[reais(v) for v in q.med], hovertemplate="%{text}")
        fig.update_layout(hovermode="x unified")
        fig.update_xaxes(dtick=1)
        fig.update_yaxes(tickprefix="R$ ", tickformat=",.0f", rangemode="tozero")
        grafico(fig, legenda=True, chave="sal_sexo")
    a, b = st.columns(2)
    with a:
        st.subheader("Admissões por raça/cor")
        d = consulta(f"SELECT raca_cor, 100.0*sum(admissoes)/sum(sum(admissoes)) OVER () p FROM fluxo{ONDE} GROUP BY 1 ORDER BY 2 DESC", par)
        barras_h(d, "p", "raca_cor", lambda v: f"{numero(v, 1)}%", chave="raca")
    with b:
        st.subheader("Salário mediano por raça/cor")
        d = consulta(f"SELECT raca_cor, median(salario_real) med FROM salarios{ONDE} AND raca_cor<>'Não informada' GROUP BY 1 HAVING count(*)>={MIN_N} ORDER BY 2 DESC", par)
        barras_h(d, "med", "raca_cor", reais, chave="sal_raca")
    st.caption("Diferenças brutas: grupos se distribuem de forma desigual entre ocupações, UFs e níveis de senioridade. "
               "O notebook compara pessoas da mesma ocupação, UF, escolaridade, faixa etária e ano.")

with aba5:
    st.markdown(f"""
- **Só emprego com carteira (CLT).** PJ, freelancers e estatutários não aparecem no CAGED.
- **Não existe CBO para analista de dados, engenheiro de dados ou analista de BI.** As empresas os registram em outros códigos,
  e não dá para separá-los. O único título próprio da área é *cientista de dados* (2112-20), criado durante a série.
- **Saldo com ajustes:** soma as declarações fora do prazo e desconta as exclusões. Meses recentes ainda serão revisados.
- **Salários:** jornada de 30 a 44 horas, sem aprendizes, intermitentes ou contratos parciais, entre 0,5 e 50 salários mínimos.
  Medianas com menos de {MIN_N} admissões são omitidas.
- Admissão é um evento, não uma pessoa: quem troca de emprego duas vezes conta duas vezes.
""")
    st.dataframe(consulta(f"""SELECT ocupacao "Ocupação", grupo "Área", cbo "CBO", sum(admissoes)::INT "Admissões", sum(desligamentos)::INT "Desligamentos",
        (sum(admissoes)-sum(desligamentos))::INT "Saldo" FROM fluxo{ONDE} GROUP BY ALL ORDER BY 4 DESC""", par), hide_index=True, width="stretch")
