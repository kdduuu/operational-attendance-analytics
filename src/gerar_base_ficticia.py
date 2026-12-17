"""Cria Vales Digitais inteiramente fictícios, no mesmo formato de entrada."""
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from random import Random
from zipfile import ZipFile, ZIP_DEFLATED
from openpyxl import Workbook

DESTINO = Path(__file__).resolve().parents[1] / 'dados' / 'brutos' / '2026.zip'
MESES = ('JANEIRO', 'FEVEREIRO', 'MARÇO', 'ABRIL', 'MAIO', 'JUNHO',
         'JULHO', 'AGOSTO', 'SETEMBRO', 'OUTUBRO', 'NOVEMBRO', 'DEZEMBRO')
OPERACOES = ('KM', 'KM NORTE', 'ROTA LESTE', 'ROTA SUL', 'ROTA OESTE', 'RATEIRO', 'ESPORÁDICO', 'ESCRITÓRIO')


def gerar(destino=DESTINO):
    if destino.exists():
        raise FileExistsError(f'{destino} já existe. Não sobrescrever uma fonte existente.')
    destino.parent.mkdir(parents=True, exist_ok=True)
    rng = Random(20261217)
    with ZipFile(destino, 'w', compression=ZIP_DEFLATED) as z:
        for mes, nome_mes in enumerate(MESES, 1):
            for op_idx, operacao in enumerate(OPERACOES):
                wb = Workbook()
                wb.remove(wb.active)
                for i in range(12 if op_idx < 6 else 5):
                    condutor = f'CONDUTOR DEMO {op_idx * 12 + i + 1:03d}'
                    ws = wb.create_sheet(condutor)
                    ws['A1'] = ('EMPRESA A', 'EMPRESA B', 'EMPRESA C', 'MEI', '')[(op_idx+i)%5]
                    ws['A2'] = ''
                    ws.append(['', 'DATA', 'DESCRIÇÃO', 'VALOR', 'OBSERVAÇÃO', '', 'DATA', 'DESCRIÇÃO', 'VALOR', 'OBSERVAÇÃO'])
                    # Cabeçalhos em linha 3; dados começam na linha 4.
                    for quinzena, offset in ((1, 0), (2, 5)):
                        dia = rng.choice([2, 4, 6, 8, 10, 12] if quinzena == 1 else [16, 18, 20, 22, 24, 26])
                        d = date(2026, mes, dia)
                        if d.weekday() == 6: d += timedelta(days=1)
                        if rng.random() < .25: continue
                        tipo = rng.randrange(20)
                        desc = 'FALTA O DIA TODO'
                        dt = d
                        if tipo < 4: desc += ' COM ATESTADO'
                        elif tipo == 4: desc = 'FALTA MEIO PERÍODO'
                        elif tipo == 5: desc = 'FALTA DAS 08H ÀS 11H'
                        elif tipo == 6: desc = 'FALTA 2H'
                        elif tipo == 7: desc = 'FALTA'
                        elif tipo == 8: dt = f'{d.day:02d}/{mes:02d} a {d.day+2:02d}/{mes:02d}'
                        elif tipo == 9: dt = f'{d.day:02d} e {d.day+1:02d}/{mes:02d}'
                        elif tipo == 10: desc = 'FALTA O DIA TODO COM DECLARAÇÃO'
                        elif tipo == 11: desc = 'FALTA A PARTIR DAS 14H'
                        elif tipo == 12 and quinzena == 1 and i == 0: dt = f'02/{mes:02d} a 13/{mes:02d}'
                        elif tipo == 13 and mes == 1: dt = date(2025, mes, d.day)
                        elif tipo == 14: desc = 'FALTAL DAS 15H ATE AS 18'
                        elif tipo == 15: desc = 'FALTA COM ATESTADO - 45 DIAS'
                        elif tipo == 16: desc = 'ATESTADO DE 03/01 A 05/01' if mes == 1 else 'AFASTAMENTO'
                        elif tipo == 17: dt = f'{d.day:02d}/{mes:02d} - indeterminado'
                        ws.cell(4, 2+offset, dt); ws.cell(4, 3+offset, desc)
                        if tipo == 18:
                            ws.cell(5, 2+offset, dt); ws.cell(5, 3+offset, desc)
                    ws.cell(7, 2, date(2026,mes,1)); ws.cell(7,3,'ADIANTAMENTO')
                buffer = BytesIO(); wb.save(buffer); wb.close()
                z.writestr(f'2026/{mes:02d} - {nome_mes}/VALE DIGITAL {nome_mes} DE 2026 - {operacao}.xlsx', buffer.getvalue())
    print(f'Base fictícia criada: {destino}')


if __name__ == '__main__':
    gerar()
