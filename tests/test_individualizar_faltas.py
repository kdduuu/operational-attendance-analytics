import pytest
from src.individualizar_faltas import individualizar_registro


def registro(**alteracoes):
    return {
        'arquivo_origem': '2026/06 - JUNHO/teste.xlsx',
        'aba_origem': 'CONDUTOR TESTE', 'celula_origem': 'C3',
        'descricao_original': 'FALTA O DIA TODO',
        'status_descricao': 'CLASSIFICADO_PROVISORIAMENTE',
        'duracao_proposta': 'INTEGRAL', 'status_data': 'DATA_COMPATIVEL',
        'tipo_data': 'DATA_UNICA', 'data_1_proposta': '2026-06-15',
        'data_2_proposta': '', 'datas_pontuais_propostas': '',
        **alteracoes,
    }


def test_data_unica_preserva_origem():
    original = registro()
    linha, = individualizar_registro(original)
    assert linha['data_ocorrencia_proposta'] == '2026-06-15'
    assert linha['status_individualizacao'] == 'CANDIDATA'
    assert all(linha[k] == v for k, v in original.items())
    assert 'status_individualizacao' not in original


def test_datas_pontuais():
    linhas = individualizar_registro(registro(tipo_data='DATAS_PONTUAIS',
        data_2_proposta='2026-06-18',
        datas_pontuais_propostas='2026-06-15|2026-06-17|2026-06-18'))
    assert [r['data_ocorrencia_proposta'] for r in linhas] == [
        '2026-06-15', '2026-06-17', '2026-06-18']


def test_intervalo_inclusivo_preserva_fim_de_semana():
    linhas = individualizar_registro(registro(tipo_data='INTERVALO',
        data_1_proposta='2026-06-19', data_2_proposta='2026-06-22'))
    assert [r['data_ocorrencia_proposta'] for r in linhas] == [
        '2026-06-19', '2026-06-20', '2026-06-21', '2026-06-22']
    assert all(r['status_individualizacao'] == 'REVISAR_ESCALA' for r in linhas)


@pytest.mark.parametrize('alteracoes,motivo', [
    ({'status_descricao': 'REVISAR'}, 'DESCRICAO_EM_REVISAO'),
    ({'tipo_data': 'PERIODO_ABERTO', 'status_data': 'PARCIAL_SEM_TERMINO'}, 'PERIODO_SEM_TERMINO'),
    ({'status_data': 'DATA_AUSENTE', 'data_1_proposta': ''}, 'DATA_NAO_RESOLVIDA'),
    ({'tipo_data': 'INTERVALO', 'data_2_proposta': '2026-06-14'}, 'DATA_PROPOSTA_INCONSISTENTE'),
    ({'data_1_proposta': '2026-02-30'}, 'DATA_PROPOSTA_INCONSISTENTE'),
    ({'tipo_data': 'DATAS_PONTUAIS', 'data_2_proposta': '2026-06-15',
      'datas_pontuais_propostas': '2026-06-15|2026-06-15'}, 'DATA_PROPOSTA_INCONSISTENTE'),
])
def test_pendencias_preservadas(alteracoes, motivo):
    linha, = individualizar_registro(registro(**alteracoes))
    assert linha['status_individualizacao'] == 'PENDENTE'
    assert linha['data_ocorrencia_proposta'] == ''
    assert motivo in linha['criterio_individualizacao']


def test_parcial_nao_convertida_em_meia_falta():
    linha, = individualizar_registro(registro(duracao_proposta='PARCIAL'))
    assert linha['duracao_proposta'] == 'PARCIAL'


def test_sem_deduplicacao_antecipada():
    a = individualizar_registro(registro())
    b = individualizar_registro(registro(celula_origem='C4'))
    assert len(a + b) == 2
    assert a[0]['celula_origem'] != b[0]['celula_origem']
