"""Gera datas candidatas sem confirmar faltas ou presumir a escala."""
import csv
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ENTRADA = RAIZ / 'dados' / 'processados' / 'faltas_classificadas.csv'
SAIDA = ENTRADA.with_name('faltas_individualizadas.csv')
CAMPOS_NOVOS = [
    'data_ocorrencia_proposta', 'status_individualizacao',
    'criterio_individualizacao',
]
STATUS_DATAS_ACEITOS = {
    'DATA_COMPATIVEL', 'DATA_INFERIDA', 'CORRECAO_CONTEXTUAL',
    'INTERPRETADO_FORA_COMPETENCIA', 'DATA_EXPLICITA',
}
CAMPOS_NECESSARIOS = {
    'arquivo_origem', 'aba_origem', 'celula_origem', 'status_data',
    'tipo_data', 'data_1_proposta', 'data_2_proposta',
    'datas_pontuais_propostas', 'status_descricao', 'duracao_proposta',
}


# Descricoes revisadas nesta etapa: a ausencia esta registrada, mesmo
# quando a duracao ou a justificativa ainda requer interpretacao.
# Lista restrita aos casos observados; nao libera outros eventos especiais.
DESCRICOES_RECUPERAVEIS = {
    'FALTA',
    'FALTA COM ATESTADO',
    'FALTA ABONADA - NAO DESCONTAR',
    'FALTA O DIA TODO - ABONAR',
    'FALTA ABONADA',
    'FALTA COM DECLARACAO DE HORAS 2H20',
    'FALTA A PARTIR DAS 10H30 COM DECLARACAO DE COMP DAS 14H40 AS 15H30 - SOFREU ACIDENTE ABONAR',
}


def recuperar_descricao(registro):
    return (
        registro['status_descricao'] == 'REVISAR'
        and registro.get('descricao_normalizada', '') in DESCRICOES_RECUPERAVEIS
        and registro['duracao_proposta'] in {'INTEGRAL', 'PARCIAL', 'NAO_INFORMADA'}
    )


def montar_linha(registro, data_proposta, status, criterio):
    return {
        **registro,
        'data_ocorrencia_proposta': data_proposta,
        'status_individualizacao': status,
        'criterio_individualizacao': criterio,
    }


def individualizar_registro(registro):
    pendencias = []
    recuperada = recuperar_descricao(registro)
    if registro['status_descricao'] != 'CLASSIFICADO_PROVISORIAMENTE' and not recuperada:
        pendencias.append('DESCRICAO_EM_REVISAO')
    if registro['tipo_data'] == 'PERIODO_ABERTO':
        pendencias.append('PERIODO_SEM_TERMINO')
    elif registro['status_data'] not in STATUS_DATAS_ACEITOS:
        pendencias.append('DATA_NAO_RESOLVIDA')
    if pendencias:
        return [montar_linha(registro, '', 'PENDENTE', '|'.join(pendencias))]

    tipo = registro['tipo_data']
    try:
        inicio = date.fromisoformat(registro['data_1_proposta'])
        if tipo == 'DATA_UNICA':
            datas = [inicio]
        elif tipo == 'DATAS_PONTUAIS':
            datas = [date.fromisoformat(d) for d in registro['datas_pontuais_propostas'].split('|')]
            fim = date.fromisoformat(registro['data_2_proposta'])
            if len(datas) < 2 or len(set(datas)) != len(datas) or datas[0] != inicio or datas[-1] != fim:
                raise ValueError('Lista de datas inconsistente')
        elif tipo == 'INTERVALO':
            fim = date.fromisoformat(registro['data_2_proposta'])
            if fim < inicio or fim.year != inicio.year:
                raise ValueError('Intervalo fora do escopo anual ou invertido')
            datas = [inicio + timedelta(days=i) for i in range((fim - inicio).days + 1)]
        else:
            raise ValueError('Tipo desconhecido')
    except (ValueError, TypeError):
        return [montar_linha(registro, '', 'PENDENTE', 'DATA_PROPOSTA_INCONSISTENTE')]

    status = 'REVISAR_ESCALA' if tipo == 'INTERVALO' else 'CANDIDATA'
    criterio = 'INTERVALO_CALENDARIO_SEM_ESCALA' if tipo == 'INTERVALO' else tipo
    if recuperada:
        criterio += '|AUSENCIA_RECUPERADA_DESCRICAO_EM_REVISAO'
    return [montar_linha(registro, d.isoformat(), status, criterio) for d in datas]


def main():
    linhas = []
    total_origens = 0
    origens_por_status = Counter()
    linhas_por_status = Counter()
    with ENTRADA.open(encoding='utf-8-sig', newline='') as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=';')
        campos = list(leitor.fieldnames or [])
        faltantes = CAMPOS_NECESSARIOS - set(campos)
        if faltantes:
            raise ValueError(f'Colunas ausentes: {sorted(faltantes)}')
        for registro in leitor:
            resultado = individualizar_registro(registro)
            total_origens += 1
            origens_por_status[resultado[0]['status_individualizacao']] += 1
            linhas_por_status.update(r['status_individualizacao'] for r in resultado)
            linhas.extend(resultado)

    with SAIDA.open('w', encoding='utf-8-sig', newline='') as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos + CAMPOS_NOVOS, delimiter=';')
        escritor.writeheader()
        escritor.writerows(linhas)

    print('INDIVIDUALIZACAO DAS FALTAS\n')
    print(f'Lancamentos de origem preservados: {total_origens}')
    print(f'Linhas geradas: {len(linhas)}')
    print('\nSTATUS                     LANCAMENTOS     LINHAS')
    for status in ('CANDIDATA', 'REVISAR_ESCALA', 'PENDENTE'):
        print(f'{status:26} {origens_por_status[status]:11} {linhas_por_status[status]:10}')
    recuperadas = [r for r in linhas if 'AUSENCIA_RECUPERADA_DESCRICAO_EM_REVISAO' in r['criterio_individualizacao']]
    origens_recuperadas = {(r['arquivo_origem'], r['aba_origem'], r['celula_origem']) for r in recuperadas}
    print(f'\nLancamentos recuperados nesta revisao: {len(origens_recuperadas)}')
    print(f'Linhas candidatas desses lancamentos: {len(recuperadas)}')
    print(f'\nArquivo gerado: {SAIDA.name}')
    print('Datas candidatas nao equivalem a faltas confirmadas.')
    print('Eventos adicionais permanecem na base de abrangencia.')


if __name__ == '__main__':
    main()
