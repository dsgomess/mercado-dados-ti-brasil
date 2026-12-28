"""Testes com dados sintéticos: não dependem do download."""
import io

import duckdb
import pandas as pd
import pytest

from src import extract, transform
from src.config import competencias

CAB = ("competênciamov;região;uf;município;seção;subclasse;saldomovimentação;cbo2002ocupação;categoria;"
       "graudeinstrução;idade;horascontratuais;raçacor;sexo;tipoempregador;tipoestabelecimento;tipomovimentação;"
       "tipodedeficiência;indtrabintermitente;indtrabparcial;salário;tamestabjan;indicadoraprendiz;"
       "origemdainformação;competênciadec;indicadordeforadoprazo;unidadesaláriocódigo;valorsaláriofixo")


def linha(comp="202501", saldo="1", cbo="212405", horas="40,00", salario="5000,00"):
    return (f"{comp};3;35;355030;J;6201501;{saldo};{cbo};101;9;30;{horas};1;3;0;1;97;0;0;0;{salario};5;0;1;"
            f"{comp};0;5;{salario}")


def ler(*linhas):
    return extract.filtrar(io.BytesIO("\n".join([CAB, *linhas]).encode()), ["212405", "211220"])


def test_filtra_cbo_e_conta_mercado():
    ti, total = ler(linha(), linha(cbo="519110"), linha(saldo="-1"))
    assert ti["cbo2002ocupacao"].to_pylist() == ["212405", "212405"]
    assert sum(total["n"].to_pylist()) == 3


def test_coluna_ausente_falha():
    with pytest.raises(ValueError, match="colunas ausentes"):
        extract.filtrar(io.BytesIO(b"a;b\n1;2\n"), ["212405"])


def test_competencias_vira_ano():
    assert competencias("202011", "202102") == ["202011", "202012", "202101", "202102"]


def test_deflator():
    d = transform.montar_indices({"202501": 9.0, "202502": 10.0}, ["202501", "202502"])
    assert d.fator.tolist() == pytest.approx([1.10, 1.0])  # só a inflação posterior ao mês
    assert d.salario_minimo.tolist() == [1518, 1518]


@pytest.fixture
def base(tmp_path):
    """Dois registros idênticos + um inválido em MOV; uma exclusão de um dos idênticos."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    def gravar(origem, *linhas):
        ti, _ = ler(*linhas)
        pq.write_table(ti.append_column("origem", pa.array([origem] * len(ti))), tmp_path / f"ti_{origem}.parquet")

    gravar("MOV", linha(), linha(), linha(salario="690256,00"), linha(salario="0,00"),
           linha(horas="20,00"), linha(saldo="-1"))
    gravar("EXC", linha())
    con = duckdb.connect()
    con.register("cbo", pd.read_csv(transform.REFERENCE / "cbo_dados_ti.csv", dtype=str))
    con.register("municipios", pd.DataFrame([("355030", "São Paulo", 35, "SP", "Sudeste")],
                 columns=["cod_municipio", "municipio", "cod_uf", "uf", "regiao"]))
    con.register("indices", pd.DataFrame({"competencia": ["202501"], "fator": [2.0], "salario_minimo": [1518.0]}))
    transform.executar(con, "01_movimentacoes.sql", partes=tmp_path.as_posix(), inicio="202501", fim="202501",
                       sm_min=transform.SM_MIN, sm_max=transform.SM_MAX)
    return con


def test_exclusao_cancela_uma_linha_so(base):
    assert base.execute("SELECT count(*) FROM movimentacoes").fetchone()[0] == 5


def test_regra_de_salario(base):
    validos = base.execute("SELECT salario, salario_real, sexo, uf, escolaridade FROM movimentacoes "
                           "WHERE salario_valido").fetchall()
    assert validos == [(5000.0, 10000.0, "Mulher", "SP", "Superior completo")]
