import csv
import re
from collections import Counter
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook
from src.extrair_faltas import ARQUIVO_ZIP, PADRAO_FALTA
from src.diagnosticar_descricoes import normalizar_texto

SAIDA = ARQUIVO_ZIP.parent.parent / 'processados' / 'candidatos_adicionais.csv'
PADRAO_ADICIONAL = re.compile(
    r'\b(?:FALT\w*|AUSEN\w*|ATESTAD\w*|AFASTAD\w*|'
    r'AFASTAMENTO\w*|LICENCA\w*|INTERNAD\w*|INTERNACAO|'
    r'OBITO|ABON\w*|DECLARACAO|NAO (?:COMPARECEU|TRABALHOU|VEIO))\b'
)
CAMPOS = [
    'arquivo_origem', 'aba_origem', 'celula_origem', 'quinzena',
    'data_original', 'descricao_original', 'descricao_normalizada',
    'termo_identificado', 'identificacao_a1', 'identificacao_a2',
    'valor_original', 'observacao_original', 'tratamento_proposto',
]


def identificar_candidato(descricao):
    if not isinstance(descricao, str) or PADRAO_FALTA.search(descricao):
        return None
    texto = normalizar_texto(descricao)
    resultado = PADRAO_ADICIONAL.search(texto)
    return (texto, resultado.group()) if resultado else None


SEM_NOVA_AUSENCIA = {
    'RETORNO DO ATESTADO',
    'DESCONTAR VR + VT DO PERIODO AFASTADO EM FEVEREIRO',
    'VEIO A OBITO - RESCISAO',
    'ATESTADO APOS EXPEDIENTE (TRABALHOU NORMAL)',
}


def propor_tratamento(texto):
    # Proposta: nao contar como falta nova; preservar evidencia para auditoria.
    if texto in SEM_NOVA_AUSENCIA:
        return 'SEM_EVIDENCIA_NOVA_AUSENCIA'
    if re.search(r'\b(?:ATESTAD\w*|AFASTAD\w*|AFASTAMENTO\w*|LICENCA\w*|INTERNAD\w*|INTERNACAO|OBITO)\b', texto):
        return 'REVISAR_EVENTO_ESPECIAL'
    return 'REVISAR_NAO_CLASSIFICADO'


def main():
    registros = []
    descricoes = Counter()
    termos = Counter()
    tratamentos = Counter()
    with ZipFile(ARQUIVO_ZIP, 'r') as zip_file:
        planilhas = [
            item for item in zip_file.infolist()
            if not item.is_dir()
            and item.filename.lower().endswith('.xlsx')
            and not Path(item.filename).name.startswith('~$')
        ]
        for item in planilhas:
            with BytesIO(zip_file.read(item)) as conteudo:
                workbook = load_workbook(conteudo, read_only=True)
                try:
                    for aba in workbook.worksheets:
                        identificacao_a1 = aba['A1'].value
                        identificacao_a2 = aba['A2'].value
                        for linha, valores in enumerate(aba.iter_rows(
                            min_row=3, min_col=2, max_col=10, values_only=True
                        ), start=3):
                            for quinzena, coluna, data, descricao, valor, observacao in (
                                (1, 'C', *valores[0:4]),
                                (2, 'H', *valores[5:9]),
                            ):
                                resultado = identificar_candidato(descricao)
                                if resultado is None:
                                    continue
                                texto, termo = resultado
                                tratamento = propor_tratamento(texto)
                                tratamentos[tratamento] += 1
                                registros.append({
                                    'arquivo_origem': item.filename,
                                    'aba_origem': aba.title,
                                    'celula_origem': f'{coluna}{linha}',
                                    'quinzena': quinzena,
                                    'data_original': data,
                                    'descricao_original': descricao,
                                    'descricao_normalizada': texto,
                                    'termo_identificado': termo,
                                    'identificacao_a1': identificacao_a1,
                                    'identificacao_a2': identificacao_a2,
                                    'valor_original': valor,
                                    'observacao_original': observacao,
                                    'tratamento_proposto': tratamento,
                                })
                                descricoes[texto] += 1
                                termos[termo] += 1
                finally:
                    workbook.close()

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    with SAIDA.open('w', encoding='utf-8-sig', newline='') as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=CAMPOS, delimiter=';')
        escritor.writeheader()
        escritor.writerows(registros)

    print('DIAGNOSTICO DE ABRANGENCIA\n')
    print(f'Planilhas analisadas: {len(planilhas)}')
    print(f'Candidatos adicionais: {len(registros)}')
    print(f'Descricoes distintas: {len(descricoes)}')
    print(f'Arquivo gerado: {SAIDA.name}')
    print('\nTRATAMENTO PROPOSTO')
    for categoria, quantidade in tratamentos.most_common():
        print(f'{categoria}: {quantidade}')
    print('Candidatos preservados; nenhum evento especial contabilizado automaticamente.')


if __name__ == '__main__':
    main()
