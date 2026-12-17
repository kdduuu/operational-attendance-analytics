"""Aplica a escala majoritaria de segunda a sabado sem confirmar ausencias."""
import csv
from collections import Counter
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ENTRADA = RAIZ / 'dados' / 'processados' / 'faltas_deduplicadas.csv'
SAIDA = ENTRADA.with_name('faltas_escala.csv')
CAMPOS_NOVOS = ['dia_semana', 'status_escala', 'criterio_escala', 'status_apuracao_proposta']
CAMPOS_NECESSARIOS = {'data_ocorrencia_proposta', 'status_individualizacao', 'tipo_data',
                     'status_deduplicacao', 'duracao_proposta'}
DIAS = ('SEGUNDA', 'TERCA', 'QUARTA', 'QUINTA', 'SEXTA', 'SABADO', 'DOMINGO')


def avaliar_escala(registro):
    status = registro['status_individualizacao']
    tipo = registro['tipo_data']
    if status == 'PENDENTE':
        return '', 'NAO_AVALIAVEL', 'INDIVIDUALIZACAO_PENDENTE'
    try:
        data = date.fromisoformat(registro['data_ocorrencia_proposta'])
    except (ValueError, TypeError):
        return '', 'NAO_AVALIAVEL', 'DATA_AUSENTE_OU_INVALIDA'
    dia = DIAS[data.weekday()]
    if status == 'REVISAR_ESCALA' and tipo == 'INTERVALO':
        if data.weekday() == 6:
            return dia, 'REVISAR_DOMINGO_INTERVALO', 'DOMINGO_FORA_DA_ESCALA_PADRAO'
        return dia, 'ELEGIVEL_ESCALA_PADRAO', 'INTERVALO_SEGUNDA_A_SABADO_PROVISORIO'
    if status == 'CANDIDATA' and tipo in {'DATA_UNICA', 'DATAS_PONTUAIS'}:
        if data.weekday() == 6:
            return dia, 'REVISAR_DOMINGO_EXPLICITO', 'DATA_PONTUAL_PRESERVADA_FORA_DO_PADRAO'
        return dia, 'DATA_PONTUAL_PRESERVADA', 'DATA_INDIVIDUALIZADA_NAO_EXPANDIDA'
    return dia, 'NAO_AVALIAVEL', 'TIPO_OU_STATUS_INCONSISTENTE'


def aplicar_regra(registro):
    dia, escala, criterio = avaliar_escala(registro)
    dedup = registro['status_deduplicacao']
    if dedup == 'DUPLICIDADE_PROVAVEL':
        apuracao = 'DUPLICIDADE_SINALIZADA'
    elif dedup == 'REVISAR_GRUPO':
        apuracao = 'REVISAR_DUPLICIDADE'
    elif escala == 'NAO_AVALIAVEL' or dedup not in {
        'SEM_REPETICAO_IDENTIFICADA', 'REPRESENTANTE_PROVISORIO'
    }:
        apuracao = 'PENDENTE'
    elif escala in {'REVISAR_DOMINGO_INTERVALO', 'REVISAR_DOMINGO_EXPLICITO'}:
        apuracao = escala
    else:
        apuracao = 'ELEGIVEL_PROVISORIAMENTE'
    return dict(registro, dia_semana=dia, status_escala=escala,
                criterio_escala=criterio, status_apuracao_proposta=apuracao)


def main():
    with ENTRADA.open(encoding='utf-8-sig', newline='') as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=';')
        campos = list(leitor.fieldnames or [])
        faltantes = CAMPOS_NECESSARIOS - set(campos)
        if faltantes:
            raise ValueError(f'Colunas ausentes: {sorted(faltantes)}')
        registros = list(leitor)
    saida = [aplicar_regra(r) for r in registros]
    with SAIDA.open('w', encoding='utf-8-sig', newline='') as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos + CAMPOS_NOVOS, delimiter=';')
        escritor.writeheader()
        escritor.writerows(saida)
    print('APLICACAO PROVISORIA DA ESCALA\n')
    print(f'Linhas de origem: {len(registros)}')
    print(f'Linhas preservadas: {len(saida)}')
    for titulo, campo in [('STATUS DA ESCALA', 'status_escala'),
                          ('STATUS DA APURACAO PROPOSTA', 'status_apuracao_proposta')]:
        print(f'\n{titulo}')
        for categoria, total in sorted(Counter(r[campo] for r in saida).items()):
            print(f'{categoria:40} {total:5}')
    print('\nDURACAO DAS LINHAS ELEGIVEIS PROVISORIAMENTE')
    for categoria, total in sorted(Counter(r['duracao_proposta'] for r in saida
                if r['status_apuracao_proposta'] == 'ELEGIVEL_PROVISORIAMENTE').items()):
        print(f'{categoria:40} {total:5}')
    print(f'\nArquivo gerado: {SAIDA.name}')
    print('Escala majoritaria, nao confirmada por condutor. Feriados nao excluidos.')
    print('Eventos especiais e pendencias ainda nao consolidados; nao e total oficial.')


if __name__ == '__main__':
    main()
