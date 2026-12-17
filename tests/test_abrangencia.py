import pytest
from openpyxl import Workbook
from src.extrair_faltas import extrair_registros
from src.classificar_descricoes import classificar_descricao
from src.diagnosticar_abrangencia import identificar_candidato, propor_tratamento


def test_faltal_incorporado_sem_alterar_original():
    wb = Workbook()
    try:
        wb.active['C3'] = 'FALTAL DAS 15H ATE AS 18'
        registros = extrair_registros(wb.active, 'teste.xlsx')
        assert len(registros) == 1
        descricao = registros[0]['descricao_original']
        assert descricao == 'FALTAL DAS 15H ATE AS 18'
        classificacao = classificar_descricao(descricao)
        assert classificacao['duracao_proposta'] == 'PARCIAL'
        assert 'CORRECAO_TEXTUAL_FALTAL_HORARIO_FINAL' in classificacao['criterio_descricao']
        assert identificar_candidato(descricao) is None
    finally:
        wb.close()


@pytest.mark.parametrize('descricao,esperado', [
    ('ATESTADO 180 DIAS', 'REVISAR_EVENTO_ESPECIAL'),
    ('ACIDENTE (ESTA INTERNADO SEM PREVISAO DE ALTA)', 'REVISAR_EVENTO_ESPECIAL'),
    ('LICENCA PATERNIDADE', 'REVISAR_EVENTO_ESPECIAL'),
    ('RETORNO DO ATESTADO', 'SEM_EVIDENCIA_NOVA_AUSENCIA'),
    ('DESCONTAR VR + VT DO PERIODO AFASTADO EM FEVEREIRO', 'SEM_EVIDENCIA_NOVA_AUSENCIA'),
    ('VEIO A OBITO - RESCISAO', 'SEM_EVIDENCIA_NOVA_AUSENCIA'),
    ('ATESTADO APOS EXPEDIENTE (TRABALHOU NORMAL)', 'SEM_EVIDENCIA_NOVA_AUSENCIA'),
    ('DECLARACAO', 'REVISAR_NAO_CLASSIFICADO'),
])
def test_tratamento_candidato(descricao, esperado):
    assert identificar_candidato(descricao) is not None
    assert propor_tratamento(descricao) == esperado


@pytest.mark.parametrize('descricao,duracao,justificativa', [
    ('FALTA O DIA TODO COM DECLARACAO DAS 14H AS 15H', 'INTEGRAL', 'DECLARACAO'),
    ('FALTA A PARTIR DA 13H', 'PARCIAL', 'NAO_INFORMADA'),
    ('FALTA', 'NAO_INFORMADA', 'NAO_INFORMADA'),
    ('FALTA O DIA TODO COM ATESTADO', 'INTEGRAL', 'ATESTADO'),
])
def test_classificacao_descricoes(descricao, duracao, justificativa):
    resultado = classificar_descricao(descricao)
    assert resultado['duracao_proposta'] == duracao
    assert resultado['justificativa_registrada'] == justificativa
