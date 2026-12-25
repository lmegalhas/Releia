"""Um EPUB quebrado de propósito, para experimentar o Releia sem ter um arquivo à mão."""

import io
import zipfile

CAPA = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 450"><rect width="300" height="450" fill="#e9b949"/><circle cx="205" cy="190" r="74" fill="#d9512c"/><path d="M0 300 L95 205 L170 285 L215 240 L300 330 V450 H0Z" fill="#17352b"/><path d="M0 372 Q75 345 150 372 T300 372 V450 H0Z" fill="#f6f1e4"/><text x="24" y="52" font-family="Georgia,serif" font-size="31" font-weight="700" fill="#17352b">O farol</text><text x="24" y="88" font-family="Georgia,serif" font-size="31" font-weight="700" fill="#17352b">da ilha torta</text><text x="24" y="426" font-family="Georgia,serif" font-size="15" fill="#17352b">Livro de exemplo</text></svg>"""

CAPITULOS = [
    ("A chegada", "<p>O barco encostou na pedra às seis da manhã, e ninguém no cais fez menção de ajudar.</p><p>Marina desceu com a mala numa das mãos e a carta na outra. Sabia de cor o que estava escrito, mas gostava do peso do papel.</p><p>A ilha era menor do que parecia nos mapas & mais inclinada também.<br>Tudo ali pendia para o mar.</p>"),
    ("A casa do faroleiro", "<p>A chave girou na segunda tentativa. Dentro, o cheiro de sal era tão forte que ela precisou</p>\n<p>abrir todas as janelas antes de largar a mala no chão.</p><p>Sobre a mesa havia um caderno, um lampião e uma xícara ainda morna.</p>"),
    ("O caderno", '<p>As primeiras páginas eram só números: horas, marés, a direção do vento.</p><p>Na décima, a letra mudava. <a href="Cap1.xhtml#carta">A carta</a> que ela trouxera tinha sido escrita pela mesma mão.</p><p><img src="mapa.png" alt="Mapa da ilha"/></p>'),
    ("Noite de neblina", "<p>A luz do farol acendeu sozinha pouco depois das dez.</p><p>Marina subiu os cento e doze degraus contando em voz baixa, para não ouvir os outros passos.</p>"),
    ("Quem acende a luz", "<p>Lá em cima não havia ninguém, só o mecanismo girando com a calma de quem nunca parou e</p>\n<p>uma segunda xícara, também morna, esperando no parapeito.</p><p>Ela se sentou. Pela primeira vez em anos, não tinha pressa.</p>"),
    ("O barco das seis", '<p>Quando o barco voltou, Marina estava no cais.</p><p>Não fez menção de ajudar. Apenas sorriu para o rapaz que descia com uma carta na mão, e apontou <a href="cap2.xhtml">a casa</a>.</p>'),
]


def criar() -> bytes:
    saida = io.BytesIO()
    itens = "".join(f'<item id="c{n}" href="cap{n}.xhtml" media-type="application/xhtml+xml"/>'
                    for n in range(1, len(CAPITULOS) + 1))
    ordem = "".join(f'<itemref idref="c{n}"/>' for n in range(1, len(CAPITULOS) + 1))
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/epub+zip", zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/livro.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("OEBPS/livro.opf", f'<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>O farol da ilha torta</dc:title><dc:creator>Exemplo do Releia</dc:creator></metadata><manifest><item id="capa" href="capa.svg" media-type="image/svg+xml" properties="cover-image"/><item id="extra" href="epilogo.xhtml" media-type="application/xhtml+xml"/>{itens}</manifest><spine>{ordem}</spine></package>')
        z.writestr("OEBPS/capa.svg", CAPA)
        for n, (titulo, corpo) in enumerate(CAPITULOS, 1):
            z.writestr(f"OEBPS/cap{n}.xhtml", f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{titulo}</title></head><body><h1>{titulo}</h1>{corpo}</body></html>')
    return saida.getvalue()
