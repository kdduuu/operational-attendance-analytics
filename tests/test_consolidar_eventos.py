from src.consolidar_eventos import consolidar, periodo, natureza


def registro(**alteracoes):
    return dict(arquivo_origem='2026/02 - FEVEREIRO/VALE DIGITAL FEVEREIRO DE 2026 - TESTE.xlsx',
                aba_origem='CONDUTOR TESTE', celula_origem='C3', identificacao_a1='EMPRESA TESTE',
                identificacao_a2='', descricao_normalizada='ATESTADO 180 DIAS',
                data_original='2026-01-23 00:00:00', tratamento_proposto='REVISAR_EVENTO_ESPECIAL',
                **{}) | alteracoes


def test_replica_mensal_preservada():
    a = registro()
    b = registro(arquivo_origem='2026/03 - MARCO/VALE DIGITAL MARCO DE 2026 - TESTE.xlsx')
    linhas = consolidar([], [a, b])
    assert len(linhas) == 2 and linhas[0]['grupo_evento'] == linhas[1]['grupo_evento']
    assert {r['status_evento'] for r in linhas} == {'REPRESENTANTE_PROVISORIO', 'REPETICAO_PROVAVEL_EVENTO'}
    assert linhas[0]['dias_mencionados_evento'] == '180'
    assert linhas[0]['fim_explicito_proposto'] == ''


def test_datas_distintas():
    linhas = consolidar([], [registro(), registro(data_original='2026-02-23')])
    assert len({r['grupo_evento'] for r in linhas}) == 2


def test_operacoes_distintas():
    linhas = consolidar([], [registro(), registro(arquivo_origem='2026/02 - FEVEREIRO/VALE DIGITAL FEVEREIRO DE 2026 - OUTRA.xlsx')])
    assert len({r['grupo_evento'] for r in linhas}) == 2


def test_identificacao_ausente():
    assert consolidar([], [registro(identificacao_a1='')])[0]['status_evento'] == 'EVENTO_PENDENTE'


def test_intervalo_na_descricao():
    r = registro(descricao_normalizada='ATESTADO DE 07/01 A 07/02', data_original='')
    assert periodo(r, 'ADICIONAL')[:2] == ('2026-01-07', '2026-02-07')


def test_conflito_intervalo():
    r = registro(descricao_normalizada='ATESTADO DE 07/01 A 07/02')
    assert consolidar([], [r])[0]['status_evento'] == 'EVENTO_PENDENTE'


def test_sem_data():
    r = registro(descricao_normalizada='AFASTADO', data_original='')
    assert consolidar([], [r, r])[0]['grupo_evento'] == ''


def test_administrativo():
    r = registro(descricao_normalizada='RETORNO DO ATESTADO', tratamento_proposto='SEM_EVIDENCIA_NOVA_AUSENCIA')
    assert consolidar([], [r])[0]['status_evento'] == 'SEM_NOVA_AUSENCIA'


def test_principal_preserva_datas_pontuais():
    r = registro(descricao_normalizada='FALTA LICENCA PATERNIDADE', tipo_data='DATAS_PONTUAIS',
                 data_1_proposta='2026-02-12', data_2_proposta='2026-02-14',
                 datas_pontuais_propostas='2026-02-12|2026-02-14', status_data='DATA_INFERIDA')
    linha = consolidar([r], [])[0]
    assert linha['datas_pontuais_evento'] == '2026-02-12|2026-02-14'
    assert linha['fim_explicito_proposto'] == ''


def test_desligamento_nao_confirmado():
    r = registro(descricao_normalizada='FALTA O DIA TODO - DESLIGAMENTO')
    assert natureza(r) == 'DESLIGAMENTO_REVISAR'
    assert consolidar([], [r])[0]['status_evento'] == 'EVENTO_PENDENTE'
