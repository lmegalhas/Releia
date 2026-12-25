"""Abre o programa pronto, exporta o livro de exemplo nos três formatos e confere se saiu arquivo."""

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid

URL = "http://127.0.0.1:8000"


def pedir(caminho, campos=None):
    corpo, cabecalhos = None, {}
    if campos:
        limite = uuid.uuid4().hex
        corpo = b""
        for nome, valor in campos.items():
            arquivo = '; filename="livro.epub"' if isinstance(valor, bytes) else ""
            corpo += f'--{limite}\r\nContent-Disposition: form-data; name="{nome}"{arquivo}\r\n\r\n'.encode()
            corpo += (valor if isinstance(valor, bytes) else valor.encode()) + b"\r\n"
        corpo += f"--{limite}--\r\n".encode()
        cabecalhos = {"Content-Type": f"multipart/form-data; boundary={limite}"}
    with urllib.request.urlopen(urllib.request.Request(URL + caminho, corpo, cabecalhos), timeout=60) as r:
        return r.read()


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
    programa = subprocess.Popen([sys.argv[1], "--sem-navegador"], env={**os.environ, "RELEIA_DADOS": pasta})
    try:
        for _ in range(60):
            try:
                assert json.loads(pedir("/api/estado"))["app"] == "releia"
                break
            except OSError:
                assert programa.poll() is None, "O programa fechou sozinho."
                time.sleep(1)
        else:
            raise SystemExit("O programa não abriu.")
        assert b"Releia" in pedir("/") and len(pedir("/web/fontes/literata.woff2")) > 10_000
        livro = pedir("/api/exemplo")
        assert json.loads(pedir("/api/consertar", {"arquivo": livro}))["paginas"]
        for formato, comeco in (("epub", b"PK"), ("docx", b"PK"), ("pdf", b"%PDF")):
            saida = pedir("/api/exportar", {"arquivo": livro, "formato": formato})
            assert saida.startswith(comeco), formato
            print(formato, len(saida), "bytes")
    finally:
        programa.terminate()
print("Tudo certo.")
