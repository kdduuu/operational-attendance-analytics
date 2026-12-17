import pytest
from src.normalizar_datas import normalizar_registro


@pytest.mark.parametrize(
    "mes,texto,status,tipo,inicio,fim",
    [
        (1, "2026-01-15", "DATA_COMPATIVEL",
         "DATA_UNICA", "2026-01-15", ""),

        (1, "2025-01-15", "CORRECAO_CONTEXTUAL",
         "DATA_UNICA", "2026-01-15", ""),

        (2, "2026-01-27", "INTERPRETADO_FORA_COMPETENCIA",
         "DATA_UNICA", "2026-01-27", ""),

        (3, "24/03 e 25/06", "CORRECAO_CONTEXTUAL",
         "DATAS_PONTUAIS", "2026-03-24", "2026-03-25"),

        (6, "26/06 a 12/07", "INTERPRETADO_FORA_COMPETENCIA",
         "INTERVALO", "2026-06-26", "2026-07-12"),

        (1, "28/01/2025 à 30/01/2026", "CORRECAO_CONTEXTUAL",
         "INTERVALO", "2026-01-28", "2026-01-30"),

        (8, "23/07 - Indeterminado", "PARCIAL_SEM_TERMINO",
         "PERIODO_ABERTO", "2026-07-23", ""),

        (2, "31/02 a 31/02", "PENDENTE_DATA_INVALIDA",
         "", "", ""),

        (1, "", "DATA_AUSENTE", "", "", ""),
    ]
)
def test_normalizacao(mes, texto, status, tipo, inicio, fim):
    registro = {
        "arquivo_origem": f"2026/{mes:02d} - MES/teste.xlsx",
        "data_original": texto,
    }

    resultado = normalizar_registro(registro)

    assert resultado["status_data"] == status
    assert resultado["tipo_data"] == tipo
    assert resultado["data_1_proposta"] == inicio
    assert resultado["data_2_proposta"] == fim
    assert registro["data_original"] == texto


def test_lista_com_tres_datas():
    registro = {
        "arquivo_origem": "2026/03 - MARCO/teste.xlsx",
        "data_original": "16,17 e 18/03",
    }

    resultado = normalizar_registro(registro)

    assert resultado["tipo_data"] == "DATAS_PONTUAIS"
    assert resultado["datas_pontuais_propostas"] == (
        "2026-03-16|2026-03-17|2026-03-18"
    )