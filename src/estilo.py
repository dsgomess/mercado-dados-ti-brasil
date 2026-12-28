"""Paleta e formatação únicas para notebook e dashboard."""
AZUL, LARANJA, AGUA, AMARELO, ROSA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
CINZA, TEXTO, TEXTO2, GRADE = "#b5b8bd", "#191919", "#666666", "#e8e8e8"
# A cor segue o grupo, nunca a posição no ranking.
CORES_GRUPO = {
    "Desenvolvimento": AZUL,
    "Suporte": LARANJA,
    "Dados": AGUA,
    "Infraestrutura e segurança": AMARELO,
    "Gestão": ROSA,
}
CORES_SEXO = {"Homem": AZUL, "Mulher": LARANJA}
ESCOLARIDADE = ["Até médio incompleto", "Médio completo", "Superior incompleto",
                "Superior completo", "Pós-graduação"]
FAIXAS = ["14-24", "25-29", "30-39", "40-49", "50+"]


def numero(v, casas: int = 0) -> str:
    """1234.5 -> '1.234,5' (padrão brasileiro)."""
    return f"{v:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def reais(v) -> str:
    return "–" if v is None or v != v else f"R$ {numero(v)}"


def com_sinal(v) -> str:
    return ("+" if v > 0 else "−" if v < 0 else "") + numero(abs(v))
