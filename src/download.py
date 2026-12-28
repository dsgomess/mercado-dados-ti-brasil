"""Baixa os microdados do Novo CAGED do FTP do MTE.

Uso:
    python -m src.download                            # série completa (~3,9 GB)
    python -m src.download --inicio 202501 --fim 202501

Pode ser interrompido: arquivos completos são pulados e parciais são retomados.
"""
import argparse
import ftplib
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from src.config import (FIM, FTP_BASE, FTP_HOST, IBGE_MUNICIPIOS, INICIO,
                        LAYOUT_NAME, RAW, REFERENCE, competencias)

TENTATIVAS = 6


def _conectar() -> ftplib.FTP:
    ftp = ftplib.FTP(FTP_HOST, timeout=90, encoding="latin-1")
    ftp.login()
    ftp.voidcmd("TYPE I")
    return ftp


def baixar(remoto: str, destino) -> None:
    """Baixa um arquivo com retomada e confere o tamanho no servidor."""
    parcial = destino.with_name(destino.name + ".part")
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            with _conectar() as ftp:
                total = ftp.size(remoto)
                if destino.exists() and destino.stat().st_size == total:
                    return
                feito = parcial.stat().st_size if parcial.exists() else 0
                if feito > total:
                    parcial.unlink()
                    feito = 0
                if feito < total:
                    with open(parcial, "ab") as f:
                        ftp.retrbinary(f"RETR {remoto}", f.write, 1 << 18, rest=feito or None)
                if parcial.stat().st_size != total:
                    raise OSError(f"tamanho divergente em {destino.name}")
                parcial.replace(destino)
                return
        except (OSError, EOFError, ftplib.Error):
            if tentativa == TENTATIVAS:
                raise
            time.sleep(3 * tentativa)


def listar(pasta: str) -> list[str]:
    """Nomes dos .7z da pasta; o servidor às vezes recusa conexões, então insiste."""
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            with _conectar() as ftp:
                ftp.cwd(pasta)
                return [n for n in ftp.nlst() if n.lower().endswith(".7z")]
        except (OSError, EOFError, ftplib.Error):
            if tentativa == TENTATIVAS:
                raise
            time.sleep(3 * tentativa)


def baixar_competencia(comp: str) -> str:
    pasta = f"{FTP_BASE}/{comp[:4]}/{comp}"
    nomes = listar(pasta)
    for nome in nomes:
        baixar(f"{pasta}/{nome}", RAW / nome)
    return f"{comp}: {len(nomes)} arquivos"


def baixar_referencias() -> None:
    baixar(f"{FTP_BASE}/{LAYOUT_NAME}", REFERENCE / "layout_novo_caged.xlsx")
    destino = REFERENCE / "municipios_ibge.json"
    if not destino.exists():
        with urllib.request.urlopen(IBGE_MUNICIPIOS, timeout=120) as r:
            conteudo = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                import gzip
                conteudo = gzip.decompress(conteudo)
        destino.write_bytes(conteudo)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inicio", default=INICIO)
    p.add_argument("--fim", default=FIM)
    p.add_argument("--conexoes", type=int, default=4)
    a = p.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    REFERENCE.mkdir(parents=True, exist_ok=True)
    baixar_referencias()
    print("referências ok", flush=True)
    with ThreadPoolExecutor(a.conexoes) as pool:
        for msg in pool.map(baixar_competencia, competencias(a.inicio, a.fim)):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
