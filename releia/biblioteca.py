"""Os livros em edição, guardados no disco: uma pasta por livro.

    Releia/O farol da ilha torta/
        original.epub   o arquivo de que o livro partiu. É gravado uma vez e nunca muda
        fonte.docx      o Word ou o texto importado, quando houve um
        ficha.json      título, data e capa, para a lista da tela inicial
        edicao.json     tudo o que foi feito: edições, notas, versões, bíblia e chat
"""

import json
import os
import re
import threading
import uuid
from pathlib import Path

from send2trash import send2trash

from .dados import gravar_em

FICHA, EDICAO, ORIGINAL, FONTE = "ficha.json", "edicao.json", "original.epub", "fonte"
trava = threading.RLock()
_onde: dict[str, Path] = {}  # onde cada livro estava da última vez


class ErroBiblioteca(Exception):
    """Mensagem pronta para a pessoa ler."""


class Sumiu(ErroBiblioteca):
    """A pasta do livro não está mais na biblioteca."""


def pasta() -> Path:
    p = Path(os.getenv("RELEIA_LIVROS") or Path.home() / "Releia")
    p.mkdir(parents=True, exist_ok=True)
    return p


def _ficha(p: Path) -> dict | None:
    try:
        f = json.loads((p / FICHA).read_text("utf-8"))
        return f if isinstance(f, dict) and isinstance(f.get("id"), str) else None
    except (OSError, ValueError):
        return None


def _achar(id_: str) -> tuple[Path, dict] | None:
    # Quem dá nome à pasta é a pessoa: se ela renomear, o livro é achado pela ficha.
    for p in ([_onde[id_]] if id_ in _onde else []) + list(pasta().iterdir()):
        if p.parent == pasta() and p.is_dir() and (f := _ficha(p)) and f["id"] == id_:
            _onde[id_] = p
            return p, f
    return None


def _pegar(id_: str) -> tuple[Path, dict]:
    if not (achado := _achar(id_)):
        raise Sumiu("Não achei mais este livro no computador. A pasta dele pode ter sido movida ou apagada.")
    return achado


def _pasta_nova(titulo: str) -> Path:
    nome = " ".join(re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", titulo).split())[:80].strip(". ") or "Livro"
    if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", nome):  # nomes que o Windows não aceita
        nome = "Livro " + nome
    n = 1
    while True:
        p = pasta() / (nome if n == 1 else f"{nome} ({n})")
        try:
            p.mkdir()
            return p
        except FileExistsError:
            n += 1


def listar() -> list[dict]:
    with trava:
        fichas, vistos = [], set()
        for p in sorted((p for p in pasta().iterdir() if p.is_dir()), key=lambda p: (p not in _onde.values(), p.name)):
            if f := _ficha(p):
                if f["id"] in vistos:  # a pessoa copiou a pasta: a cópia passa a ser outro livro
                    f["id"] = uuid.uuid4().hex
                    gravar_em(p / FICHA, json.dumps(f, ensure_ascii=False).encode())
                vistos.add(f["id"])
                _onde[f["id"]] = p
                fichas.append(f)
    return sorted(({k: f.get(k) for k in ("id", "data", "titulo", "capa")} for f in fichas), key=lambda f: f["data"] or 0, reverse=True)


def guardar(ficha: dict, edicao: bytes, original: tuple[str, bytes] | None = None, fonte: tuple[str, bytes] | None = None):
    """Grava o que mudou. O livro novo traz também o original, que nunca é regravado."""
    with trava:
        achado = _achar(ficha["id"])
        if achado:
            p, antiga = achado
        elif original:
            p, antiga = _pasta_nova(ficha["titulo"]), {}
            antiga["original"] = original[0]
            gravar_em(p / ORIGINAL, original[1])
            if fonte:
                antiga["fonte"] = fonte[0]
                gravar_em(p / (FONTE + _final(fonte[0])), fonte[1])
        else:
            _pegar(ficha["id"])
        gravar_em(p / EDICAO, edicao)
        nova = {**antiga, **ficha}
        gravar_em(p / FICHA, json.dumps(nova, ensure_ascii=False).encode())


def _final(nome: str) -> str:
    s = Path(nome).suffix.lower()
    return s if re.fullmatch(r"\.[a-z0-9]{1,8}", s) else ""


def ler(id_: str) -> bytes:
    """JSON com os nomes dos arquivos e a edição."""
    with trava:
        p, ficha = _pegar(id_)
        try:
            edicao = (p / EDICAO).read_bytes()
            json.loads(edicao)
        except (OSError, ValueError) as e:
            raise ErroBiblioteca(f"O arquivo com as edições deste livro está estragado. O original continua inteiro em {p}.") from e
    nomes = json.dumps({"original": ficha.get("original") or ORIGINAL, "fonte": ficha.get("fonte")}, ensure_ascii=False).encode()
    return b'{"nomes":' + nomes + b',"edicao":' + edicao + b"}"


def arquivo(id_: str, qual: str) -> Path:
    p, ficha = _pegar(id_)
    a = p / (ORIGINAL if qual == "original" else FONTE + _final(ficha.get("fonte") or ""))
    if not a.is_file():
        raise ErroBiblioteca(f"Falta um arquivo deste livro: {a}")
    return a


def apagar(id_: str):
    """Vai para a Lixeira do sistema, de onde dá para trazer de volta."""
    with trava:
        if achado := _achar(id_):
            try:
                send2trash(achado[0])
            except OSError as e:
                raise ErroBiblioteca(f"Não deu para mandar o livro para a Lixeira. A pasta dele é {achado[0]}.") from e
