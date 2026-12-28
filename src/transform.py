"""Limpa as movimentações e gera as tabelas de data/processed/painel.

Uso: python -m src.transform
"""
import csv
import json
import urllib.request

import duckdb
import pandas as pd

from src.config import FIM, INICIO, PROCESSED, REFERENCE, ROOT, competencias

PARTES = PROCESSED / "partes"
PAINEL = PROCESSED / "painel"
SM_MIN, SM_MAX = 0.5, 50  # limites do salário, em salários mínimos da época
INPC_URL = ("https://api.bcb.gov.br/dados/serie/bcdata.sgs.188/dados"
            "?formato=json&dataInicial=01/01/2020&dataFinal=31/12/2026")


def carregar_inpc() -> dict[str, float]:
    """INPC mensal (%) da série 188 do Banco Central, guardado em cache no projeto."""
    cache = REFERENCE / "inpc.csv"
    if not cache.exists():
        with urllib.request.urlopen(INPC_URL, timeout=60) as r:
            dados = json.load(r)
        with open(cache, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["competencia", "variacao"])
            w.writerows([d["data"][6:] + d["data"][3:5], d["valor"]] for d in dados)
    with open(cache, encoding="utf-8") as f:
        return {l["competencia"]: float(l["variacao"]) for l in csv.DictReader(f)}


def montar_indices(inpc: dict[str, float], comps: list[str]) -> pd.DataFrame:
    """Fator que leva cada mês a reais da última competência, e o salário mínimo vigente."""
    sm = pd.read_csv(REFERENCE / "salario_minimo.csv", dtype={"inicio": str})
    fatores, acumulado = {}, 1.0
    for comp in reversed(comps):
        fatores[comp] = acumulado
        acumulado *= 1 + inpc[comp] / 100  # KeyError se faltar INPC: melhor parar que errar
    return pd.DataFrame({
        "competencia": comps,
        "fator": [fatores[c] for c in comps],
        "salario_minimo": [float(sm.loc[sm.inicio <= c, "valor"].iloc[-1]) for c in comps],
    })


def carregar_municipios() -> pd.DataFrame:
    """O CAGED usa o código IBGE sem o dígito verificador (6 dígitos)."""
    dados = json.loads((REFERENCE / "municipios_ibge.json").read_text(encoding="utf-8"))
    linhas = []
    for m in dados:
        micro = m.get("microrregiao")
        uf = (micro["mesorregiao"]["UF"] if micro
              else m["regiao-imediata"]["regiao-intermediaria"]["UF"])
        linhas.append((str(m["id"])[:6], m["nome"], uf["id"], uf["sigla"], uf["regiao"]["nome"]))
    return pd.DataFrame(linhas, columns=["cod_municipio", "municipio", "cod_uf", "uf", "regiao"])


def executar(con, nome: str, **params) -> None:
    con.execute((ROOT / "sql" / nome).read_text(encoding="utf-8").format(**params))


def competencias_ausentes() -> list[str]:
    """Meses sem o arquivo principal extraído: deixariam um buraco silencioso na série."""
    return [c for c in competencias() if not (PARTES / f"ti_CAGEDMOV{c}.parquet").exists()]


def main() -> None:
    if ausentes := competencias_ausentes():
        print(f"ATENÇÃO: {len(ausentes)} meses sem dados: {', '.join(ausentes)}")
    PAINEL.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.register("cbo", pd.read_csv(REFERENCE / "cbo_dados_ti.csv", dtype=str))
    con.register("municipios", carregar_municipios())
    con.register("indices", montar_indices(carregar_inpc(), competencias()))
    params = dict(partes=PARTES.as_posix(), saida=PAINEL.as_posix(), inicio=INICIO, fim=FIM,
                  sm_min=SM_MIN, sm_max=SM_MAX)
    executar(con, "01_movimentacoes.sql", **params)
    executar(con, "02_painel.sql", **params)

    entrada, exclusoes = con.execute(
        f"SELECT count(*) FILTER (origem <> 'EXC'), count(*) FILTER (origem = 'EXC') "
        f"FROM read_parquet('{PARTES.as_posix()}/ti_*.parquet')").fetchone()
    bruto = con.execute("SELECT count(*) FROM bruto").fetchone()[0]
    total, adm, validos, sem_mun = con.execute(
        "SELECT count(*), count(*) FILTER (saldo = 1), count(*) FILTER (salario_valido), "
        "count(*) FILTER (municipio = 'Não identificado') FROM movimentacoes").fetchone()
    relatorio = {
        "linhas_mov_for": entrada, "exclusoes": exclusoes,
        "exclusoes_casadas": entrada - bruto, "movimentacoes_finais": total,
        "admissoes": adm, "admissoes_salario_valido": validos,
        "pct_salario_valido": round(100 * validos / adm, 1),
        "sem_municipio": sem_mun,
    }
    (PAINEL / "qualidade.json").write_text(json.dumps(relatorio, indent=2), encoding="utf-8")
    print(json.dumps(relatorio, indent=2))


if __name__ == "__main__":
    main()
