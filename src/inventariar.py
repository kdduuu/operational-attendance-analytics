from pathlib import Path
from zipfile import ZipFile

RAIZ_PROJETO = Path(__file__).resolve().parents[1]
ARQUIVO_ZIP = RAIZ_PROJETO / "dados" / "brutos" / "2026.zip"

with ZipFile(ARQUIVO_ZIP, "r") as zip_file:
    arquivos = [
        item.filename
        for item in zip_file.infolist()
        if not item.is_dir()
    ]

    planilhas = [
        arquivo
        for arquivo in arquivos
        if arquivo.lower().endswith(".xlsx")
        and not Path(arquivo).name.startswith("~$")
    ]

    print(f"Total de arquivos: {len(arquivos)}")
    print(f"Planilhas candidatas: {len(planilhas)}")
    print(f"Arquivos ignorados: {len(arquivos) - len(planilhas)}")