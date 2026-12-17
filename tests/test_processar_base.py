import csv
import sys
from zipfile import ZipFile

import pytest

from src import processar_base as terminal


EXTRACAO = 'Planilhas processadas: 2\nAbas processadas: 3\nRegistros extraidos: 2\n'


def gravar_csv(caminho, campos, linhas):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open('w', encoding='utf-8-sig', newline='') as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos, delimiter=';')
        escritor.writeheader()
        escritor.writerows(linhas)


def criar_fonte(raiz, nome='2026/01-JANEIRO/vale.xlsx'):
    caminho = raiz / 'dados' / 'brutos' / '2026.zip'
    caminho.parent.mkdir(parents=True)
    with ZipFile(caminho, 'w') as arquivo:
        arquivo.writestr(nome, 'conteudo simulado para testar apenas o orquestrador')


def criar_saidas(raiz):
    pasta = raiz / 'dados' / 'processados'
    gravar_csv(pasta / 'faltas_brutas.csv', ['arquivo_origem'],
               [{'arquivo_origem': 'a.xlsx'}, {'arquivo_origem': 'b.xlsx'}])
    gravar_csv(pasta / 'faltas_deduplicadas.csv', ['status_deduplicacao'],
               [{'status_deduplicacao': 'DUPLICIDADE_PROVAVEL'},
                {'status_deduplicacao': 'REPRESENTANTE_PROVISORIO'}])
    campos = ['id_condutor', 'data_ausencia', 'duracao']
    gravar_csv(pasta / 'modelo_bi' / 'fato_ausencias.csv', campos,
               [dict(zip(campos, linha)) for linha in [
                   ('C0001', '2026-01-02', 'INTEGRAL'),
                   ('C0001', '2026-01-03', 'PARCIAL'),
                   ('C0002', '2026-01-03', 'NAO_INFORMADA')]])
    gravar_csv(pasta / 'modelo_bi' / 'fato_eventos.csv', ['evento_candidato'],
               [{'evento_candidato': '1'}, {'evento_candidato': '0'}])


def test_resumo_dinamico(tmp_path):
    criar_saidas(tmp_path)
    resumo = terminal.obter_resumo(tmp_path, EXTRACAO)
    assert list(resumo.values()) == [2, 3, 2, 1, 3, 1, 1, 1, 2, 1, 1]


def test_execucao_em_ordem(tmp_path, monkeypatch, capsys):
    criar_fonte(tmp_path)
    criar_saidas(tmp_path)
    chamados = []

    def simular(raiz, modulo):
        assert raiz == tmp_path
        chamados.append(modulo)
        return EXTRACAO if modulo == 'extrair_faltas' else ''

    monkeypatch.setattr(terminal, 'executar_etapa', simular)
    assert terminal.main(tmp_path) == 0
    assert chamados == [modulo for modulo, _ in terminal.ETAPAS]
    assert 'Processamento concluido com sucesso' in capsys.readouterr().out


def test_interrompe_no_primeiro_erro(tmp_path, monkeypatch, capsys):
    criar_fonte(tmp_path)
    chamados = []

    def simular(raiz, modulo):
        chamados.append(modulo)
        if modulo == 'normalizar_datas':
            raise RuntimeError('falha simulada')
        return EXTRACAO

    monkeypatch.setattr(terminal, 'executar_etapa', simular)
    assert terminal.main(tmp_path) == 1
    assert chamados == ['extrair_faltas', 'diagnosticar_abrangencia', 'normalizar_datas']
    saida = capsys.readouterr().out
    assert 'falha simulada' in saida
    assert 'Nao atualize o Power BI' in saida
    assert 'Processamento concluido com sucesso' not in saida


@pytest.mark.parametrize('nome', [None, '~$vale.xlsx', 'vale.tmp'])
def test_fonte_invalida(tmp_path, monkeypatch, nome):
    if nome:
        criar_fonte(tmp_path, nome)

    def nao_executar(*args):
        pytest.fail('Nenhuma etapa deve ser iniciada com fonte invalida.')

    monkeypatch.setattr(terminal, 'executar_etapa', nao_executar)
    assert terminal.main(tmp_path) == 1


def test_resumo_rejeita_repeticao(tmp_path):
    criar_saidas(tmp_path)
    caminho = tmp_path / 'dados/processados/modelo_bi/fato_ausencias.csv'
    campos = ['id_condutor', 'data_ausencia', 'duracao']
    linha = dict(zip(campos, ['C0001', '2026-01-02', 'INTEGRAL']))
    gravar_csv(caminho, campos, [linha, linha])
    with pytest.raises(ValueError, match='repetidos'):
        terminal.obter_resumo(tmp_path, EXTRACAO)


def test_executa_subprocesso_com_python_atual(tmp_path, monkeypatch):
    def simular(comando, **kwargs):
        assert comando == [sys.executable, '-m', 'src.extrair_faltas']
        assert kwargs['cwd'] == tmp_path
        assert kwargs['env']['PYTHONIOENCODING'] == 'utf-8'
        return terminal.subprocess.CompletedProcess(comando, 0, stdout=EXTRACAO)

    monkeypatch.setattr(terminal.subprocess, 'run', simular)
    assert terminal.executar_etapa(tmp_path, 'extrair_faltas') == EXTRACAO


def test_subprocesso_com_erro(tmp_path, monkeypatch):
    def simular(comando, **kwargs):
        return terminal.subprocess.CompletedProcess(comando, 2, stdout='erro original')

    monkeypatch.setattr(terminal.subprocess, 'run', simular)
    with pytest.raises(RuntimeError, match='erro original'):
        terminal.executar_etapa(tmp_path, 'extrair_faltas')
