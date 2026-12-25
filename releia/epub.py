"""Abre e salva EPUBs sem tocar nos arquivos internos que não mudaram."""

import io
import posixpath
import zipfile
from urllib.parse import unquote, urlsplit

from lxml import etree

MIMETYPE = b"application/epub+zip"
MAX_DESCOMPACTADO = 500 * 1024 * 1024
MAX_ARQUIVOS = 20_000

NS = {
    "c": "urn:oasis:names:tc:opendocument:xmlns:container",
    "opf": "http://www.idpf.org/2007/opf",
    "dc": "http://purl.org/dc/elements/1.1/",
    "x": "http://www.w3.org/1999/xhtml",
    "ncx": "http://www.daisy.org/z3986/2005/ncx/",
    "ops": "http://www.idpf.org/2007/ops",
    "enc": "http://www.w3.org/2001/04/xmlenc#",
}
TIPO_XHTML = "application/xhtml+xml"
TIPO_NCX = "application/x-dtbncx+xml"
# Embaralhamento de fontes: comum e legítimo, não é DRM.
FONTES_EMBARALHADAS = {
    "http://www.idpf.org/2008/embedding",
    "http://ns.adobe.com/pdf/enc#RC",
}


class ErroEpub(Exception):
    """Problema que impede o conserto; a mensagem é mostrada ao usuário."""


def ler_xml(dados: bytes):
    """Leitura estrita, sem rede nem expansão de entidades."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    return etree.fromstring(dados, parser).getroottree()


def gravar_xml(arvore) -> bytes:
    return etree.tostring(arvore, encoding="utf-8", xml_declaration=True)


def resolver(base: str, href: str):
    """Converte um href em (caminho dentro do EPUB, fragmento).

    O caminho é None quando o endereço é externo ou inválido.
    """
    try:
        partes = urlsplit(href.strip())
    except ValueError:
        return None, ""
    if partes.scheme or partes.netloc:
        return None, ""
    fragmento = unquote(partes.fragment)
    if not partes.path:
        return base, fragmento
    caminho = posixpath.join(posixpath.dirname(base), unquote(partes.path))
    return posixpath.normpath(caminho).lstrip("/"), fragmento


class Epub:
    def __init__(self, dados: bytes):
        try:
            with zipfile.ZipFile(io.BytesIO(dados)) as z:
                infos = [i for i in z.infolist() if not i.is_dir()]
                if (
                    len(infos) > MAX_ARQUIVOS
                    or sum(i.file_size for i in infos) > MAX_DESCOMPACTADO
                ):
                    raise ErroEpub("O ebook é grande demais para ser aberto.")
                self.arquivos = {i.filename: z.read(i) for i in infos}
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError) as e:
            raise ErroEpub("O arquivo não é um EPUB válido ou está corrompido.") from e

        self.mimetype_ok = (
            bool(infos)
            and infos[0].filename == "mimetype"
            and infos[0].compress_type == zipfile.ZIP_STORED
            and self.arquivos["mimetype"] == MIMETYPE
        )
        self._recusar_drm()
        self.opf_caminho = self._achar_opf()
        try:
            self.opf = ler_xml(self.arquivos[self.opf_caminho])
        except etree.XMLSyntaxError as e:
            raise ErroEpub("O arquivo principal do ebook (OPF) está ilegível.") from e
        if self.manifesto is None or self.espinha is None:
            raise ErroEpub("O ebook não tem a lista de arquivos ou a ordem de leitura.")

    def _recusar_drm(self):
        if "META-INF/rights.xml" in self.arquivos:
            raise ErroEpub("Este ebook tem proteção DRM e não pode ser editado.")
        dados = self.arquivos.get("META-INF/encryption.xml")
        if dados is None:
            return
        try:
            metodos = ler_xml(dados).xpath("//enc:EncryptionMethod/@Algorithm", namespaces=NS)
        except etree.XMLSyntaxError as e:
            raise ErroEpub("Não foi possível verificar a proteção deste ebook.") from e
        if any(m not in FONTES_EMBARALHADAS for m in metodos):
            raise ErroEpub("Este ebook tem proteção DRM e não pode ser editado.")

    def _achar_opf(self) -> str:
        dados = self.arquivos.get("META-INF/container.xml")
        if dados:
            try:
                for c in ler_xml(dados).xpath("//c:rootfile/@full-path", namespaces=NS):
                    if c in self.arquivos:
                        return c
            except etree.XMLSyntaxError:
                pass
        raise ErroEpub("O ebook não indica onde está o seu conteúdo (container.xml).")

    @property
    def versao(self) -> int:
        return 3 if self.opf.getroot().get("version", "2.0").startswith("3") else 2

    @property
    def metadados(self):
        return self.opf.getroot().find("opf:metadata", NS)

    @property
    def manifesto(self):
        return self.opf.getroot().find("opf:manifest", NS)

    @property
    def espinha(self):
        return self.opf.getroot().find("opf:spine", NS)

    def itens(self):
        """Pares (elemento do manifesto, caminho no EPUB)."""
        for item in self.manifesto.findall("opf:item", NS):
            yield item, resolver(self.opf_caminho, item.get("href", ""))[0]

    def documentos(self) -> list[str]:
        return [
            c for i, c in self.itens()
            if i.get("media-type") == TIPO_XHTML and c in self.arquivos
        ]

    def ordem_de_leitura(self) -> list[str]:
        por_id = {i.get("id"): c for i, c in self.itens()}
        refs = self.espinha.findall("opf:itemref", NS)
        docs = set(self.documentos())
        return [por_id[r.get("idref")] for r in refs if por_id.get(r.get("idref")) in docs]

    def salvar(self) -> bytes:
        saida = io.BytesIO()
        with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
            # O padrão exige o mimetype primeiro e sem compressão.
            z.writestr("mimetype", MIMETYPE, zipfile.ZIP_STORED)
            for nome, dados in self.arquivos.items():
                if nome != "mimetype":
                    z.writestr(nome, dados)
        return saida.getvalue()
