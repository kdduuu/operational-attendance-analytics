"""Sinaliza repeticoes diarias sem apagar registros nem confirmar ausencias."""
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

RAIZ = Path(__file__).resolve().parents[1]
ENTRADA = RAIZ / 'dados' / 'processados' / 'faltas_individualizadas.csv'
SAIDA = ENTRADA.with_name('faltas_deduplicadas.csv')
CAMPOS_NOVOS = ['grupo_deduplicacao', 'status_deduplicacao', 'criterio_deduplicacao']
CAMPOS_NECESSARIOS = {
    'aba_origem', 'data_ocorrencia_proposta', 'arquivo_origem', 'celula_origem',
    'identificacao_a1', 'identificacao_a2', 'descricao_normalizada',
    'duracao_proposta', 'justificativa_registrada', 'status_individualizacao',
}


def texto(valor):
    return ' '.join((valor or '').strip().upper().split())


def operacao(arquivo):
    nome = PurePosixPath(arquivo.replace('\\', '/')).stem
    trecho = re.fullmatch(r'VALE\s+DIGITAL\s*.+?\bDE\s+20\d{2}\s*-\s*(.+)', nome, re.IGNORECASE)
    return texto(trecho.group(1)) if trecho else ''


def identidade(registro):
    return tuple(texto(registro[campo]) for campo in ('identificacao_a1', 'identificacao_a2'))


def chave_grupo(registro):
    nome = texto(registro['aba_origem'])
    data = registro['data_ocorrencia_proposta'].strip()
    return (nome, data) if nome and data else None


def assinatura(registro):
    return tuple(texto(registro[campo]) for campo in (
        'descricao_normalizada', 'duracao_proposta', 'justificativa_registrada'))


def classificar_grupo(grupo):
    ids = {identidade(r) for r in grupo}
    if len(ids) != 1 or not any(next(iter(ids))):
        return 'REVISAR_GRUPO', 'IDENTIFICACAO_INSUFICIENTE_OU_DIVERGENTE'
    arquivos = {r['arquivo_origem'] for r in grupo}
    if len(arquivos) > 1:
        operacoes = {operacao(a) for a in arquivos}
        if '' in operacoes or len(operacoes) != 1:
            return 'REVISAR_GRUPO', 'OPERACAO_DIVERGENTE_OU_NAO_IDENTIFICADA'
    assinaturas = {assinatura(r) for r in grupo}
    if len(assinaturas) != 1 or not all(next(iter(assinaturas))):
        return 'REVISAR_GRUPO', 'DESCRICAO_DURACAO_OU_JUSTIFICATIVA_DIVERGENTE'
    if any(r['status_individualizacao'] not in {'CANDIDATA', 'REVISAR_ESCALA'} for r in grupo):
        return 'REVISAR_GRUPO', 'STATUS_INDIVIDUALIZACAO_NAO_ELEGIVEL'
    return 'DUPLICIDADE_PROVAVEL', 'MESMA_IDENTIFICACAO_DATA_OPERACAO_E_CLASSIFICACAO'



def representante_complementar(grupo):
    """Resolve apenas pares de descricoes complementares observados na auditoria.

    A identidade nominal continua provisoria. Nao resolver duracoes ou
    justificativas efetivamente conflitantes, nem grupos maiores.
    Retorna indice local e criterio, ou None.
    """
    if len(grupo) != 2:
        return None
    ids = {identidade(r) for r in grupo}
    if len(ids) != 1 or not any(next(iter(ids))):
        return None
    ops = {operacao(r['arquivo_origem']) for r in grupo}
    if len(ops) != 1 or '' in ops:
        return None

    integral = ('FALTA O DIA TODO', 'INTEGRAL', 'NAO_INFORMADA')
    generica = ('FALTA', 'NAO_INFORMADA', 'NAO_INFORMADA')
    atestado = ('FALTA O DIA TODO COM ATESTADO', 'INTEGRAL', 'ATESTADO')
    assinaturas = [assinatura(r) for r in grupo]
    if set(assinaturas) == {integral, generica}:
        if all(r['status_individualizacao'] == 'CANDIDATA' for r in grupo):
            return assinaturas.index(integral), 'COMPLEMENTAR_DURACAO_INTEGRAL_EXPLICITA'
    if set(assinaturas) == {integral, atestado}:
        i = assinaturas.index(atestado)
        if (grupo[i]['status_individualizacao'] == 'CANDIDATA'
                and grupo[1-i]['status_individualizacao'] == 'REVISAR_ESCALA'
                and grupo[i]['arquivo_origem'] == grupo[1-i]['arquivo_origem']):
            return i, 'COMPLEMENTAR_ATESTADO_PONTUAL_SOBRE_INTERVALO'
    return None


