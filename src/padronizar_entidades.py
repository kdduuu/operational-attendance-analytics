"""Padroniza os atributos do relatorio sem apagar evidencias nem presumir identidades."""
import csv
import unicodedata
from collections import Counter
from pathlib import Path

from src.deduplicar_faltas import operacao

PASTA = Path(__file__).resolve().parents[1] / 'dados' / 'processados'
CAMPOS = ['condutor_nome_proposto', 'categoria_origem', 'operacao_proposta',
          'empresa_proposta', 'vinculo_proposto', 'tipo_atuacao_proposto',
          'escopo_relatorio', 'criterio_identificacao']
EMPRESAS = {'EMPRESA A', 'EMPRESA B', 'EMPRESA C'}
AUTONOMOS = {'MEI', 'AUTONOMO'}
# Variantes observadas nos nomes dos arquivos do ZIP original.
# Nao corrigir caracteres globalmente: preservar a categoria de origem.
ALIASES_CATEGORIAS = {'ESPOR\u2561DICO': 'ESPORADICO',
                     'ESCRIT\u0391RIO': 'ESCRITORIO'}


def normalizar(v):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD', v or '')
                            if not unicodedata.combining(c)).upper().split())


def padronizar(r):
    nome = ' '.join((r.get('aba_origem') or '').upper().split())
    categoria = operacao(r.get('arquivo_origem') or '')
    op = normalizar(categoria)
    op = ALIASES_CATEGORIAS.get(op, op)
    ids = {normalizar(r.get(c)) for c in ('identificacao_a1', 'identificacao_a2')}
    empresas = ids & EMPRESAS
    autonomo = bool(ids & AUTONOMOS)
    if len(empresas) > 1 or (empresas and autonomo):
        empresa, vinculo, criterio = 'NÃO INFORMADA', 'NÃO INFORMADO', 'IDENTIFICACAO_CONFLITANTE'
    elif empresas:
        empresa, vinculo, criterio = next(iter(empresas)), 'CLT', 'EMPRESA_RECONHECIDA'
    elif autonomo:
        empresa, vinculo, criterio = 'SEM EMPRESA FIXA', 'AUTÔNOMO/MEI', 'VINCULO_AUTONOMO_RECONHECIDO'
    else:
        empresa, vinculo, criterio = 'NÃO INFORMADA', 'NÃO INFORMADO', 'IDENTIFICACAO_NAO_RECONHECIDA'
    if op == 'ESCRITORIO':
        escopo, atuacao, operacao_final = 'EXCLUIR_ESCRITORIO', 'ESCRITÓRIO', 'ESCRITÓRIO'
    elif op == 'ESPORADICO':
        escopo, atuacao, operacao_final = 'INCLUIR', 'ESPORÁDICO', 'SEM OPERAÇÃO FIXA'
    elif op:
        escopo, atuacao, operacao_final = 'INCLUIR', 'OPERAÇÃO INFORMADA', categoria
    else:
        escopo, atuacao, operacao_final = 'REVISAR_ESCOPO', 'NÃO INFORMADA', 'NÃO INFORMADA'
    if not nome and escopo == 'INCLUIR':
        escopo = 'REVISAR_ESCOPO'
    return dict(r, condutor_nome_proposto=nome, categoria_origem=categoria,
                operacao_proposta=operacao_final, empresa_proposta=empresa,
                vinculo_proposto=vinculo, tipo_atuacao_proposto=atuacao,
                escopo_relatorio=escopo, criterio_identificacao=criterio)


def processar(entrada, destino):
    with entrada.open(encoding='utf-8-sig', newline='') as f:
        leitor = csv.DictReader(f, delimiter=';')
        campos = list(leitor.fieldnames or [])
        faltantes = {'aba_origem', 'arquivo_origem', 'identificacao_a1', 'identificacao_a2'} - set(campos)
        if faltantes:
            raise ValueError(f'{entrada.name}: colunas ausentes: {sorted(faltantes)}')
        linhas = [padronizar(r) for r in leitor]
    with destino.open('w', encoding='utf-8-sig', newline='') as f:
        escritor = csv.DictWriter(f, fieldnames=list(dict.fromkeys(campos + CAMPOS)), delimiter=';')
        escritor.writeheader()
        escritor.writerows(linhas)
    print(f'\n{destino.name}: {len(linhas)} linhas preservadas')
    for campo in ('escopo_relatorio', 'empresa_proposta', 'vinculo_proposto', 'tipo_atuacao_proposto', 'criterio_identificacao'):
        print('\n' + campo.upper())
        for chave, total in sorted(Counter(r[campo] for r in linhas).items()):
            print(f'{chave:40} {total:5}')
    if 'status_apuracao_proposta' in campos:
        print('\nLINHAS DIARIAS ELEGIVEIS POR ESCOPO')
        for chave, total in sorted(Counter(r['escopo_relatorio'] for r in linhas
                    if r['status_apuracao_proposta'] == 'ELEGIVEL_PROVISORIAMENTE').items()):
            print(f'{chave:40} {total:5}')


def main():
    processar(PASTA / 'faltas_horas.csv', PASTA / 'faltas_padronizadas.csv')
    processar(PASTA / 'eventos_especiais.csv', PASTA / 'eventos_padronizados.csv')
    print('\nEscopo INCLUIR nao equivale a elegibilidade de apuracao.')
    print('Nomes ainda nao reconciliados com cadastro de condutores.')
    print('Eventos e dias permanecem em bases distintas.')


if __name__ == '__main__':
    main()
