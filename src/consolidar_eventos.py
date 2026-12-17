"""Organiza evidencias de eventos especiais, sem apurar dias de trabalho."""
import csv
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path, PurePosixPath

PASTA = Path(__file__).resolve().parents[1] / 'dados' / 'processados'
CAMPOS = ['base_origem', 'natureza_evento', 'inicio_proposto', 'fim_explicito_proposto',
          'datas_pontuais_evento', 'dias_mencionados_evento', 'criterio_periodo',
          'grupo_evento', 'status_evento']
INTERVALO = re.compile(r'\bATESTADO\s+(?:DE\s+)?(\d{1,2}/\d{1,2})\s+(?:A|ATE)\s+(\d{1,2}/\d{1,2})\b')


def texto(v):
    return ' '.join((v or '').upper().split())


def natureza(r):
    t = texto(r['descricao_normalizada'])
    if r.get('tratamento_proposto') == 'SEM_EVIDENCIA_NOVA_AUSENCIA':
        return 'REGISTRO_ADMINISTRATIVO'
    if 'DESLIGAMENTO' in t or 'RESCISAO' in t:
        return 'DESLIGAMENTO_REVISAR'
    if 'LICENCA PATERNIDADE' in t:
        return 'LICENCA_PATERNIDADE'
    if 'OBITO' in t:
        return 'AUSENCIA_POR_OBITO'
    if re.search(r'\b(?:AFASTAD\w*|AFASTAMENTO|INTERNAD\w*|INTERNACAO|INSS)\b', t):
        return 'AFASTAMENTO_REVISAR'
    if 'ATESTADO' in t:
        return 'ATESTADO_REVISAR'
    return 'AUSENCIA_PENDENTE'


def data_valida(s):
    if not s:
        return ''
    for formato in ('%d/%m/%Y', '%d/%m/%y'):
        try:
            return datetime.strptime(s.strip(), formato).date().isoformat()
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(s.strip()).date().isoformat()
    except ValueError:
        return ''


def periodo(r, base):
    t = texto(r['descricao_normalizada'])
    dias = '|'.join(re.findall(r'\b(\d+)\s+DIAS?\b', t))
    if base == 'PRINCIPAL':
        inicio = data_valida(r.get('data_1_proposta', ''))
        fim = data_valida(r.get('data_2_proposta', '')) if r.get('tipo_data') == 'INTERVALO' else ''
        pontuais = r.get('datas_pontuais_propostas', '') if r.get('tipo_data') == 'DATAS_PONTUAIS' else ''
        return inicio, fim, pontuais, dias, 'DATA_NORMALIZADA_' + r.get('status_data', '')
    inicio = data_valida(r.get('data_original', ''))
    trecho = INTERVALO.search(t)
    if trecho:
        try:
            ano = int(r['arquivo_origem'].replace('\\', '/').split('/')[0])
            a, b = [datetime.strptime(f'{v}/{ano}', '%d/%m/%Y').date() for v in trecho.groups()]
            if b < a or (inicio and inicio != a.isoformat()):
                return inicio, '', '', dias, 'CONFLITO_PERIODO_REVISAR'
            return a.isoformat(), b.isoformat(), '', dias, 'INTERVALO_DESCRICAO_ANO_DA_PASTA'
        except (ValueError, IndexError):
            return inicio, '', '', dias, 'PERIODO_INVALIDO_REVISAR'
    return inicio, '', '', dias, 'DATA_ORIGINAL' if inicio else 'SEM_DATA_RECUPERADA'


def operacao(arquivo):
    nome = PurePosixPath(arquivo.replace('\\', '/')).stem
    m = re.fullmatch(r'VALE\s+DIGITAL\s*.+?\bDE\s+20\d{2}\s*-\s*(.+)', nome, re.I)
    return texto(m.group(1)) if m else ''


