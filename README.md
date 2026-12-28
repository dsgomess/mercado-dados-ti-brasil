# Mercado de trabalho em dados e TI no Brasil (Novo CAGED)

Quem contrata, onde, quanto paga e para onde vai o emprego formal em dados e TI, com os
microdados públicos do Novo CAGED (Ministério do Trabalho) de **jan/2020 a out/2026**.

## Principais achados

- **O mercado esfriou.** O saldo em 12 meses caiu de +85.123 empregos (fev/2022) para +4.706 (out/2026). De janeiro a outubro
  de 2026 foram +3.677, contra +16.574 no mesmo período de 2025.
- **Foi por contratar menos, não por demitir mais.** De janeiro a outubro, as admissões caíram 6,3% sobre 2025 e os
  desligamentos ficaram estáveis (−0,4%).
- **Desenvolvimento e suporte dominam.** Analista de desenvolvimento de sistemas responde por 31% de 1,69 milhão de admissões.
- **São Paulo concentra metade do saldo da série** (+113.204 de +223.009), mas em 2026 está em −162. Pernambuco lidera o ano, com +1.114.
- **Salário de admissão (mediana, 12 meses):** cientista de dados R$ 9.438, administrador de banco de dados R$ 8.159, analista de
  desenvolvimento R$ 7.312, helpdesk R$ 2.253.
- **Mulheres são 22% das admissões em TI**, contra 43% no mercado formal, e a parcela quase não muda desde 2020. Com o mesmo
  perfil, entram ganhando 9,3% menos que homens. Entre pretos e pardos e brancos, a diferença é de 23,5% bruta e 4,3% com o mesmo perfil.
- **Dezembro é o pior mês** (cerca de 25% abaixo da média do ano) e agosto, o melhor (+9%).

![Empregos em TI criados em 12 meses](reports/figures/08_ciclo.png)

### Validação

Os totais do mercado inteiro reproduzem os números divulgados pelo MTE: 2.107.702 admissões e 2.104.431 desligamentos em
out/2026 (sem ajustes) e saldo de +1.263.935 em jan–out/2026 (com ajustes). Entre as ocupações de TI, 96% das 5.905 exclusões
foram casadas com o registro original; as 248 restantes são 0,01% da base.

## Perguntas

1. Quais ocupações mais contratam e como isso evoluiu?
2. Em quais UFs e municípios o emprego cresceu?
3. Quanto pagam, por ocupação, UF, escolaridade e idade?
4. Há diferenças por gênero e raça/cor?
5. O mercado esfriou ou aqueceu? Há sazonalidade?

## Como reproduzir

Requer Python 3.11+ e cerca de 5 GB livres. No Windows não é preciso instalar o 7-Zip; no Linux e no macOS, instale `7z`.

```powershell
python -m pip install -r requirements.txt
python -m src.download      # 242 arquivos, 3,85 GB; retoma se cair
python -m src.extract       # lê os .7z em fluxo e guarda só as CBOs de TI
python -m src.transform     # limpeza e tabelas finais
python -m streamlit run dashboard/app.py
```

O dashboard e o notebook usam só `data/processed/painel`, que vai junto no repositório. Para abri-los não é preciso baixar nada.

Para testar com um mês: `python -m src.download --inicio 202501 --fim 202501`. Para incluir meses novos, altere `FIM` em
`src/config.py`, apague `data/reference/inpc.csv` e rode as etapas de novo.

### Download manual

Se preferir, use o FileZilla (host `ftp.mtps.gov.br`, usuário anônimo) e abra `/pdet/microdados/NOVO CAGED/AAAA/AAAAMM/`.
Os navegadores atuais não abrem mais FTP. Salve os `.7z` em `data/raw/caged`. Cada mês tem até três arquivos:

| Arquivo | Conteúdo | Uso aqui |
|---|---|---|
| `CAGEDMOV` | movimentações declaradas no prazo | soma |
| `CAGEDFOR` | declaradas fora do prazo | soma, no mês em que ocorreram |
| `CAGEDEXC` | exclusões de registros anteriores | cancela o registro original |

## Estrutura

```
data/raw/caged/        .7z originais (fora do Git)
data/reference/        CBOs, salário mínimo, municípios (IBGE), INPC, layout oficial
data/processed/partes/ linhas de TI por arquivo (fora do Git)
data/processed/painel/ tabelas finais, usadas no notebook e no dashboard
sql/                   limpeza e agregações em DuckDB
src/                   download, extração, transformação
notebooks/             análise exploratória
dashboard/             aplicativo Streamlit
reports/figures/       gráficos do notebook
tests/                 testes com dados sintéticos
```

## Decisões de método

- **CBOs:** 30 códigos em cinco áreas, em `data/reference/cbo_dados_ti.csv`. Edite o arquivo e rode `src.extract` de novo
  (apague antes `data/processed/partes`) para mudar o recorte.
- **Salário:** só admissões com jornada de 30 a 44 horas, sem aprendizes, intermitentes ou contratos parciais, entre 0,5 e 50
  salários mínimos da época. Os brutos trazem zeros e valores como R$ 690 mil por mês. Uso mediana, que resiste ao que sobra.
- **Inflação:** INPC (série 188 do Banco Central), em reais de out/2026.
- **Município:** o CAGED usa o código IBGE sem o dígito verificador.
- **Gênero e raça:** além da diferença bruta, comparo admissões com a mesma ocupação, UF, escolaridade, faixa etária e ano.

## Limitações

- **A CBO não tem código para analista de dados, engenheiro de dados ou analista de BI.** Esses profissionais são registrados
  em outros códigos e não podem ser isolados. "Cientista de dados" (2112-20) é um código recente: sua alta inclui reclassificação.
- Só emprego com carteira (CLT). PJ e autônomos, comuns em TI, ficam de fora.
- Não há anos de experiência; a idade é uma aproximação. O tipo de admissão vem como "ignorado" no eSocial, o que impede
  isolar o primeiro emprego.
- O município é o do estabelecimento, não o de quem trabalha remotamente.
- Meses recentes ainda recebem declarações fora do prazo e serão revisados.
- A diferença salarial ajustada não controla senioridade nem empresa. É uma associação, não prova de causa.

## RAIS: próximo passo

A RAIS traz o **estoque** anual de vínculos, que o CAGED não tem. Com ela dá para calcular crescimento percentual e
rotatividade por ocupação. Não entrou nesta versão porque nenhuma das cinco perguntas depende dela.

## Fonte

Programa de Disseminação das Estatísticas do Trabalho (PDET), Ministério do Trabalho e Emprego.
