import csv
import re
from collections import Counter

from src.diagnosticar_descricoes import ARQUIVO, normalizar_texto

SAIDA = ARQUIVO.parent / "faltas_classificadas.csv"

CAMPOS_NOVOS = [
    "descricao_normalizada",
    "duracao_proposta",
    "justificativa_registrada",
    "dias_mencionados",
    "status_descricao",
    "criterio_descricao",
]

HORARIO = r"\d{1,2}(?:H(?::?\d{1,2})?|:\d{2})"
PADRAO_INTEGRAL = re.compile(r"\b(?:O )?DIA (?:TODO|TOO)\b|\bDIA INTEIRO\b")
PADRAO_PARCIAL = re.compile(
    rf"\b(?:MEIO PERIODO|MEIA FALTA)\b|"
    rf"\bA PARTIR\s+(?:(?:DA|DAS|DO|DOS|DE)\s+)?{HORARIO}\b|"
    rf"\bATE\s+(?:(?:AS|A)\s+)?{HORARIO}\b|"
    rf"\b(?:DAS?|DOS?)\s+{HORARIO}\s+(?:AS|A|ATE(?:\s+AS)?)\s+{HORARIO}\b|"
    rf"\bFALTAS?\s+(?:DE\s+|HORAS\s*-?\s*)?{HORARIO}\b"
)
PADRAO_DIAS = re.compile(r"\b(\d+)\s+DIAS?\b")
PADRAO_DOCUMENTO = re.compile(r"\b(?:COM\s+|C/\s*|SEM\s+)?(?:DECLARACAO|COMPROVANTE)\b")


def classificar_descricao(descricao):
    texto = normalizar_texto(descricao)
    criterios = []
    pendencias = []

    # O horario do comprovante nao e necessariamente o horario da falta.
    documento = PADRAO_DOCUMENTO.search(texto)
    trecho_duracao = texto[:documento.start()] if documento else texto
    integral = bool(PADRAO_INTEGRAL.search(trecho_duracao))
    parcial = bool(PADRAO_PARCIAL.search(trecho_duracao))
    # Caso observado: falta parcial com erro de digitacao e hora final sem H.
    if texto == "FALTAL DAS 15H ATE AS 18":
        parcial = True
        criterios.append("CORRECAO_TEXTUAL_FALTAL_HORARIO_FINAL")

    if integral and not parcial:
        duracao = "INTEGRAL"
        if "DIA TOO" in trecho_duracao:
            criterios.append("CORRECAO_TEXTUAL_DIA_TODO")
    elif parcial and not integral:
        duracao = "PARCIAL"
    else:
        duracao = "NAO_INFORMADA"
        pendencias.append("DURACAO_AMBIGUA" if integral else "DURACAO_NAO_INFORMADA")
    criterios.append(f"DURACAO_{duracao}")

    justificativas = []
    if re.search(r"\b(?:COM|C/)\s*ATESTADO\b", texto):
        justificativas.append("ATESTADO")
    if re.search(r"\b(?:COM\s+|C/\s*)DECLARACAO\b", texto):
        justificativas.append("DECLARACAO")
    if re.search(r"\b(?:COM\s+|C/\s*)COMPROVANTE\b", texto):
        justificativas.append("COMPROVANTE")
    if re.search(r"\bSEM\s+COMPROVANTE\b", texto):
        justificativas.append("SEM_COMPROVANTE")
    if re.search(r"\bLICENCA\s+PATERNIDADE\b", texto):
        justificativas.append("LICENCA_PATERNIDADE")
    if re.search(r"\bOBITO\b", texto):
        justificativas.append("OBITO_MENCIONADO")
        pendencias.append("REVISAR_EVENTO_ESPECIAL")
    if re.search(r"\b(?:ABONAD[AO]S?|ABONO|ABONAR)\b", texto):
        justificativas.append("ABONO_MENCIONADO")
        pendencias.append("REVISAR_ABONO")
    if re.search(r"\bSEM\s+ATESTADO\b", texto):
        justificativas.append("SEM_ATESTADO")
    if len(justificativas) > 1:
        pendencias.append("JUSTIFICATIVA_MULTIPLA")
    justificativa = "|".join(justificativas) or "NAO_INFORMADA"

    dias = PADRAO_DIAS.findall(texto)
    if dias:
        pendencias.append("REVISAR_PERIODO_MENCIONADO")
    if re.search(r"\b(?:DESLIGAMENTO|DEMITID[AO]|RESCISAO|AFASTAMENTO|LICENCA|INTERNAD[AO])\b", texto):
        pendencias.append("REVISAR_EVENTO_ESPECIAL")
    if re.search(r"\b(?:ESTORNO|DEVOLUCAO|REEMBOLSO|CANCELAD[AO]S?|DESCONTO|AJUSTE|CORRECAO)\b|\b(?:SEM|NAO HOUVE)\s+FALTAS?\b", texto):
        pendencias.append("REVISAR_NATUREZA_LANCAMENTO")
    if "ATESTADO" in texto and justificativa == "NAO_INFORMADA":
        pendencias.append("REVISAR_ATESTADO_MENCIONADO")

    return {
        "descricao_normalizada": texto,
        "duracao_proposta": duracao,
        "justificativa_registrada": justificativa,
        "dias_mencionados": "|".join(dias),
        "status_descricao": "REVISAR" if pendencias else "CLASSIFICADO_PROVISORIAMENTE",
        "criterio_descricao": "|".join(dict.fromkeys(criterios + pendencias)),
    }


def main():
    registros = []
    duracoes = Counter()
    justificativas = Counter()
    status = Counter()

    with ARQUIVO.open("r", encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=";")
        campos = list(leitor.fieldnames)
        for registro in leitor:
            classificacao = classificar_descricao(registro["descricao_original"])
            registro.update(classificacao)
            registros.append(registro)
            duracoes[classificacao["duracao_proposta"]] += 1
            justificativas[classificacao["justificativa_registrada"]] += 1
            status[classificacao["status_descricao"]] += 1

    with SAIDA.open("w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos + CAMPOS_NOVOS, delimiter=";")
        escritor.writeheader()
        escritor.writerows(registros)

    for titulo, contagem in [
        ("DURACAO PROPOSTA", duracoes),
        ("JUSTIFICATIVA REGISTRADA", justificativas),
        ("STATUS DA CLASSIFICACAO", status),
    ]:
        print(f"\n{titulo}")
        for categoria, quantidade in contagem.most_common():
            print(f"{categoria:40} {quantidade:5}")

    print(f"\nTotal de registros preservados: {len(registros)}")
    print(f"Arquivo gerado: {SAIDA.name}")


if __name__ == "__main__":
    main()
