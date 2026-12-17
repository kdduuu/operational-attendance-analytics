import pytest
from src.preparar_modelo_bi import montar, minuto


def comum(**kwargs):
    return dict(dict(condutor_nome_proposto='CONDUTOR TESTE', empresa_proposta='EMPRESA A',
        vinculo_proposto='CLT', operacao_proposta='RATEIRO', tipo_atuacao_proposto='OPERAÇÃO INFORMADA',
        escopo_relatorio='INCLUIR', arquivo_origem='teste.xlsx', aba_origem='TESTE', celula_origem='C3'), **kwargs)


def dia(**kwargs):
    return dict(comum(), **dict(dict(data_ocorrencia_proposta='2026-01-02', duracao_proposta='PARCIAL',
        justificativa_registrada='ATESTADO', status_apuracao_proposta='ELEGIVEL_PROVISORIAMENTE',
        status_horas='DEPENDE_JORNADA', intervalos_horarios='13:00-?', minutos_declarados='',
        minutos_intervalos_corridos='', status_data='DATA_COMPATIVEL', status_escala='DATA_PONTUAL_PRESERVADA',
        status_deduplicacao='SEM_REPETICAO_IDENTIFICADA', data_original='2026-01-02 00:00:00',
        tipo_data='DATA_UNICA'), **kwargs))


def evento(**kwargs):
    return dict(comum(), **dict(dict(natureza_evento='ATESTADO_REVISAR', inicio_proposto='2026-01-02',
        fim_explicito_proposto='', datas_pontuais_evento='', dias_mencionados_evento='45',
        status_evento='EVENTO_CANDIDATO', criterio_periodo='DATA_ORIGINAL', base_origem='ADICIONAL'), **kwargs))


def test_escopo_e_elegibilidade():
    t = montar([dia(), dia(escopo_relatorio='EXCLUIR_ESCRITORIO'), dia(status_apuracao_proposta='PENDENTE')], [])
    assert len(t['fato_ausencias'][1]) == 1
    assert sum(r['linhas'] for r in t['auditoria_apuracao'][1]) == 3


def test_eventos_separados():
    t = montar([dia()], [evento(), evento(status_evento='REPETICAO_PROVAVEL_EVENTO'),
                         evento(status_evento='SEM_NOVA_AUSENCIA'), evento(status_evento='EVENTO_PENDENTE'),
                         evento(escopo_relatorio='EXCLUIR_ESCRITORIO')])
    assert len(t['fato_ausencias'][1]) == 1
    assert len(t['fato_eventos'][1]) == 2
    assert sum(r['evento_candidato'] for r in t['fato_eventos'][1]) == 1


def test_dimensoes_compartilhadas():
    t = montar([dia()], [evento()]); a=t['fato_ausencias'][1][0]; e=t['fato_eventos'][1][0]
    for campo in ['id_condutor','id_empresa_vinculo','id_operacao']:
        assert a[campo] == e[campo]
    assert len(t['dim_condutor'][1]) == 1


def test_horas_desconhecidas_nao_viram_zero():
    t = montar([dia()], [])
    assert t['fato_ausencias'][1][0]['minutos_declarados'] == ''
    assert t['fato_ausencias'][1][0]['minutos_intervalos_corridos'] == ''


def test_horas_distintas():
    t = montar([dia(minutos_declarados='85'), dia(data_ocorrencia_proposta='2026-01-03', minutos_intervalos_corridos='180')], [])
    assert t['fato_ausencias'][1][0]['minutos_declarados'] == 85
    assert t['fato_ausencias'][1][1]['minutos_intervalos_corridos'] == 180


def test_calendario_e_evento_sem_data():
    t = montar([], [evento(inicio_proposto='', status_evento='EVENTO_PENDENTE')])
    assert len(t['dim_calendario'][1]) == 365
    assert t['fato_eventos'][1][0]['data_inicio'] == ''


def test_bloqueia_duplicidade_diaria():
    with pytest.raises(ValueError, match='repetidos'):
        montar([dia(), dia()], [])


def test_vinculo_historico_nao_sobrescrito():
    t = montar([dia(), dia(data_ocorrencia_proposta='2026-01-03', empresa_proposta='EMPRESA B')], [])
    assert len(t['dim_empresa_vinculo'][1]) == 2
    assert len(t['dim_condutor'][1]) == 1


@pytest.mark.parametrize('valor', ['0', '-5', 'abc'])
def test_minuto_invalido(valor):
    with pytest.raises(ValueError):
        minuto(valor)


def test_periodo_original_preservado_sem_alterar_granularidade():
    primeiro = dia(data_original='02/01 a 03/01', tipo_data='INTERVALO', duracao_proposta='INTEGRAL')
    segundo = dict(primeiro, data_ocorrencia_proposta='2026-01-03')
    campos, linhas = montar([primeiro, segundo], [])['fato_ausencias']
    assert campos[-2:] == ['data_original', 'tipo_data']
    assert len(linhas) == 2
    assert {r['data_ausencia'] for r in linhas} == {'2026-01-02', '2026-01-03'}
    assert all(r['data_original'] == '02/01 a 03/01' and r['tipo_data'] == 'INTERVALO' for r in linhas)
    assert all(r['celula_origem'] == 'C3' for r in linhas)
    assert all(set(r) == set(campos) for r in linhas)
