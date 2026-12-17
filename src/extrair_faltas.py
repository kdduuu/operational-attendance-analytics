import csv
import re
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from openpyxl import load_workbook

RAIZ_PROJETO = Path(__file__).resolve().parents[1]
ARQUIVO_ZIP = RAIZ_PROJETO / "dados" / "brutos" / "2026.zip"
ARQUIVO_SAIDA = RAIZ_PROJETO / "dados" / "processados" / "faltas_brutas.csv"

# FALTAL: erro de digitacao identificado na auditoria de abrangencia.
PADRAO_FALTA = re.compile(r"\b(?:faltas?|faltal)\b", re.IGNORECASE)


def extrair_registros(aba, arquivo):
    registros = []
    identificacao_a1 = aba["A1"].value
    identificacao_a2 = aba["A2"].value

    for linha, valores in enumerate(
        aba.iter_rows(min_row=3, min_col=2, max_col=10, values_only=True),
        start=3
    ):
        quinzenas = [
            (1, "C", *valores[0:4]),
            (2, "H", *valores[5:9])
        ]
        for quinzena, coluna, data, descricao, valor, observacao in quinzenas:
            if isinstance(descricao, str) and PADRAO_FALTA.search(descricao):
                registros.append({
                    "arquivo_origem": arquivo,
                    "aba_origem": aba.title,
                    "celula_origem": f"{coluna}{linha}",
                    "identificacao_a1": identificacao_a1,
                    "identificacao_a2": identificacao_a2,
                    "quinzena": quinzena,
                    "data_original": data,
                    "descricao_original": descricao,
                    "valor_original": valor,
                    "observacao_original": observacao
                })
    return registros


def main():
    registros = []
    total_abas = 0
    with ZipFile(ARQUIVO_ZIP, "r") as zip_file:
        planilhas = [
            item.filename for item in zip_file.infolist()
            if not item.is_dir()
            and item.filename.lower().endswith(".xlsx")
            and not Path(item.filename).name.startswith("~$")
        ]
        for arquivo in planilhas:
            with BytesIO(zip_file.read(arquivo)) as conteudo:
                workbook = load_workbook(conteudo, read_only=True)
                try:
                    for aba in workbook.worksheets:
                        total_abas += 1
                        registros.extend(extrair_registros(aba, arquivo))
                finally:
                    workbook.close()

    campos = [
        "arquivo_origem", "aba_origem", "celula_origem",
        "identificacao_a1", "identificacao_a2", "quinzena",
        "data_original", "descricao_original", "valor_original",
        "observacao_original"
    ]
    ARQUIVO_SAIDA.parent.mkdir(parents=True, exist_ok=True)
    with ARQUIVO_SAIDA.open("w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos, delimiter=";")
        escritor.writeheader()
        escritor.writerows(registros)

    print("EXTRACAO CONCLUIDA")
    print(f"Planilhas processadas: {len(planilhas)}")
    print(f"Abas processadas: {total_abas}")
    print(f"Registros extraidos: {len(registros)}")
    print(f"Arquivo gerado: {ARQUIVO_SAIDA.name}")


if __name__ == "__main__":
    main()
