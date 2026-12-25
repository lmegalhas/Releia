# Gera o programa de dois cliques: pyinstaller empacotar/releia.spec
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

raiz = SPECPATH + "/.."
dados = [(f"{raiz}/releia/web", "releia/web"), (f"{raiz}/releia/exportar/fontes", "releia/exportar/fontes"),
         (f"{raiz}/releia/exemplo.png", "releia")]
for pacote in ("pyphen", "reportlab"):
    dados += collect_data_files(pacote)
# O python-docx acha os modelos por "docx/parts/../templates": a pasta parts precisa existir de verdade.
dados += collect_data_files("docx", include_py_files=True)

a = Analysis([f"{raiz}/empacotar/abrir.py"], pathex=[raiz], datas=dados,
             hiddenimports=collect_submodules("releia") + collect_submodules("uvicorn"),
             excludes=["tkinter", "pytest", "epubcheck", "pypdf"])
exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, name="Releia", console=True, upx=False)
