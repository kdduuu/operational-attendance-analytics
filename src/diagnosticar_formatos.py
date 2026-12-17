import csv
import re
from collections import Counter

from src.diagnosticar_datas import ARQUIVO, classificar_data


def identificar_formato(data):
    data = data.strip().lower()

    palavras_permitidas = {
        "a", "ate", "até", "e", "de", "indeterminado"
    }

    formato = re.sub(
        r"[^\W\d_]+",
        lambda m: (
            m.group()
            if m.group() in palavras_permitidas
            else "TEXTO"
        ),
        data
    )

    formato = re.sub(r"\d", "D", formato)
    formato = re.sub(r"\s+", " ", formato)

    return formato


def main():
    formatos = Counter()

    with ARQUIVO.open(
        "r", encoding="utf-8-sig", newline=""
    ) as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=";")

        for registro in leitor:
            data = registro["data_original"]

            categoria = classificar_data(
                data,
                registro["arquivo_origem"]
            )

            if categoria == "FORMATO_NAO_INTERPRETADO":
                formato = identificar_formato(data)
                formatos[formato] += 1

    print("DIAGNOSTICO DOS FORMATOS\n")

    for formato, quantidade in formatos.most_common():
        print(f"{quantidade:4} | {formato}")

    print(f"\nFormatos distintos: {len(formatos)}")
    print(f"Total analisado: {sum(formatos.values())}")


if __name__ == "__main__":
    main()