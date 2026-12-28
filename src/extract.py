"""Filtra as CBOs de dados/TI direto dos .7z, sem extrair nada no disco.

Cada .7z gera dois Parquets em data/processed/partes:
  ti_<arquivo>     movimentações das CBOs de data/reference/cbo_dados_ti.csv
  total_<arquivo>  contagens de TODAS as ocupações, para comparar TI com o mercado

Uso: python -m src.extract [--processos 8]
"""
import argparse
import csv
import shutil
import subprocess
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

from src.config import PROCESSED, RAW, REFERENCE

PARTES = PROCESSED / "partes"
COLUNAS = [
    "competenciamov", "uf", "municipio", "secao", "subclasse", "saldomovimentacao",
    "cbo2002ocupacao", "categoria", "graudeinstrucao", "idade", "horascontratuais",
    "racacor", "sexo", "tipomovimentacao", "indtrabintermitente", "indtrabparcial",
    "salario", "tamestabjan", "indicadoraprendiz", "unidadesalariocodigo",
    "valorsalariofixo", "competenciadec",
]
CHAVES_TOTAL = ["competenciamov", "uf", "sexo", "racacor", "saldomovimentacao"]
CHAVE_CBO = "cbo2002ocupacao"


def normalizar(nome: str) -> str:
    """'graudeinstrução' -> 'graudeinstrucao'."""
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    return sem_acento.strip().lower()


def cbos_alvo() -> list[str]:
    with open(REFERENCE / "cbo_dados_ti.csv", encoding="utf-8") as f:
        return [linha["cbo"] for linha in csv.DictReader(f)]


def comando_extracao(arquivo: Path) -> list[str]:
    """7-Zip se existir; senão o tar do Windows (bsdtar), que também lê .7z."""
    sete = shutil.which("7z") or shutil.which("7zz")
    if sete:
        return [sete, "x", "-so", str(arquivo)]
    tar = Path(r"C:\Windows\System32\tar.exe") if sys.platform == "win32" else shutil.which("bsdtar")
    if not tar or not Path(tar).exists():
        raise RuntimeError("Instale o 7-Zip (7z) ou o bsdtar para ler os arquivos .7z")
    return [str(tar), "-xOf", str(arquivo)]


def filtrar(fluxo, cbos: list[str]) -> tuple[pa.Table, pa.Table]:
    """Lê o CSV em blocos e devolve (linhas de TI, totais do mercado)."""
    # O cabeçalho é lido à parte para normalizar os nomes e forçar tudo como texto.
    cabecalho = fluxo.readline().decode("utf-8-sig").strip().split(";")
    nomes = [normalizar(c) for c in cabecalho]
    faltando = set(COLUNAS) - set(nomes)
    if faltando:
        raise ValueError(f"colunas ausentes: {sorted(faltando)}")
    leitor = pacsv.open_csv(
        fluxo,
        read_options=pacsv.ReadOptions(column_names=nomes, block_size=16 << 20, use_threads=False),
        parse_options=pacsv.ParseOptions(delimiter=";", quote_char=False),
        convert_options=pacsv.ConvertOptions(
            include_columns=COLUNAS, column_types={c: pa.string() for c in COLUNAS}),
    )
    alvo = pa.array(cbos)
    ti, totais = [], []
    for lote in leitor:
        tabela = pa.Table.from_batches([lote])
        ti.append(tabela.filter(pc.is_in(tabela[CHAVE_CBO], value_set=alvo)))
        totais.append(tabela.group_by(CHAVES_TOTAL).aggregate([(CHAVE_CBO, "count")]))
    total = (pa.concat_tables(totais).group_by(CHAVES_TOTAL)
             .aggregate([(f"{CHAVE_CBO}_count", "sum")])
             .rename_columns([*CHAVES_TOTAL, "n"]))
    return pa.concat_tables(ti), total


def processar(arquivo: Path) -> str:
    destino_ti = PARTES / f"ti_{arquivo.stem}.parquet"
    destino_total = PARTES / f"total_{arquivo.stem}.parquet"
    if destino_ti.exists() and destino_total.exists():
        return f"{arquivo.stem}: já processado"
    proc = subprocess.Popen(comando_extracao(arquivo), stdout=subprocess.PIPE, bufsize=1 << 20)
    try:
        ti, total = filtrar(proc.stdout, cbos_alvo())
    finally:
        proc.stdout.close()
        codigo = proc.wait()
    if codigo != 0:
        raise RuntimeError(f"falha ao descompactar {arquivo.name} (código {codigo})")
    origem = arquivo.stem[5:8].upper()  # MOV, FOR ou EXC
    for tabela, destino in ((ti, destino_ti), (total, destino_total)):
        tabela = tabela.append_column("origem", pa.array([origem] * len(tabela), pa.string()))
        temporario = destino.with_suffix(".tmp")
        pq.write_table(tabela, temporario)
        temporario.replace(destino)
    return f"{arquivo.stem}: {len(ti):,} linhas de TI"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--processos", type=int, default=8)
    p.add_argument("--filtro", default="*", help="ex.: '202501' processa só essa competência")
    a = p.parse_args()
    PARTES.mkdir(parents=True, exist_ok=True)
    arquivos = sorted(RAW.glob(f"CAGED*{a.filtro}*.7z"), key=lambda x: -x.stat().st_size)
    if not arquivos:
        raise SystemExit("Nenhum .7z em data/raw/caged. Rode antes: python -m src.download")
    with ProcessPoolExecutor(a.processos) as pool:
        for i, msg in enumerate(pool.map(processar, arquivos), 1):
            print(f"[{i}/{len(arquivos)}] {msg}", flush=True)


if __name__ == "__main__":
    main()
