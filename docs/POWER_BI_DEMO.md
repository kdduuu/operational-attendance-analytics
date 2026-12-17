# Power BI — cópia demonstrativa

A cópia demonstrativa foi atualizada no Power BI Desktop com as sete fontes CSV geradas pelo pipeline fictício. As quatro páginas, o modelo dimensional e as medidas originais foram preservados. O PBIX local permanece ignorado pelo Git; o modelo binário importado não foi integralmente inspecionado de forma independente.

## Atualização local da demonstração

1. Gere a base fictícia e execute o pipeline conforme o README.
2. Na cópia demonstrativa local, acesse Transformar dados > Configurações da fonte de dados (Arquivo atual) e aponte as sete consultas para os CSVs de `dados/processados/modelo_bi/`. Confira parâmetros e etapas M, aplique as alterações e atualize todos os dados.
3. Preserve relacionamentos, medidas DAX, filtros e os quatro layouts. Mantenha a identificação neutra e os rodapés indicando a origem sintética.
4. A página 04 permanece estática. Revise seu conteúdo se a fonte fictícia mudar. Nas páginas 01–03, use Ano = 2026 e os demais filtros em Todos para reproduzir os totais abaixo.
5. Exporte um PDF demonstrativo, revise seu conteúdo e metadados antes de incluí-lo explicitamente no Git. Mantenha PBIX, PBIT e arquivos de dados ignorados. Confirme a autorização de divulgação do código reaproveitado antes da publicação.

## Página 04 — valores e textos da base fictícia

### 01 — Origem e extração
- **96** Planilhas processadas
- **984** Abas analisadas

Os Vales Digitais fictícios de 2026 foram processados automaticamente para identificar condutores, empresas, operações, datas, períodos, tipos de ausência, justificativas e horários informados.

Cada lançamento pode ser conferido diretamente no arquivo, aba e célula de origem. O código de processamento foi submetido a 153 testes automatizados, todos aprovados.

### 02 — Qualidade e tratamento
- **9** Lançamentos com ano divergente
- **55** Registros repetidos identificados

A base demonstrativa inclui propositalmente datas de 2025 em planilhas de 2026, duplicidades, descrições não padronizadas e informações incompletas.

As datas foram interpretadas conforme o contexto, as repetições prováveis foram desconsideradas e as pendências foram separadas para revisão. Os critérios representam uma proposta de apuração operacional.

### 03 — Principais descobertas
- **74,0%** Ausências sem justificativa informada (1.023/1.383)
- **22,0%** Dias concentrados em 11 condutores (213/967; empate na posição de corte do Top 10)

Setembro apresentou o maior volume de faltas integrais (114 dias). Foram identificados 7 períodos prolongados, responsáveis por 73 dias de ausência.

Apenas 53,6% das faltas parciais permitem calcular algum tempo de ausência (185/345). Os indicadores de horas não devem ser somados e não representam o total de horas de trabalho perdidas.

### 04 — Como interpretar os resultados
- **748** Lançamentos de faltas integrais (origens distintas)
- **967** Dias inteiros de ausência

Se três condutores faltam no mesmo dia, são contabilizados três dias de ausência. Um único lançamento de segunda a sexta pode representar cinco dias.

Os 748 lançamentos geraram 967 dias de ausência acumulados. Para os períodos, adotou-se a escala de segunda a sábado como referência demonstrativa.

## Conferência dos cartões

Total: 1.383; integrais: 967; parciais: 345; duração não informada: 71; condutores: 77; minutos declarados: 7.800 (130h); intervalos corridos: 21.600 (360h). Conferir o formato de exibição das medidas existentes. Horas não somáveis.

Os números foram calculados dos CSVs sintéticos após execução do pipeline e conferidos com as páginas demonstrativas visíveis. O modelo binário do PBIX não foi integralmente inspecionado.
