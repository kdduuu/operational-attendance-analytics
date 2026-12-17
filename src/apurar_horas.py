"""Interpreta horarios de ausencia sem presumir jornada ou pausas."""
import csv
import re
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ENTRADA = RAIZ / 'dados' / 'processados' / 'faltas_escala.csv'
SAIDA = ENTRADA.with_name('faltas_horas.csv')
CAMPOS = ['status_horas', 'intervalos_horarios', 'minutos_declarados',
          'minutos_intervalos_corridos', 'criterio_horas']
HORA = r'\d{1,2}(?:H(?::?\d{1,2})?|:\d{2})?'
DOCUMENTO = re.compile(r'\b(?:COM|C/)\s*(?:DECL\w*|COMPROVANTE|ATESTADO)\b')


def minutos(texto):
    m = re.fullmatch(r'(\d{1,2})(?:H(?::?(\d{1,2}))?|:(\d{2}))?', texto)
    if not m:
        raise ValueError('FORMATO_HORA')
    h = int(m[1]); mn = int(m[2] or m[3] or 0)
    if h > 23 or mn > 59:
        raise ValueError('HORA_INVALIDA')
    return h * 60 + mn


def hhmm(n):
    return f'{n // 60:02d}:{n % 60:02d}'


def resultado(status, criterio, intervalos='', declarado='', corrido=''):
    return dict(status_horas=status, intervalos_horarios=intervalos,
                minutos_declarados=declarado, minutos_intervalos_corridos=corrido,
                criterio_horas=criterio)


def interpretar_horas(descricao):
    texto = ' '.join(descricao.upper().split())
    texto = re.sub(r'^FALTAL\b', 'FALTA', texto)
    doc = DOCUMENTO.search(texto)
    if doc:
        texto = texto[:doc.start()].rstrip(' -')
    texto = texto.rstrip(' [')
    if texto in {'MEIA FALTA', 'FALTA MEIO PERIODO'}:
        return resultado('MEIO_PERIODO_SEM_HORAS', 'JORNADA_NAO_INFORMADA')
    # Duracao explicitamente declarada, antes de retirar observacoes finais.
    m = re.fullmatch(r'FALTA\s+(?:DE\s+|HORAS\s*-\s*)?('+HORA+r')(?:\s+-\s+SEM COMPROVANTE)?', texto)
    if m and ('H' in m[1] or ':' in m[1]):
        try:
            total = minutos(m[1])
            if total <= 0:
                raise ValueError('DURACAO_ZERO')
            return resultado('DURACAO_DECLARADA', 'TEMPO_INFORMADO_NA_DESCRICAO', declarado=total)
        except ValueError:
            return resultado('REVISAR_HORARIO', 'DURACAO_INVALIDA')
    texto = re.split(r'\s+-\s+', texto, maxsplit=1)[0]
    if not texto.startswith('FALTA '):
        return resultado('REVISAR_HORARIO', 'PADRAO_NAO_RECONHECIDO')
    partes = re.split(r'\s+E\s+(?:DEPOIS\s+)?', texto[6:])
    intervalos = []
    try:
        for parte in partes:
            fechado = re.fullmatch(r'(?:DAS?\s+|A PARTIR\s+(?:(?:DA|DAS|DO|DOS|DE)\s+)?)('+HORA+r')\s+(?:AS|A|ATE(?:\s+AS)?)\s+('+HORA+r')', parte)
            inicio = re.fullmatch(r'A PARTIR\s+(?:(?:DA|DAS|DO|DOS|DE)\s+)?('+HORA+r')', parte)
            fim = re.fullmatch(r'ATE\s+(?:AS\s+)?('+HORA+r')', parte)
            if fechado:
                a,b = map(minutos, fechado.groups())
                if a >= b:
                    raise ValueError('INTERVALO_INVERTIDO_OU_VAZIO')
                intervalos.append((a,b))
            elif inicio:
                intervalos.append((minutos(inicio[1]), None))
            elif fim:
                intervalos.append((None, minutos(fim[1])))
            else:
                return resultado('REVISAR_HORARIO', 'PADRAO_NAO_RECONHECIDO')
        limites = '|'.join(f'{hhmm(a) if a is not None else "?"}-{hhmm(b) if b is not None else "?"}' for a,b in intervalos)
        # Validar sobreposicao inclusive entre intervalos abertos.
        ordenados = sorted((a if a is not None else -1, b if b is not None else 1441) for a,b in intervalos)
        if any(b > c for (_,b),(c,_) in zip(ordenados, ordenados[1:])):
            raise ValueError('INTERVALOS_SOBREPOSTOS')
        if any(a is None or b is None for a,b in intervalos):
            return resultado('DEPENDE_JORNADA', 'LIMITES_INCOMPLETOS_SEM_JORNADA', limites)
        return resultado('INTERVALO_CALCULADO', 'TEMPO_CORRIDO_SEM_DESCONTO_DE_PAUSAS', limites,
                         corrido=sum(b-a for a,b in intervalos))
    except ValueError as erro:
        return resultado('REVISAR_HORARIO', str(erro))


def apurar_registro(r):
    duracao = r['duracao_proposta']
    if duracao != 'PARCIAL':
        dados = resultado('NAO_APLICAVEL' if duracao == 'INTEGRAL' else 'DURACAO_NAO_INFORMADA',
                          'SEM_APURACAO_DE_HORAS_PARCIAIS')
    else:
        dados = interpretar_horas(r['descricao_normalizada'])
        if r['tipo_data'] != 'DATA_UNICA' and dados['status_horas'] in {'DURACAO_DECLARADA','INTERVALO_CALCULADO'}:
            # O horario pertence ao lancamento, nao necessariamente a cada dia.
            dados.update(status_horas='REVISAR_ATRIBUICAO_DIARIA', minutos_declarados='',
                         minutos_intervalos_corridos='', criterio_horas='MULTIPLAS_DATAS_SEM_ATRIBUICAO_DE_TEMPO')
    return dict(r, **dados)


def main():
    with ENTRADA.open(encoding='utf-8-sig', newline='') as f:
        leitor = csv.DictReader(f, delimiter=';')
        campos = list(leitor.fieldnames or [])
        faltam = {'duracao_proposta','descricao_normalizada','tipo_data','status_apuracao_proposta'} - set(campos)
        if faltam:
            raise ValueError(f'Colunas ausentes: {sorted(faltam)}')
        linhas = [apurar_registro(r) for r in leitor]
    with SAIDA.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=campos+CAMPOS, delimiter=';')
        w.writeheader(); w.writerows(linhas)
    elegiveis = [r for r in linhas if r['status_apuracao_proposta']=='ELEGIVEL_PROVISORIAMENTE' and r['duracao_proposta']=='PARCIAL']
    print('APURACAO PROVISORIA DE HORAS\n')
    print(f'Linhas preservadas: {len(linhas)}')
    print(f'Linhas parciais elegiveis: {len(elegiveis)}')
    for status, n in sorted(Counter(r['status_horas'] for r in elegiveis).items()):
        print(f'{status:40} {n:5}')
    for campo in ('minutos_declarados','minutos_intervalos_corridos'):
        total = sum(int(r[campo]) for r in elegiveis if r[campo] != '')
        print(f'{campo}: {total} min ({total//60}h {total%60:02d}min)')
    print(f'\nArquivo gerado: {SAIDA.name}')
    print('Tempos incompletos nao equivalem a zero. Intervalos corridos nao sao horas liquidas.')


if __name__ == '__main__':
    main()
