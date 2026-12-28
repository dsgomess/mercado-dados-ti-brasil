-- Movimentações de TI já com ajustes: MOV + FOR (fora do prazo) - EXC (exclusões).
-- EXCEPT ALL cancela UMA linha por exclusão, preservando registros idênticos legítimos.
CREATE OR REPLACE TABLE bruto AS
SELECT * EXCLUDE (competenciadec, origem) FROM read_parquet('{partes}/ti_*.parquet') WHERE origem IN ('MOV', 'FOR')
EXCEPT ALL
SELECT * EXCLUDE (competenciadec, origem) FROM read_parquet('{partes}/ti_*.parquet') WHERE origem = 'EXC';

CREATE OR REPLACE TABLE movimentacoes AS
WITH tipado AS (
    SELECT
        competenciamov                                        AS competencia,
        strptime(competenciamov || '01', '%Y%m%d')::DATE      AS mes,
        b.uf::INT                                             AS cod_uf,
        municipio                                             AS cod_municipio,
        secao, subclasse,
        saldomovimentacao::INT                                AS saldo,
        cbo2002ocupacao                                       AS cbo,
        TRY_CAST(graudeinstrucao AS INT)                      AS cod_escolaridade,
        TRY_CAST(idade AS INT)                                AS idade,
        TRY_CAST(replace(horascontratuais, ',', '.') AS DOUBLE) AS horas,
        racacor, sexo, indicadoraprendiz, indtrabintermitente, indtrabparcial,
        TRY_CAST(replace(salario, ',', '.') AS DOUBLE)        AS salario
    FROM bruto b
    WHERE competenciamov BETWEEN '{inicio}' AND '{fim}'
)
SELECT
    t.competencia, t.mes, year(t.mes) AS ano, t.saldo, t.cbo, c.ocupacao, c.grupo,
    coalesce(m.uf, u.uf, 'NI')                                AS uf,
    coalesce(m.regiao, u.regiao, 'Não identificada')          AS regiao,
    t.cod_municipio, coalesce(m.municipio, 'Não identificado') AS municipio,
    t.secao, t.subclasse, t.idade,
    CASE WHEN cod_escolaridade BETWEEN 1 AND 6 THEN 'Até médio incompleto'
         WHEN cod_escolaridade = 7  THEN 'Médio completo'
         WHEN cod_escolaridade = 8  THEN 'Superior incompleto'
         WHEN cod_escolaridade = 9  THEN 'Superior completo'
         WHEN cod_escolaridade IN (10, 11, 80) THEN 'Pós-graduação'
         ELSE 'Não identificada' END                          AS escolaridade,
    CASE WHEN t.idade BETWEEN 14 AND 24 THEN '14-24'
         WHEN t.idade BETWEEN 25 AND 29 THEN '25-29'
         WHEN t.idade BETWEEN 30 AND 39 THEN '30-39'
         WHEN t.idade BETWEEN 40 AND 49 THEN '40-49'
         WHEN t.idade BETWEEN 50 AND 100 THEN '50+'
         ELSE 'Não identificada' END                          AS faixa_etaria,
    CASE t.sexo WHEN '1' THEN 'Homem' WHEN '3' THEN 'Mulher' ELSE 'Não identificado' END AS sexo,
    CASE t.racacor WHEN '1' THEN 'Branca' WHEN '2' THEN 'Preta' WHEN '3' THEN 'Parda'
                   WHEN '4' THEN 'Amarela' WHEN '5' THEN 'Indígena' ELSE 'Não informada' END AS raca_cor,
    t.salario,
    t.salario * i.fator                                       AS salario_real,
    -- Regra de validade do salário (documentada no README):
    coalesce(t.saldo = 1
        AND t.indicadoraprendiz = '0' AND t.indtrabintermitente = '0' AND t.indtrabparcial = '0'
        AND t.horas BETWEEN 30 AND 44
        AND t.salario BETWEEN {sm_min} * i.salario_minimo AND {sm_max} * i.salario_minimo, false) AS salario_valido
FROM tipado t
JOIN cbo c USING (cbo)
JOIN indices i USING (competencia)
LEFT JOIN municipios m USING (cod_municipio)
LEFT JOIN (SELECT DISTINCT cod_uf, uf, regiao FROM municipios) u ON u.cod_uf = t.cod_uf;
