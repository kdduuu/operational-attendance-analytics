import re
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from openpyxl import load_workbook

RAIZ_PROJETO = Path(__file__).resolve().parents[1]
ARQUIVO_ZIP = RAIZ_PROJETO / "dados" / "brutos" / "2026.zip"

PADRAO_FALTA = re.compile(r"\bfaltas?\b", re.IGNORECASE)


def contar_faltas(aba):
    total = 0

    for valores in aba.iter_rows(
        min_row=3,
        min_col=2,
        max_col=8,
        values_only=True
    ):
        descricoes = (valores[1], valores[6])

        for descricao in descricoes:
            if isinstance(descricao, str):
                if PADRAO_FALTA.search(descricao):
                    total += 1

    return total


with ZipFile(ARQUIVO_ZIP, "r") as zip_file:
    arquivo = next(
        nome for nome in zip_file.namelist()
        if nome.endswith("VALE DIGITAL JANEIRO DE 2026 - KM.xlsx")
    )

    conteudo = BytesIO(zip_file.read(arquivo))

workbook = load_workbook(conteudo, read_only=True)

try:
    total_geral = 0

    print(f"Arquivo: {arquivo}")
    print(f"Quantidade de abas: {len(workbook.worksheets)}\n")

    for numero, aba in enumerate(workbook.worksheets, start=1):
        total = contar_faltas(aba)
        total_geral += total

        print(f"Aba {numero:02d}: {total} registros")

    print(f"\nTotal de registros candidatos: {total_geral}")

finally:
    workbook.close()