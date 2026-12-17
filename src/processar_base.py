"""Executa o pipeline existente e apresenta os resultados no terminal."""

import csv
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter
from zipfile import BadZipFile, ZipFile

RAIZ = Path(__file__).resolve().parents[1]
ETAPAS = (
    ('extrair_faltas', 'Extracao dos Vales Digitais'),
    ('diagnosticar_abrangencia', 'Verificacao de registros adicionais'),
    ('normalizar_datas', 'Normalizacao das datas'),
    ('classificar_descricoes', 'Classificacao das ausencias'),
    ('individualizar_faltas', 'Individualizacao dos periodos'),
    ('deduplicar_faltas', 'Tratamento de duplicidades'),
    ('aplicar_escala', 'Aplicacao da escala de referencia'),
    ('consolidar_eventos', 'Consolidacao dos eventos especiais'),
    ('apurar_horas', 'Apuracao de horas'),
    ('padronizar_entidades', 'Padronizacao dos dados'),
    ('preparar_modelo_bi', 'Geracao da base Power BI'),
)
LINHA = '-' * 64


def numero(valor):
    return f'{valor:,}'.replace(',', '.')


def verificar_fonte(raiz):
    arquivo = raiz / 'dados' / 'brutos' / '2026.zip'
    with ZipFile(arquivo) as fonte:
        planilhas = [item for item in fonte.infolist()
                     if not item.is_dir()
                     and item.filename.lower().endswith('.xlsx')
                     and not Path(item.filename).name.startswith('~$')]
        if not planilhas:
            raise ValueError('O ZIP nao contem planilhas .xlsx elegiveis.')


def executar_etapa(raiz, modulo):
    # Usa o mesmo Python/venv que executou este arquivo.
    processo = subprocess.run(
        [sys.executable, '-m', f'src.{modulo}'],
        cwd=raiz,
        env={**os.environ, 'PYTHONIOENCODING': 'utf-8'},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding='utf-8',
        errors='replace',
        check=False,
    )
    if processo.returncode != 0:
        raise RuntimeError(
            f'src.{modulo} terminou com codigo {processo.returncode}.\n'
            f'{processo.stdout.rstrip()}'
        )
    return processo.stdout


def ler_csv(caminho, campos):
    with caminho.open(encoding='utf-8-sig', newline='') as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=';')
        if not set(campos).issubset(leitor.fieldnames or []):
            raise ValueError(f'Colunas esperadas ausentes em {caminho.name}.')
        return list(leitor)


def contagem_extracao(saida, rotulo):
    resultado = re.search(rf'^{re.escape(rotulo)}:\s*(\d+)\s*$', saida, re.MULTILINE)
    if not resultado:
        raise ValueError(f'Contagem nao encontrada na extracao: {rotulo}.')
    return int(resultado.group(1))


def obter_resumo(raiz, saida_extracao):
    pasta = raiz / 'dados' / 'processados'
    brutas = ler_csv(pasta / 'faltas_brutas.csv', ['arquivo_origem'])
    deduplicadas = ler_csv(pasta / 'faltas_deduplicadas.csv', ['status_deduplicacao'])
    dias = ler_csv(pasta / 'modelo_bi' / 'fato_ausencias.csv',
                   ['id_condutor', 'data_ausencia', 'duracao'])
    eventos = ler_csv(pasta / 'modelo_bi' / 'fato_eventos.csv', ['evento_candidato'])
    duracoes = Counter(r['duracao'] for r in dias)
    pares = {(r['id_condutor'], r['data_ausencia']) for r in dias}
    if len(pares) != len(dias):
        raise ValueError('Existem pares condutor/data repetidos na base final.')
    if set(duracoes) - {'INTEGRAL', 'PARCIAL', 'NAO_INFORMADA'}:
        raise ValueError('Duracao desconhecida na base final.')
    if len(brutas) != contagem_extracao(saida_extracao, 'Registros extraidos'):
        raise ValueError('Total extraido diferente do CSV de origem.')
    if any(r['evento_candidato'] not in {'0', '1'} for r in eventos):
        raise ValueError('Indicador de evento invalido.')
    return {
        'Planilhas processadas': contagem_extracao(saida_extracao, 'Planilhas processadas'),
        'Abas analisadas': contagem_extracao(saida_extracao, 'Abas processadas'),
        'Lancamentos extraidos': len(brutas),
        'Registros repetidos desconsiderados': sum(
            r['status_deduplicacao'] == 'DUPLICIDADE_PROVAVEL' for r in deduplicadas),
        'Ocorrencias de ausencia': len(dias),
        'Dias inteiros de ausencia': duracoes['INTEGRAL'],
        'Faltas parciais': duracoes['PARCIAL'],
        'Duracao nao informada': duracoes['NAO_INFORMADA'],
        'Condutores com ausencias': len({r['id_condutor'] for r in dias}),
        'Eventos candidatos (separados)': sum(r['evento_candidato'] == '1' for r in eventos),
        'Eventos pendentes (separados)': sum(r['evento_candidato'] == '0' for r in eventos),
    }


def main(raiz=RAIZ):
    inicio = perf_counter()
    print(f'\n{LINHA}\nDEMONSTRACAO | GESTAO DE FALTAS OPERACIONAIS')
    print(f'Extracao e processamento dos Vales Digitais\n{LINHA}')
    try:
        verificar_fonte(raiz)
        saida_extracao = ''
        for i, (modulo, titulo) in enumerate(ETAPAS, start=1):
            print(f'[{i:02d}/{len(ETAPAS):02d}] {titulo:<43}', end='', flush=True)
            try:
                saida = executar_etapa(raiz, modulo)
            except (RuntimeError, OSError):
                print(' [ERRO]')
                raise
            print(' [OK]')
            if modulo == 'extrair_faltas':
                saida_extracao = saida
        resumo = obter_resumo(raiz, saida_extracao)
    except (OSError, BadZipFile, ValueError, RuntimeError, csv.Error, KeyboardInterrupt) as erro:
        print(f'\n{LINHA}\nPROCESSAMENTO INTERROMPIDO')
        print(str(erro) or 'Execucao cancelada pelo usuario.')
        print('Nao atualize o Power BI. Alguns CSVs podem ter sido alterados.')
        print('Corrija o problema e execute novamente o processamento completo.')
        return 1

    print(f'\n{LINHA}\nRESULTADOS DO PROCESSAMENTO\n{LINHA}')
    for rotulo, valor in resumo.items():
        print(f'{rotulo:<44} {numero(valor):>12}')
    print(f'{LINHA}\n[OK] Processamento concluido com sucesso!')
    print(f'Tempo total: {perf_counter() - inicio:.1f} s')
    print('Base: dados/processados/modelo_bi/')
    print('Apuracao provisoria. Dias e eventos nao devem ser somados.')
    print(f'Base disponivel para conferencia e atualizacao no Power BI.\n{LINHA}\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
