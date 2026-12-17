import pytest
from src.apurar_horas import interpretar_horas, apurar_registro

@pytest.mark.parametrize('descricao,total', [
    ('FALTA DAS 15H AS 18H',180),
    ('FALTAL DAS 15H ATE AS 18',180),
    ('FALTA DAS 10H AS 11H34 E DAS 13H50 AS 18H',344),
    ('FALTA A PARTIR DAS 15H45 ATE 17H10 COM DECL DE COMPARECIMENTO DAS 15H50 AS 17H',85),
    ('FALTA DAS 8H AS 9H E DAS 16H12 AS 17H',108),
])
def test_intervalos(descricao,total):
    r = interpretar_horas(descricao)
    assert r['status_horas']=='INTERVALO_CALCULADO'
    assert r['minutos_intervalos_corridos']==total

@pytest.mark.parametrize('descricao,total', [('FALTA DE 1H25 COM COMPROVANTE DE ATENDIMENTO',85),('FALTA HORAS - 3:50',230),('FALTA 6H - SEM COMPROVANTE',360)])
def test_declarados(descricao,total):
    r=interpretar_horas(descricao)
    assert r['status_horas']=='DURACAO_DECLARADA'
    assert r['minutos_declarados']==total

@pytest.mark.parametrize('descricao,intervalos', [('FALTA A PARTIR DA 13H COM DECLARACAO DAS 13H AS 18H','13:00-?'),('FALTA ATE 12H COM DECLARCAAO DE ACOMP DAS 07H45 AS 9H','?-12:00'),('FALTA ATE 10H35 E DEPOIS DAS 15H AS 18H','?-10:35|15:00-18:00')])
def test_jornada(descricao,intervalos):
    r=interpretar_horas(descricao)
    assert r['status_horas']=='DEPENDE_JORNADA'
    assert r['intervalos_horarios']==intervalos
    assert r['minutos_intervalos_corridos']==''

@pytest.mark.parametrize('descricao', ['FALTA DAS 18H AS 15H','FALTA DAS 10H AS 11H E DAS 10H30 AS 12H','FALTA ATE 12H75'])
def test_invalidos(descricao):
    assert interpretar_horas(descricao)['status_horas']=='REVISAR_HORARIO'

def test_meio_periodo():
    assert interpretar_horas('MEIA FALTA')['status_horas']=='MEIO_PERIODO_SEM_HORAS'

def test_nao_multiplicar_tempo():
    r=apurar_registro(dict(duracao_proposta='PARCIAL', descricao_normalizada='FALTA DAS 15H AS 18H',tipo_data='INTERVALO'))
    assert r['status_horas']=='REVISAR_ATRIBUICAO_DIARIA'
    assert r['minutos_intervalos_corridos']==''

def test_integral_nao_inventa_horas():
    r=apurar_registro(dict(duracao_proposta='INTEGRAL',descricao_normalizada='FALTA O DIA TODO COM DECLARACAO DAS 15H AS 18H',tipo_data='DATA_UNICA'))
    assert r['status_horas']=='NAO_APLICAVEL'
    assert r['minutos_intervalos_corridos']==''
