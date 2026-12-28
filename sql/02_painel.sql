-- Tabelas compactas usadas pelo notebook e pelo dashboard (cabem no GitHub).
COPY (
    SELECT mes, cbo, ocupacao, grupo, uf, regiao, cod_municipio, municipio, sexo, raca_cor,
           count(*) FILTER (saldo = 1)::INT AS admissoes,
           count(*) FILTER (saldo = -1)::INT AS desligamentos
    FROM movimentacoes GROUP BY ALL ORDER BY mes, cbo, uf, cod_municipio
) TO '{saida}/fluxo.parquet' (FORMAT parquet, COMPRESSION zstd);

COPY (
    SELECT mes, cbo, ocupacao, grupo, uf, regiao, escolaridade, faixa_etaria, sexo, raca_cor,
           round(salario)::INT AS salario, round(salario_real)::INT AS salario_real
    FROM movimentacoes WHERE salario_valido ORDER BY cbo, uf, mes
) TO '{saida}/salarios.parquet' (FORMAT parquet, COMPRESSION zstd);

-- Mercado formal inteiro (todas as ocupações), com ajustes.
COPY (
    SELECT strptime(competenciamov || '01', '%Y%m%d')::DATE AS mes,
           CASE sexo WHEN '1' THEN 'Homem' WHEN '3' THEN 'Mulher' ELSE 'Não identificado' END AS sexo,
           CASE racacor WHEN '1' THEN 'Branca' WHEN '2' THEN 'Preta' WHEN '3' THEN 'Parda'
                        WHEN '4' THEN 'Amarela' WHEN '5' THEN 'Indígena' ELSE 'Não informada' END AS raca_cor,
           sum(CASE WHEN saldomovimentacao = '1'  THEN n * sinal ELSE 0 END)::INT AS admissoes,
           sum(CASE WHEN saldomovimentacao = '-1' THEN n * sinal ELSE 0 END)::INT AS desligamentos
    FROM (SELECT *, CASE origem WHEN 'EXC' THEN -1 ELSE 1 END AS sinal
          FROM read_parquet('{partes}/total_*.parquet'))
    WHERE competenciamov BETWEEN '{inicio}' AND '{fim}'
    GROUP BY ALL ORDER BY ALL
) TO '{saida}/mercado.parquet' (FORMAT parquet, COMPRESSION zstd);