def deduplicar_registros(registros):
    saida = [dict(r, grupo_deduplicacao='', status_deduplicacao='SEM_REPETICAO_IDENTIFICADA',
                 criterio_deduplicacao='CHAVE_DIARIA_SEM_REPETICAO') for r in registros]
    grupos = defaultdict(list)
    for i, r in enumerate(registros):
        chave = chave_grupo(r)
        if chave is None:
            saida[i].update(status_deduplicacao='NAO_AVALIAVEL',
                            criterio_deduplicacao='SEM_NOME_OU_DATA_PROPOSTA')
        else:
            grupos[chave].append(i)
    numero = 0
    for chave, indices in sorted(grupos.items()):
        if len(indices) == 1:
            continue
        numero += 1
        grupo = [registros[i] for i in indices]
        status, criterio = classificar_grupo(grupo)
        # Preferir a data explicita a uma data expandida de intervalo.
        # Desempatar pela origem, nunca pelo valor financeiro.
        representante = min(indices, key=lambda i: (
            registros[i]['status_individualizacao'] != 'CANDIDATA',
            registros[i]['arquivo_origem'], registros[i]['celula_origem'], i))
        if (status == 'REVISAR_GRUPO'
                and criterio == 'DESCRICAO_DURACAO_OU_JUSTIFICATIVA_DIVERGENTE'):
            complementar = representante_complementar(grupo)
            if complementar is not None:
                indice_local, criterio = complementar
                representante = indices[indice_local]
                status = 'DUPLICIDADE_PROVAVEL'
        for i in indices:
            situacao = status
            if status == 'DUPLICIDADE_PROVAVEL' and i == representante:
                situacao = 'REPRESENTANTE_PROVISORIO'
            saida[i].update(grupo_deduplicacao=f'G{numero:04d}',
                            status_deduplicacao=situacao,
                            criterio_deduplicacao=criterio)
    return saida


def main():
    with ENTRADA.open(encoding='utf-8-sig', newline='') as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=';')
        campos = list(leitor.fieldnames or [])
        faltantes = CAMPOS_NECESSARIOS - set(campos)
        if faltantes:
            raise ValueError(f'Colunas ausentes: {sorted(faltantes)}')
        registros = list(leitor)
    saida = deduplicar_registros(registros)
    with SAIDA.open('w', encoding='utf-8-sig', newline='') as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos + CAMPOS_NOVOS, delimiter=';')
        escritor.writeheader()
        escritor.writerows(saida)
    contagem = Counter(r['status_deduplicacao'] for r in saida)
    grupos = {r['grupo_deduplicacao'] for r in saida if r['grupo_deduplicacao']}
    revisar = {r['grupo_deduplicacao'] for r in saida if r['status_deduplicacao'] == 'REVISAR_GRUPO'}
    print('DEDUPLICACAO PROVISORIA\n')
    print(f'Linhas de origem: {len(registros)}')
    print(f'Linhas preservadas: {len(saida)}')
    print(f'Grupos suspeitos: {len(grupos)}')
    print(f'Grupos para revisao: {len(revisar)}')
    for status, total in sorted(contagem.items()):
        print(f'{status:35} {total:5}')
    print('\nMOTIVOS DE REVISAO (LINHAS)')
    for criterio, total in Counter(r['criterio_deduplicacao'] for r in saida
                                    if r['status_deduplicacao'] == 'REVISAR_GRUPO').most_common():
        print(f'{criterio}: {total}')
    print(f'\nArquivo gerado: {SAIDA.name}')
    print('Nenhuma linha excluida; representantes e duplicidades sao propostas.')


if __name__ == '__main__':
    main()
