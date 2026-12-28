"""Caminhos e parâmetros do projeto."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "caged"
REFERENCE = ROOT / "data" / "reference"
PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "reports" / "figures"

FTP_HOST = "ftp.mtps.gov.br"
FTP_BASE = "/pdet/microdados/NOVO CAGED"
LAYOUT_NAME = "Layout Não-identificado Novo Caged Movimentação.xlsx"
IBGE_MUNICIPIOS = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"

INICIO = "202001"
FIM = "202610"  # última competência divulgada quando o projeto foi feito


def competencias(inicio: str = INICIO, fim: str = FIM) -> list[str]:
    """Lista AAAAMM entre início e fim, inclusive."""
    ano, mes = int(inicio[:4]), int(inicio[4:])
    saida = []
    while f"{ano}{mes:02d}" <= fim:
        saida.append(f"{ano}{mes:02d}")
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    return saida