def chave(r):
    ids = tuple(texto(r.get(c)) for c in ('identificacao_a1', 'identificacao_a2'))
    nome = texto(r.get('aba_origem'))
    op = operacao(r['arquivo_origem'])
    if (not nome or not any(ids) or not op or not r['inicio_proposto']
            or r['natureza_evento'] in {'REGISTRO_ADMINISTRATIVO', 'DESLIGAMENTO_REVISAR', 'AUSENCIA_PENDENTE'}
            or 'CONFLITO' in r['criterio_periodo'] or 'INVALIDO' in r['criterio_periodo']):
        return None
    return (nome, ids, op, r['natureza_evento'], texto(r['descricao_normalizada']),
            r['inicio_proposto'], r['fim_explicito_proposto'], r['datas_pontuais_evento'], r['dias_mencionados_evento'])


def consolidar(principais, adicionais):
    saida = []
    for base, registros in [('PRINCIPAL', principais), ('ADICIONAL', adicionais)]:
        for r in registros:
            inicio, fim, pontuais, dias, criterio = periodo(r, base)
            n = natureza(r)
            saida.append(dict(r, base_origem=base, natureza_evento=n,
                             inicio_proposto=inicio, fim_explicito_proposto=fim,
                             datas_pontuais_evento=pontuais, dias_mencionados_evento=dias,
                             criterio_periodo=criterio, grupo_evento='',
                             status_evento='SEM_NOVA_AUSENCIA' if n == 'REGISTRO_ADMINISTRATIVO' else 'EVENTO_PENDENTE'))
    grupos = defaultdict(list)
    for i, r in enumerate(saida):
        k = chave(r)
        if k is not None:
            grupos[k].append(i)
    for n, (_, indices) in enumerate(sorted(grupos.items()), 1):
        representante = min(indices, key=lambda i: (saida[i]['arquivo_origem'], saida[i]['celula_origem'], i))
        for i in indices:
            saida[i]['grupo_evento'] = f'E{n:04d}'
            saida[i]['status_evento'] = ('EVENTO_CANDIDATO' if len(indices) == 1 else
                'REPRESENTANTE_PROVISORIO' if i == representante else 'REPETICAO_PROVAVEL_EVENTO')
    return saida


def ler(nome):
    with (PASTA / nome).open(encoding='utf-8-sig', newline='') as f:
        leitor = csv.DictReader(f, delimiter=';')
        return list(leitor), list(leitor.fieldnames or [])


def main():
    principal, campos1 = ler('faltas_individualizadas.csv')
    adicionais, campos2 = ler('candidatos_adicionais.csv')
    if 'status_individualizacao' not in campos1 or 'tratamento_proposto' not in campos2:
        raise ValueError('Bases desatualizadas; execute o pipeline anterior.')
    pendentes = [r for r in principal if r['status_individualizacao'] == 'PENDENTE']
    saida = consolidar(pendentes, adicionais)
    campos = list(dict.fromkeys(campos1 + campos2 + CAMPOS))
    destino = PASTA / 'eventos_especiais.csv'
    with destino.open('w', encoding='utf-8-sig', newline='') as f:
        escritor = csv.DictWriter(f, fieldnames=campos, delimiter=';')
        escritor.writeheader()
        escritor.writerows(saida)
    print('CONSOLIDACAO PROVISORIA DE EVENTOS\n')
    print(f'Pendencias da base principal: {len(pendentes)}')
    print(f'Candidatos adicionais: {len(adicionais)}')
    print(f'Linhas preservadas: {len(saida)}')
    for titulo, campo in [('NATUREZA', 'natureza_evento'), ('STATUS', 'status_evento')]:
        print('\n' + titulo)
        for chave_, qtd in sorted(Counter(r[campo] for r in saida).items()):
            print(f'{chave_:38} {qtd:5}')
    print(f'\nArquivo gerado: {destino.name}')
    print('Grupos provisorios; nao somar dias mencionados nem juntar ao total diario.')


if __name__ == '__main__':
    main()
