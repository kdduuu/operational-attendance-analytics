"""Exporta fatos e dimensoes para o Power BI, sem confirmar dados provisorios."""
import csv
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

PASTA = Path(__file__).resolve().parents[1] / 'dados' / 'processados'
DESTINO = PASTA / 'modelo_bi'
ELEGIVEL = 'ELEGIVEL_PROVISORIAMENTE'
EVENTOS_CONTAVEIS = {'EVENTO_CANDIDATO', 'REPRESENTANTE_PROVISORIO'}
EVENTOS_VISIVEIS = EVENTOS_CONTAVEIS | {'EVENTO_PENDENTE'}
COMUNS = ['condutor_nome_proposto', 'empresa_proposta', 'vinculo_proposto',
          'operacao_proposta', 'tipo_atuacao_proposto', 'escopo_relatorio',
          'arquivo_origem', 'aba_origem', 'celula_origem']
DIARIOS = ['data_ocorrencia_proposta', 'duracao_proposta', 'justificativa_registrada',
           'status_apuracao_proposta', 'status_horas', 'intervalos_horarios',
           'minutos_declarados', 'minutos_intervalos_corridos', 'status_data',
           'status_escala', 'status_deduplicacao', 'data_original', 'tipo_data']
EVENTOS = ['natureza_evento', 'inicio_proposto', 'fim_explicito_proposto',
           'datas_pontuais_evento', 'dias_mencionados_evento', 'status_evento',
           'criterio_periodo', 'base_origem']
CHAVES = ['id_condutor', 'id_empresa_vinculo', 'id_operacao']
ORIGEM = ['arquivo_origem', 'aba_origem', 'celula_origem']
MESES = ('Janeiro','Fevereiro','Março','Abril','Maio','Junho','Julho','Agosto',
         'Setembro','Outubro','Novembro','Dezembro')


def ler(arquivo, obrigatorios):
    with arquivo.open(encoding='utf-8-sig', newline='') as f:
        leitor = csv.DictReader(f, delimiter=';')
        faltantes = set(obrigatorios) - set(leitor.fieldnames or [])
        if faltantes:
            raise ValueError(f'{arquivo.name}: colunas ausentes: {sorted(faltantes)}')
        return list(leitor)


def tabela_dimensao(registros, campos, id_campo, prefixo):
    valores = sorted({tuple(r[c] for c in campos) for r in registros})
    mapa = {v: f'{prefixo}{i:04d}' for i, v in enumerate(valores, 1)}
    linhas = [dict(zip(campos, v), **{id_campo: mapa[v]}) for v in valores]
    return mapa, ([id_campo] + campos, linhas)


def data_iso(v, obrigatoria=False):
    if not v and not obrigatoria:
        return ''
    return date.fromisoformat(v).isoformat()


def minuto(v):
    if v == '':
        return ''
    n = int(v)
    if n <= 0:
        raise ValueError('Tempo informado deve ser positivo; desconhecido deve ficar vazio.')
    return n


