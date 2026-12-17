import pytest
from src.aplicar_escala import aplicar_regra


def registro(**alteracoes):
    return dict({'data_ocorrencia_proposta': '2026-06-15',
                 'status_individualizacao': 'REVISAR_ESCALA', 'tipo_data': 'INTERVALO',
                 'status_deduplicacao': 'SEM_REPETICAO_IDENTIFICADA',
                 'duracao_proposta': 'INTEGRAL', 'descricao_original': 'FALTA O DIA TODO'},
                **alteracoes)


@pytest.mark.parametrize('data', ['2026-06-15', '2026-06-20', '2026-04-21'])
def test_intervalo_segunda_sabado_sem_excluir_feriado(data):
    original = registro(data_ocorrencia_proposta=data)
    r = aplicar_regra(original)
    assert r['status_escala'] == 'ELEGIVEL_ESCALA_PADRAO'
    assert r['status_apuracao_proposta'] == 'ELEGIVEL_PROVISORIAMENTE'
    assert all(r[k] == v for k, v in original.items())


def test_domingo_intervalo():
    r = aplicar_regra(registro(data_ocorrencia_proposta='2026-06-21'))
    assert r['status_apuracao_proposta'] == 'REVISAR_DOMINGO_INTERVALO'
    assert r['dia_semana'] == 'DOMINGO'


@pytest.mark.parametrize('tipo', ['DATA_UNICA', 'DATAS_PONTUAIS'])
def test_domingo_pontual(tipo):
    r = aplicar_regra(registro(data_ocorrencia_proposta='2026-06-21', tipo_data=tipo,
                              status_individualizacao='CANDIDATA'))
    assert r['status_apuracao_proposta'] == 'REVISAR_DOMINGO_EXPLICITO'


@pytest.mark.parametrize('dedup,esperado', [
    ('DUPLICIDADE_PROVAVEL', 'DUPLICIDADE_SINALIZADA'),
    ('REVISAR_GRUPO', 'REVISAR_DUPLICIDADE'),
    ('REPRESENTANTE_PROVISORIO', 'ELEGIVEL_PROVISORIAMENTE'),
    ('NAO_AVALIAVEL', 'PENDENTE'),
])
def test_deduplicacao_respeitada(dedup, esperado):
    assert aplicar_regra(registro(status_deduplicacao=dedup))['status_apuracao_proposta'] == esperado


def test_pendente_preservada():
    r = aplicar_regra(registro(status_individualizacao='PENDENTE', data_ocorrencia_proposta=''))
    assert r['status_apuracao_proposta'] == 'PENDENTE'


def test_parcial_com_justificativa_preservada():
    r = aplicar_regra(registro(duracao_proposta='PARCIAL', justificativa_registrada='ATESTADO',
                              tipo_data='DATA_UNICA', status_individualizacao='CANDIDATA'))
    assert r['status_apuracao_proposta'] == 'ELEGIVEL_PROVISORIAMENTE'
    assert r['duracao_proposta'] == 'PARCIAL'
    assert r['justificativa_registrada'] == 'ATESTADO'


def test_data_invalida():
    assert aplicar_regra(registro(data_ocorrencia_proposta='2026-02-30'))['status_apuracao_proposta'] == 'PENDENTE'
