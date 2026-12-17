import pytest
from src.deduplicar_faltas import deduplicar_registros, operacao


def registro(**alteracoes):
    return dict({
        'aba_origem': 'CONDUTOR TESTE', 'data_ocorrencia_proposta': '2026-04-27',
        'arquivo_origem': '2026/04 - ABRIL/VALE DIGITAL ABRIL DE 2026 - KM.xlsx',
        'celula_origem': 'C3', 'identificacao_a1': 'EMPRESA TESTE', 'identificacao_a2': '',
        'descricao_normalizada': 'FALTA O DIA TODO', 'duracao_proposta': 'INTEGRAL',
        'justificativa_registrada': 'NAO_INFORMADA', 'status_individualizacao': 'CANDIDATA',
    }, **alteracoes)


def test_mesma_operacao_competencias_diferentes():
    origem = [registro(), registro(arquivo_origem='2026/05 - MAIO/VALE DIGITAL MAIO DE 2026- KM.xlsx')]
    saida = deduplicar_registros(origem)
    assert [r['status_deduplicacao'] for r in saida] == ['REPRESENTANTE_PROVISORIO', 'DUPLICIDADE_PROVAVEL']
    assert saida[0]['grupo_deduplicacao'] == saida[1]['grupo_deduplicacao'] != ''
    assert all({k: r[k] for k in original} == original for r, original in zip(saida, origem))
    assert all('status_deduplicacao' not in r for r in origem)


@pytest.mark.parametrize('alteracoes', [
    {'descricao_normalizada': 'FALTA O DIA TODO COM ATESTADO', 'justificativa_registrada': 'ATESTADO'},
    {'identificacao_a1': 'OUTRA EMPRESA'},
    {'arquivo_origem': '2026/05 - MAIO/VALE DIGITAL MAIO DE 2026 - ROTA SUL.xlsx'},
    {'arquivo_origem': 'arquivo_sem_operacao.xlsx'},
    {'duracao_proposta': 'PARCIAL'},
    {'status_individualizacao': 'PENDENTE'},
])
def test_grupo_ambiguo(alteracoes):
    saida = deduplicar_registros([registro(), registro(**alteracoes)])
    assert len(saida) == 2
    assert {r['status_deduplicacao'] for r in saida} == {'REVISAR_GRUPO'}


def test_identificacao_vazia():
    saida = deduplicar_registros([registro(identificacao_a1=''), registro(identificacao_a1='')])
    assert all(r['status_deduplicacao'] == 'REVISAR_GRUPO' for r in saida)


def test_prioriza_data_candidata():
    saida = deduplicar_registros([registro(status_individualizacao='REVISAR_ESCALA'), registro(celula_origem='C4')])
    assert saida[1]['status_deduplicacao'] == 'REPRESENTANTE_PROVISORIO'
    assert saida[0]['status_individualizacao'] == 'REVISAR_ESCALA'


def test_sem_data_e_datas_distintas():
    saida = deduplicar_registros([registro(data_ocorrencia_proposta=''), registro(), registro(data_ocorrencia_proposta='2026-04-28')])
    assert [r['status_deduplicacao'] for r in saida] == ['NAO_AVALIAVEL', 'SEM_REPETICAO_IDENTIFICADA', 'SEM_REPETICAO_IDENTIFICADA']


def test_operacao():
    assert operacao('2026/01/VALE DIGITALJANEIRO DE 2026 - ROTA LESTE.xlsx') == 'ROTA LESTE'
    assert operacao('2026/01/VALE DIGITAL JANEIRO DE 2026- ROTA OESTE.xlsx') == 'ROTA OESTE'


@pytest.mark.parametrize('inverter', [False, True])
def test_complementar_duracao_explicita(inverter):
    integral = registro()
    generica = registro(celula_origem='C4', descricao_normalizada='FALTA',
                       duracao_proposta='NAO_INFORMADA')
    origem = [integral, generica]
    if inverter:
        origem.reverse()
    saida = deduplicar_registros(origem)
    assert len(saida) == 2
    assert [r['duracao_proposta'] for r in saida
            if r['status_deduplicacao'] == 'REPRESENTANTE_PROVISORIO'] == ['INTEGRAL']
    assert all(r['criterio_deduplicacao'] == 'COMPLEMENTAR_DURACAO_INTEGRAL_EXPLICITA' for r in saida)
    assert all({k: r[k] for k in original} == original for r, original in zip(saida, origem))


@pytest.mark.parametrize('inverter', [False, True])
def test_complementar_atestado_pontual(inverter):
    intervalo = registro(status_individualizacao='REVISAR_ESCALA')
    pontual = registro(celula_origem='C4', descricao_normalizada='FALTA O DIA TODO COM ATESTADO',
                       justificativa_registrada='ATESTADO')
    origem = [intervalo, pontual]
    if inverter:
        origem.reverse()
    saida = deduplicar_registros(origem)
    assert len(saida) == 2
    assert [r['justificativa_registrada'] for r in saida
            if r['status_deduplicacao'] == 'REPRESENTANTE_PROVISORIO'] == ['ATESTADO']
    assert all(r['criterio_deduplicacao'] == 'COMPLEMENTAR_ATESTADO_PONTUAL_SOBRE_INTERVALO' for r in saida)
    assert all({k: r[k] for k in original} == original for r, original in zip(saida, origem))


@pytest.mark.parametrize('alteracoes', [
    {'identificacao_a1': 'OUTRA EMPRESA'},
    {'arquivo_origem': '2026/05 - MAIO/VALE DIGITAL MAIO DE 2026 - ROTA SUL.xlsx'},
    {'status_individualizacao': 'PENDENTE'},
    {'justificativa_registrada': 'ATESTADO'},
])
def test_complementar_nao_resolve_conflitos(alteracoes):
    generica = registro(**dict(dict(descricao_normalizada='FALTA',
                                    duracao_proposta='NAO_INFORMADA'), **alteracoes))
    assert all(r['status_deduplicacao'] == 'REVISAR_GRUPO'
               for r in deduplicar_registros([registro(), generica]))


def test_complementar_grupo_maior_permanece_em_revisao():
    generica = registro(descricao_normalizada='FALTA', duracao_proposta='NAO_INFORMADA')
    assert all(r['status_deduplicacao'] == 'REVISAR_GRUPO'
               for r in deduplicar_registros([registro(), generica, registro(celula_origem='C5')]))
