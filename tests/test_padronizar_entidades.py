import csv
import pytest
from src.padronizar_entidades import padronizar, processar


def registro(op='KM NORTE', a1='', a2='EMPRESA A', nome=' Condutor  Teste '):
    return dict(arquivo_origem=f'2026/01 - JANEIRO/VALE DIGITAL JANEIRO DE 2026 - {op}.xlsx',
                aba_origem=nome, identificacao_a1=a1, identificacao_a2=a2)


@pytest.mark.parametrize('empresa', ['EMPRESA A', 'EMPRESA B', 'EMPRESA C'])
def test_empresas(empresa):
    r = padronizar(registro(a2=empresa))
    assert (r['empresa_proposta'], r['vinculo_proposto']) == (empresa, 'CLT')


@pytest.mark.parametrize('vinculo', ['MEI', ' AUTÔNOMO ', 'AUTONOMO'])
def test_autonomo(vinculo):
    r = padronizar(registro(a2=vinculo))
    assert (r['empresa_proposta'], r['vinculo_proposto']) == ('SEM EMPRESA FIXA', 'AUTÔNOMO/MEI')


@pytest.mark.parametrize('op', ['ESCRITÓRIO', 'ESCRITORIO'])
def test_excluir_escritorio(op):
    original = registro(op=op)
    r = padronizar(original)
    assert r['escopo_relatorio'] == 'EXCLUIR_ESCRITORIO'
    assert all(r[k] == v for k, v in original.items())


def test_esporadico_independente_de_vinculo():
    r = padronizar(registro(op='ESPORÁDICO', a2='MEI'))
    assert (r['escopo_relatorio'], r['operacao_proposta'], r['tipo_atuacao_proposto'], r['vinculo_proposto']) == ('INCLUIR', 'SEM OPERAÇÃO FIXA', 'ESPORÁDICO', 'AUTÔNOMO/MEI')


def test_rateiro():
    r = padronizar(registro(op='RATEIRO'))
    assert (r['escopo_relatorio'], r['operacao_proposta']) == ('INCLUIR', 'RATEIRO')


@pytest.mark.parametrize('a1,a2', [('EMPRESA B','EMPRESA A'), ('MEI','EMPRESA C')])
def test_conflito(a1,a2):
    r = padronizar(registro(a1=a1, a2=a2))
    assert r['criterio_identificacao'] == 'IDENTIFICACAO_CONFLITANTE'
    assert r['vinculo_proposto'] == 'NÃO INFORMADO'


def test_desconhecidos():
    r = padronizar(dict(registro(a2=''), arquivo_origem='teste.xlsx'))
    assert r['escopo_relatorio'] == 'REVISAR_ESCOPO'
    assert r['empresa_proposta'] == 'NÃO INFORMADA'


def test_nome_preservado_e_sem_id_inventado():
    r = padronizar(registro(nome=' João  Teste '))
    assert r['condutor_nome_proposto'] == 'JOÃO TESTE'
    assert r['aba_origem'] == ' João  Teste '
    assert 'condutor_id' not in r
    assert padronizar(registro(nome=''))['escopo_relatorio'] == 'REVISAR_ESCOPO'


def test_processar_preserva_escopo_e_status(tmp_path):
    entrada, saida = tmp_path/'entrada.csv', tmp_path/'saida.csv'
    linhas = [dict(registro(op=op), status_apuracao_proposta='ELEGIVEL_PROVISORIAMENTE') for op in ('ESCRITÓRIO','RATEIRO')]
    with entrada.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]), delimiter=';'); w.writeheader(); w.writerows(linhas)
    processar(entrada, saida)
    with saida.open(encoding='utf-8-sig', newline='') as f:
        resultado = list(csv.DictReader(f, delimiter=';'))
    assert len(resultado) == 2
    assert resultado[0]['escopo_relatorio'] == 'EXCLUIR_ESCRITORIO'
    assert resultado[1]['status_apuracao_proposta'] == 'ELEGIVEL_PROVISORIAMENTE'


@pytest.mark.parametrize('op,escopo,atuacao,operacao_final', [
    ('ESCRIT\u03b1RIO', 'EXCLUIR_ESCRITORIO', 'ESCRITÓRIO', 'ESCRITÓRIO'),
    ('ESCRIT\u0391RIO', 'EXCLUIR_ESCRITORIO', 'ESCRITÓRIO', 'ESCRITÓRIO'),
    ('ESPOR\u2561DICO', 'INCLUIR', 'ESPORÁDICO', 'SEM OPERAÇÃO FIXA'),
])
def test_variantes_reais_zip(op, escopo, atuacao, operacao_final):
    original = registro(op=op)
    r = padronizar(original)
    assert r['escopo_relatorio'] == escopo
    assert r['tipo_atuacao_proposto'] == atuacao
    assert r['operacao_proposta'] == operacao_final
    assert r['categoria_origem'] == op.upper()
    assert all(r[k] == v for k, v in original.items())

def test_integracao_categorias_corrompidas(tmp_path):
    entrada, saida = tmp_path/'entrada.csv', tmp_path/'saida.csv'
    linhas = [dict(registro(op=op), status_apuracao_proposta='ELEGIVEL_PROVISORIAMENTE')
              for op in ('ESCRIT\u03b1RIO', 'ESPOR\u2561DICO', 'RATEIRO')]
    with entrada.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]), delimiter=';')
        w.writeheader(); w.writerows(linhas)
    processar(entrada, saida)
    with saida.open(encoding='utf-8-sig', newline='') as f:
        resultado = list(csv.DictReader(f, delimiter=';'))
    assert len(resultado) == 3
    assert [r['escopo_relatorio'] for r in resultado] == ['EXCLUIR_ESCRITORIO', 'INCLUIR', 'INCLUIR']
    assert resultado[1]['operacao_proposta'] == 'SEM OPERAÇÃO FIXA'
    assert resultado[2]['operacao_proposta'] == 'RATEIRO'