def montar(diarios, eventos):
    dias = [r for r in diarios if r['escopo_relatorio'] == 'INCLUIR'
            and r['status_apuracao_proposta'] == ELEGIVEL]
    especiais = [r for r in eventos if r['escopo_relatorio'] == 'INCLUIR'
                 and r['status_evento'] in EVENTOS_VISIVEIS]
    registros = dias + especiais
    specs = [
        ('dim_condutor', ['condutor_nome_proposto'], 'id_condutor', 'C'),
        ('dim_empresa_vinculo', ['empresa_proposta', 'vinculo_proposto'], 'id_empresa_vinculo', 'V'),
        ('dim_operacao', ['operacao_proposta', 'tipo_atuacao_proposto'], 'id_operacao', 'O'),
    ]
    tabelas = {}; mapas = []
    for nome, campos, id_campo, prefixo in specs:
        mapa, tabela = tabela_dimensao(registros, campos, id_campo, prefixo)
        tabelas[nome] = tabela
        mapas.append((campos, id_campo, mapa))

    def chaves(r):
        return {id_campo: mapa[tuple(r[c] for c in campos)]
                for campos, id_campo, mapa in mapas}

    def origem(r):
        return {c: r[c] for c in ORIGEM}

    fatos_dias = []
    for r in dias:
        d = data_iso(r['data_ocorrencia_proposta'], True)
        if not r['condutor_nome_proposto']:
            raise ValueError('Ausencia elegivel sem nome proposto.')
        fatos_dias.append(dict(chaves(r), **origem(r), data_ausencia=d,
            duracao=r['duracao_proposta'], justificativa=r['justificativa_registrada'],
            status_horas=r['status_horas'], intervalos_horarios=r['intervalos_horarios'],
            minutos_declarados=minuto(r['minutos_declarados']),
            minutos_intervalos_corridos=minuto(r['minutos_intervalos_corridos']),
            status_data=r['status_data'], status_escala=r['status_escala'],
            status_deduplicacao=r['status_deduplicacao'],
            data_original=r['data_original'], tipo_data=r['tipo_data']))
    # A granularidade diaria deve ser unica pela identidade nominal provisoria.
    pares = [(r['id_condutor'], r['data_ausencia']) for r in fatos_dias]
    if len(pares) != len(set(pares)):
        raise ValueError('Nome e data repetidos na base elegivel: revisar antes de publicar.')
    fatos_eventos = []
    for r in especiais:
        fatos_eventos.append(dict(chaves(r), **origem(r),
            data_inicio=data_iso(r['inicio_proposto']),
            data_fim_explicita=data_iso(r['fim_explicito_proposto']),
            natureza=r['natureza_evento'], status_evento=r['status_evento'],
            datas_pontuais=r['datas_pontuais_evento'], dias_mencionados=r['dias_mencionados_evento'],
            criterio_periodo=r['criterio_periodo'], base_origem=r['base_origem'],
            evento_candidato=int(r['status_evento'] in EVENTOS_CONTAVEIS)))
    tabelas['fato_ausencias'] = (CHAVES + ['data_ausencia', 'duracao', 'justificativa',
        'status_horas', 'intervalos_horarios', 'minutos_declarados', 'minutos_intervalos_corridos',
        'status_data', 'status_escala', 'status_deduplicacao'] + ORIGEM + ['data_original', 'tipo_data'], fatos_dias)
    tabelas['fato_eventos'] = (CHAVES + ['data_inicio', 'data_fim_explicita', 'natureza',
        'status_evento', 'datas_pontuais', 'dias_mencionados', 'criterio_periodo',
        'base_origem', 'evento_candidato'] + ORIGEM, fatos_eventos)
    # Calendario cobre 2026 e eventuais datas recuperadas fora do ano.
    anos = {2026} | {int(r['data_ausencia'][:4]) for r in fatos_dias} | {
        int(r['data_inicio'][:4]) for r in fatos_eventos if r['data_inicio']}
    inicio, fim = date(min(anos), 1, 1), date(max(anos), 12, 31)
    calendario = []
    for i in range((fim - inicio).days + 1):
        d = inicio + timedelta(days=i)
        calendario.append(dict(data=d.isoformat(), ano=d.year, mes_numero=d.month,
            mes=MESES[d.month-1], ano_mes=d.strftime('%Y-%m'), ano_mes_ordem=d.year*100+d.month))
    tabelas['dim_calendario'] = (['data','ano','mes_numero','mes','ano_mes','ano_mes_ordem'], calendario)
    # Auditoria agregada: pendencias diarias ja representadas nos eventos nao sao novos eventos.
    auditoria = Counter(('DIARIA', r['escopo_relatorio'], r['status_apuracao_proposta']) for r in diarios)
    auditoria.update(('EVENTOS', r['escopo_relatorio'], r['status_evento']) for r in eventos)
    tabelas['auditoria_apuracao'] = (['base','escopo','status','linhas'],
        [dict(base=b, escopo=e, status=s, linhas=n) for (b,e,s),n in sorted(auditoria.items())])
    return tabelas


def main():
    diarios = ler(PASTA / 'faltas_padronizadas.csv', COMUNS + DIARIOS)
    eventos = ler(PASTA / 'eventos_padronizados.csv', COMUNS + EVENTOS)
    tabelas = montar(diarios, eventos)
    DESTINO.mkdir(parents=True, exist_ok=True)
    print('MODELO ANALITICO PROVISORIO\n')
    for nome, (campos, linhas) in tabelas.items():
        with (DESTINO / f'{nome}.csv').open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=campos, delimiter=';')
            w.writeheader(); w.writerows(linhas)
        print(f'{nome:28} {len(linhas):5} linhas')
    dias = tabelas['fato_ausencias'][1]; especiais = tabelas['fato_eventos'][1]
    print('\nDURACOES DAS AUSENCIAS')
    for k,v in sorted(Counter(r['duracao'] for r in dias).items()):
        print(f'{k}: {v}')
    print('Eventos candidatos/representantes:', sum(r['evento_candidato'] for r in especiais))
    print('Registros de evento pendentes:', sum(not r['evento_candidato'] for r in especiais))
    print('\nDias e eventos nao somaveis. Identidade nominal e escala provisorias.')
    print('Eventos filtrados pela data de inicio; sem data ficam sem correspondencia no calendario.')
    print('Arquivos locais em dados/processados/modelo_bi; nao versionar dados.')


if __name__ == '__main__':
    main()
