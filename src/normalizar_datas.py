import csv
import re
from collections import Counter
from datetime import date, datetime

from src.diagnosticar_datas import ARQUIVO, classificar_data

SAIDA = ARQUIVO.parent / "faltas_datas.csv"
PADRAO_DATA = re.compile(r"(\d{1,2})(?:/(\d{1,2})(?:/(\d{2}|\d{4}))?/?)?")
PADRAO_INTERVALO = re.compile(r"\s+(?:a|à|até|ate)\s+", re.IGNORECASE)
PADRAO_LISTA = re.compile(r"\s*,\s*|\s+e\s+", re.IGNORECASE)

CAMPOS_NOVOS = [
    "diagnostico_original", "status_data", "tipo_data",
    "data_1_proposta", "data_2_proposta",
    "datas_pontuais_propostas", "criterio_data"
]


def interpretar_parte(texto):
    resultado = PADRAO_DATA.fullmatch(texto.strip())
    if not resultado:
        raise ValueError("FORMATO")

    dia, mes, ano = resultado.groups()
    if ano and len(ano) == 2:
        ano = "20" + ano

    return int(dia), int(mes) if mes else None, int(ano) if ano else None


def resultado(status, tipo="", datas=(), criterios=()):
    valores = [data.isoformat() for data in datas]
    return {
        "status_data": status,
        "tipo_data": tipo,
        "data_1_proposta": valores[0] if valores else "",
        "data_2_proposta": valores[-1] if len(valores) > 1 else "",
        "datas_pontuais_propostas": (
            "|".join(valores) if tipo == "DATAS_PONTUAIS" else ""
        ),
        "criterio_data": " | ".join(criterios),
    }


def interpretar_data_textual(texto, arquivo_origem):
    origem = arquivo_origem.split("/")
    ano_pasta = int(origem[0])
    mes_pasta = int(origem[1][:2])
    criterios = []

    texto_limpo = re.sub(r"/{2,}", "/", texto.strip())
    if texto_limpo != texto.strip():
        criterios.append("BARRA_DUPLICADA_REMOVIDA")

    aberto = re.fullmatch(r"(.+?)\s*-\s*indeterminado", texto_limpo, re.IGNORECASE)
    if aberto:
        tipo = "PERIODO_ABERTO"
        partes = [aberto.group(1)]
    elif PADRAO_INTERVALO.search(texto_limpo):
        tipo = "INTERVALO"
        partes = PADRAO_INTERVALO.split(texto_limpo)
        if len(partes) != 2:
            return resultado("PENDENTE_FORMATO")
    else:
        partes = PADRAO_LISTA.split(texto_limpo)
        tipo = "DATAS_PONTUAIS" if len(partes) > 1 else "DATA_UNICA"

    try:
        componentes = [interpretar_parte(parte) for parte in partes]
    except ValueError:
        return resultado("PENDENTE_FORMATO")

    meses_explicitos = {mes for _, mes, _ in componentes if mes is not None}
    anos_explicitos = {ano for _, _, ano in componentes if ano is not None}

    if len(meses_explicitos) > 1 and any(mes is None for _, mes, _ in componentes):
        return resultado("PENDENTE_MES")
    if len(anos_explicitos) > 1 and any(ano is None for _, _, ano in componentes):
        return resultado("PENDENTE_ANO")

    mes_referencia = next(iter(meses_explicitos)) if len(meses_explicitos) == 1 else mes_pasta
    ano_referencia = next(iter(anos_explicitos)) if len(anos_explicitos) == 1 else ano_pasta
    if any(mes is None for _, mes, _ in componentes):
        criterios.append("MES_INFERIDO_DO_TEXTO" if meses_explicitos else "MES_INFERIDO_DA_PASTA")
    if any(ano is None for _, _, ano in componentes):
        criterios.append("ANO_INFERIDO_DO_TEXTO" if anos_explicitos else "ANO_INFERIDO_DA_PASTA")

    componentes = [
        (dia, mes if mes is not None else mes_referencia, ano if ano is not None else ano_referencia)
        for dia, mes, ano in componentes
    ]
    # Nao transformar uma data inexistente em uma data valida por acidente.
    try:
        for dia, mes, ano in componentes:
            date(ano, mes, dia)
    except ValueError:
        return resultado("PENDENTE_DATA_INVALIDA", criterios=criterios)

    # Ano anterior em datas do mesmo mes da pasta: proposta contextual.
    anos = {ano for _, _, ano in componentes}
    if (all(mes == mes_pasta for _, mes, _ in componentes)
            and anos <= {ano_pasta - 1, ano_pasta} and ano_pasta - 1 in anos):
        componentes = [(dia, mes, ano_pasta) for dia, mes, _ in componentes]
        criterios.append("ANO_AJUSTADO_PELA_COMPETENCIA")

    # Dois dias consecutivos com meses diferentes: proposta, nao certeza.
    if tipo == "DATAS_PONTUAIS" and len(componentes) == 2:
        (dia1, mes1, ano1), (dia2, mes2, ano2) = componentes
        if (mes1 != mes2 and mes_pasta in (mes1, mes2)
                and abs(dia1 - dia2) == 1 and ano1 == ano2 == ano_pasta):
            componentes = [(dia1, mes_pasta, ano1), (dia2, mes_pasta, ano2)]
            criterios.append("MES_AJUSTADO_DIAS_CONSECUTIVOS")

    try:
        datas = [date(ano, mes, dia) for dia, mes, ano in componentes]
    except ValueError:
        return resultado("PENDENTE_DATA_INVALIDA", criterios=criterios)

    if tipo == "INTERVALO" and datas[1] < datas[0]:
        return resultado("PENDENTE_ORDEM", criterios=criterios)
    if tipo == "DATAS_PONTUAIS" and len(set(datas)) != len(datas):
        return resultado("PENDENTE_REPETICAO", criterios=criterios)

    if any(data.year != ano_pasta for data in datas):
        return resultado("PENDENTE_ANO", criterios=criterios)

    if tipo == "PERIODO_ABERTO":
        criterios.append("SOMENTE_INICIO_CONHECIDO")
        status = "PARCIAL_SEM_TERMINO"
    elif any("AJUSTADO" in criterio for criterio in criterios):
        status = "CORRECAO_CONTEXTUAL"
    elif any(data.month != mes_pasta for data in datas):
        # A competencia financeira pode ser diferente da data da ocorrencia.
        criterios.append("DATAS_MANTIDAS_FORA_DA_COMPETENCIA")
        status = "INTERPRETADO_FORA_COMPETENCIA"
    elif any("INFERIDO" in criterio for criterio in criterios):
        status = "DATA_INFERIDA"
    else:
        status = "DATA_EXPLICITA"

    return resultado(status, tipo, datas, criterios)


