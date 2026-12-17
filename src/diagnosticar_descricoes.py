import csv
import unicodedata
from pathlib import Path
from collections import Counter

RAIZ_PROJETO = Path(__file__).resolve().parents[1]

ARQUIVO = (
    RAIZ_PROJETO
    / "dados"
    / "processados"
    / "faltas_datas.csv"
)


def normalizar_texto(texto):
    texto = unicodedata.normalize("NFKD", texto)

    texto = "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(caractere)
    )

    return " ".join(texto.upper().split())


def main():
    descricoes = Counter()

    with ARQUIVO.open(
        "r", encoding="utf-8-sig", newline=""
    ) as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=";")

        for registro in leitor:
            descricao = normalizar_texto(
                registro["descricao_original"]
            )

            descricoes[descricao] += 1

    print("DIAGNOSTICO DAS DESCRICOES\n")

    for descricao, quantidade in descricoes.most_common(25):
        print(f"{quantidade:5} | {descricao}")

    print(f"\nDescricoes distintas: {len(descricoes)}")
    print(f"Total analisado: {sum(descricoes.values())}")


if __name__ == "__main__":
    main()