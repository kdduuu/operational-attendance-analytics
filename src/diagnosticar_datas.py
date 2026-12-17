import csv
from pathlib import Path
from datetime import datetime
from collections import Counter

RAIZ_PROJETO = Path(__file__).resolve().parents[1]
ARQUIVO = RAIZ_PROJETO / "dados" / "processados" / "faltas_brutas.csv"


def classificar_data(data_original, arquivo_origem):
    data_original = data_original.strip()

    if not data_original:
        return "DATA_AUSENTE"

    try:
        data = datetime.fromisoformat(data_original).date()
    except ValueError:
        return "FORMATO_NAO_INTERPRETADO"

    partes = arquivo_origem.split("/")
    ano_esperado = int(partes[0])
    mes_esperado = int(partes[1][:2])

    if data.year != ano_esperado:
        return "ANO_DIVERGENTE"

    if data.month != mes_esperado:
        return "MES_DIVERGENTE"

    return "DATA_COMPATIVEL"


def main():
    contagem = Counter()

    with ARQUIVO.open(
        "r", encoding="utf-8-sig", newline=""
    ) as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=";")

        for registro in leitor:
            categoria = classificar_data(
                registro["data_original"],
                registro["arquivo_origem"]
            )

            contagem[categoria] += 1

    total = sum(contagem.values())

    print("DIAGNOSTICO DAS DATAS\n")

    for categoria, quantidade in contagem.most_common():
        percentual = quantidade / total * 100

        print(f"{categoria:26} {quantidade:5} ({percentual:.2f}%)")

    print(f"\nTotal analisado: {total}")


if __name__ == "__main__":
    main()