def normalizar_registro(registro):
    texto = registro["data_original"]
    origem = registro["arquivo_origem"]
    categoria = classificar_data(texto, origem)
    partes = origem.split("/")
    ano_pasta = int(partes[0])
    mes_pasta = int(partes[1][:2])

    if categoria == "FORMATO_NAO_INTERPRETADO":
        interpretacao = interpretar_data_textual(texto, origem)
    elif categoria == "DATA_AUSENTE":
        interpretacao = resultado("DATA_AUSENTE", criterios=("SEM_EVIDENCIA_DE_DATA",))
    else:
        data = datetime.fromisoformat(texto.strip()).date()
        if categoria == "DATA_COMPATIVEL":
            interpretacao = resultado("DATA_COMPATIVEL", "DATA_UNICA", (data,))
        elif categoria == "ANO_DIVERGENTE":
            # Padrao observado nos 107 registros de janeiro/2026.
            # Nao generalizar automaticamente para outros meses ou anos.
            if (ano_pasta, mes_pasta, data.year, data.month) == (2026, 1, 2025, 1):
                interpretacao = resultado(
                    "CORRECAO_CONTEXTUAL", "DATA_UNICA",
                    (data.replace(year=ano_pasta),),
                    ("ANO_2025_AJUSTADO_PARA_2026_PADRAO_JANEIRO",)
                )
            else:
                interpretacao = resultado("PENDENTE_ANO", criterios=("ANO_DIVERGENTE_SEM_REGRA",))
        elif categoria == "MES_DIVERGENTE":
            # O mes de lancamento pode ser diferente do mes da ausencia.
            interpretacao = resultado(
                "INTERPRETADO_FORA_COMPETENCIA", "DATA_UNICA", (data,),
                ("DATA_ORIGINAL_MANTIDA_FORA_DA_COMPETENCIA",)
            )
        else:
            raise ValueError(f"Categoria desconhecida: {categoria}")

    # Uma duracao na descricao nao equivale a dias de trabalho confirmados.
    # A expansao e a deduplicacao serao tratadas em etapas posteriores.
    descricao = registro.get("descricao_original", "") or ""
    if re.search(r"\b45\s+dias\b", descricao, re.IGNORECASE):
        criterios = interpretacao["criterio_data"]
        interpretacao["criterio_data"] = " | ".join(filter(None, (
            criterios, "DURACAO_45_DIAS_NA_DESCRICAO_REVISAR_CONSOLIDACAO"
        )))

    interpretacao["diagnostico_original"] = categoria
    return interpretacao


def main():
    registros = []
    contagem = Counter()
    tipos = Counter()

    with ARQUIVO.open("r", encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=";")
        campos = list(leitor.fieldnames)

        for registro in leitor:
            interpretacao = normalizar_registro(registro)
            contagem[interpretacao["status_data"]] += 1
            if interpretacao["tipo_data"]:
                tipos[interpretacao["tipo_data"]] += 1
            registro.update(interpretacao)
            registros.append(registro)

    with SAIDA.open("w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos + CAMPOS_NOVOS, delimiter=";")
        escritor.writeheader()
        escritor.writerows(registros)

    print("NORMALIZACAO GERAL DAS DATAS\n")
    for status, quantidade in contagem.most_common():
        print(f"{status:38} {quantidade:5}")

    print("\nTIPOS DE DATA INTERPRETADOS")
    for tipo, quantidade in tipos.most_common():
        print(f"{tipo:38} {quantidade:5}")

    print(f"\nRegistros com data proposta: {sum(bool(r['data_1_proposta']) for r in registros)}")
    print(f"Registros sem data proposta: {sum(not r['data_1_proposta'] for r in registros)}")
    print(f"Total de registros preservados: {len(registros)}")
    print(f"Arquivo gerado: {SAIDA.name}")


if __name__ == "__main__":
    main()
