import pytest
from src.individualizar_faltas import individualizar_registro
from src.deduplicar_faltas import deduplicar_registros
from src.aplicar_escala import aplicar_regra


def registro(**alteracoes):
    return {
        'arquivo_origem': '2026/06 - JUNHO/VALE DIGITAL JUNHO DE 2026 - TESTE.xlsx',
        'aba_origem': 'CONDUTOR FICTICIO', 'celula_origem': 'C3',
        'identificacao_a1': 'EMPRESA TESTE', 'identificacao_a2': '',
        'descricao_original': 'FALTA', 'descricao_normalizada': 'FALTA',
        'status_descricao': 'REVISAR', 'duracao_proposta': 'NAO_INFORMADA',
        'justificativa_registrada': 'NAO_INFORMADA', 'status_data': 'DATA_COMPATIVEL',
        'tipo_data': 'DATA_UNICA', 'data_1_proposta': '2026-06-15',
        'data_2_proposta': '', 'datas_pontuais_propostas': '', **alteracoes,
    }


@pytest.mark.parametrize('descricao,duracao,justificativa', [
    ('FALTA', 'NAO_INFORMADA', 'NAO_INFORMADA'),
    ('FALTA COM ATESTADO', 'NAO_INFORMADA', 'ATESTADO'),
    ('FALTA ABONADA - NAO DESCONTAR', 'NAO_INFORMADA', 'ABONO_MENCIONADO'),
    ('FALTA O DIA TODO - ABONAR', 'INTEGRAL', 'ABONO_MENCIONADO'),
    ('FALTA ABONADA', 'NAO_INFORMADA', 'ABONO_MENCIONADO'),
    ('FALTA COM DECLARACAO DE HORAS 2H20', 'NAO_INFORMADA', 'DECLARACAO'),
    ('FALTA A PARTIR DAS 10H30 COM DECLARACAO DE COMP DAS 14H40 AS 15H30 - SOFREU ACIDENTE ABONAR', 'PARCIAL', 'DECLARACAO|ABONO_MENCIONADO'),
])
def test_recupera_sem_alterar_classificacao_original(descricao, duracao, justificativa):
    original = registro(descricao_original=descricao, descricao_normalizada=descricao,
                        duracao_proposta=duracao, justificativa_registrada=justificativa)
    linha, = individualizar_registro(original)
    assert linha['status_individualizacao'] == 'CANDIDATA'
    assert 'AUSENCIA_RECUPERADA' in linha['criterio_individualizacao']
    assert all(linha[k] == v for k, v in original.items())
    resultado, = deduplicar_registros([linha])
    resultado = aplicar_regra(resultado)
    assert resultado['status_apuracao_proposta'] == 'ELEGIVEL_PROVISORIAMENTE'
    assert resultado['duracao_proposta'] == duracao


@pytest.mark.parametrize('descricao', ['FALTA O DIA TODO - DESLIGAMENTO',
    'FALTA COM ATESTADO - 45 DIAS', 'FALTA LICENCA PATERNIDADE',
    'FALTA - INTERNADO', 'FALTA OBITO AVO', 'FALTA 08/09'])
def test_eventos_especiais_e_data_na_descricao_continuam_pendentes(descricao):
    linha, = individualizar_registro(registro(descricao_normalizada=descricao))
    assert linha['status_individualizacao'] == 'PENDENTE'


def test_intervalo_recuperado_respeita_escala():
    linhas = individualizar_registro(registro(tipo_data='INTERVALO',
        data_1_proposta='2026-06-20', data_2_proposta='2026-06-22'))
    resultado = [aplicar_regra(r) for r in deduplicar_registros(linhas)]
    assert [r['status_apuracao_proposta'] for r in resultado] == [
        'ELEGIVEL_PROVISORIAMENTE', 'REVISAR_DOMINGO_INTERVALO', 'ELEGIVEL_PROVISORIAMENTE']


def test_data_ausente_nao_inventada():
    linha, = individualizar_registro(registro(status_data='DATA_AUSENTE', data_1_proposta=''))
    assert linha['status_individualizacao'] == 'PENDENTE'
    assert linha['data_ocorrencia_proposta'] == ''


def test_repeticao_recuperada_passa_pela_deduplicacao():
    a = individualizar_registro(registro())
    b = individualizar_registro(registro(celula_origem='C4'))
    resultado = [aplicar_regra(r) for r in deduplicar_registros(a+b)]
    assert {r['status_apuracao_proposta'] for r in resultado} == {
        'ELEGIVEL_PROVISORIAMENTE', 'DUPLICIDADE_SINALIZADA'}
