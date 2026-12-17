from openpyxl import Workbook
from src.extrair_faltas import extrair_registros


def test_extracao_duas_quinzenas():
    workbook = Workbook()
    aba = workbook.active

    aba["B3"] = "05/01/2026"
    aba["C3"] = "FALTA O DIA TODO"

    aba["G3"] = "20/01/2026"
    aba["H3"] = "Falta meio período"

    registros = extrair_registros(aba, "teste.xlsx")

    assert len(registros) == 2
    assert registros[0]["quinzena"] == 1
    assert registros[1]["quinzena"] == 2

    workbook.close()


def test_ignorar_outros_lancamentos():
    workbook = Workbook()
    aba = workbook.active

    aba["C3"] = "ADIANTAMENTO"
    aba["C4"] = "EMPRESTIMO"
    aba["H3"] = "BONIFICACAO"

    registros = extrair_registros(aba, "teste.xlsx")

    assert len(registros) == 0

    workbook.close()


def test_preservar_dados_originais():
    workbook = Workbook()
    aba = workbook.active
    aba.title = "CONDUTOR TESTE"

    aba["A1"] = "EMPRESA A"
    aba["B3"] = "23/02 a 27/02"
    aba["C3"] = "FALTA O DIA TODO"

    registros = extrair_registros(aba, "teste.xlsx")
    registro = registros[0]

    assert registro["arquivo_origem"] == "teste.xlsx"
    assert registro["aba_origem"] == "CONDUTOR TESTE"
    assert registro["celula_origem"] == "C3"
    assert registro["data_original"] == "23/02 a 27/02"
    assert registro["identificacao_a1"] == "EMPRESA A"

    workbook.close()