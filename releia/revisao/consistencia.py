"""Consistência: a bíblia do livro (nomes, siglas, datas) e a padronização da escrita."""

import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date

from .base import Camada, lugar, nota

TRATAMENTO = set("Senhor Senhora Sr Sra Srta Dr Dra Dona Doutor Doutora Seu Padre Dom Capítulo Parte Sim Não Mas Eu Ele Ela Você".split())
NOME = r"[A-ZÀ-Ý][a-zà-ÿ’']+(?:-[A-ZÀ-Ý][a-zà-ÿ]+)*"
R_NOME = re.compile(rf"(?<=[\wà-ÿ,;:] )({NOME}(?: (?:d[aeo]s? )?{NOME})*)")
R_SIGLA = re.compile(r"(?<![\w.])([A-Z]{2,6})(?![\w.])")
R_SIGNIFICADO = re.compile(r"((?:[A-ZÀ-Ý][\w-]+|d[aeo]s?|e|para)(?: (?:[A-ZÀ-Ý][\w-]+|d[aeo]s?|e|para)){1,8}) \(([A-Z]{2,6})\)")
ROMANO = re.compile(r"[IVXLCDM]+")
MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
DIAS = "segunda terça quarta quinta sexta sábado domingo".split()
R_DATA = re.compile(rf"(?:({'|'.join(DIAS)})(?:-feira)?, (?:dia )?)?(\d{{1,2}})º? de ({'|'.join(MESES)})(?: de (\d{{4}}))?"
                    r"|(?<![\d.,])(1[0-9]\d\d|20\d\d)(?![\d.,]\d|\d| (?:pessoas|metros|reais|quilômetros|páginas|anos|homens))"
                    r"|(?<!\w)século [IVXL]+", re.I)
ENCLISE = re.compile(r"-(?:me|te|se|lhes?|nos|vos|[oa]s?|l[oa]s?|n[oa]s?)$")


def vezes(n):
    return f"{n} vez" if n == 1 else f"{n} vezes"


def sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))


def nomes(livro):
    """{nome: [lugares]}. O nome precisa aparecer no meio de alguma frase, para não confundir com início de frase."""
    vistos = Counter()
    comuns = set()
    for _, _, texto in livro.textos():
        comuns.update(re.findall(r"(?<![\w-])[a-zà-ÿ]{3,}(?![\w-])", texto))
        for m in R_NOME.finditer(texto):
            partes = m[1].split(" ")
            while partes and (partes[0] in TRATAMENTO or not partes[0][0].isupper()):
                partes.pop(0)
            if partes:
                vistos[" ".join(partes)] += 1
    vistos = {n: v for n, v in vistos.items() if n.lower() not in comuns}
    if not vistos:
        return {}
    padrao = re.compile(rf"(?<!\w)({'|'.join(map(re.escape, sorted(vistos, key=len, reverse=True)))})(?!\w)")
    lugares = defaultdict(list)
    for p, n, texto in livro.textos():
        for m in padrao.finditer(texto):
            lugares[m[1]].append(lugar(p, n, m.start(), m[1]))
    return dict(lugares)


def _uma_letra(a, b):
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] or a[i:] == b[i + 1:] or a[i + 1:] == b[i:]


def _nomes_diferentes(livro):
    achados = nomes(livro)
    usados = set()
    for nome in sorted(achados, key=lambda n: len(achados[n])):
        if livro.conhece(nome) or len(nome) < 4 or nome in usados:
            continue
        for outro in sorted(achados, key=lambda n: -len(achados[n])):
            if outro == nome or len(achados[outro]) < len(achados[nome]) or " " in nome and " " not in outro:
                continue
            so_acento = sem_acento(nome).lower() == sem_acento(outro).lower()
            # Uma letra de diferença só conta contra um nome bem mais usado. Plural e gênero não são erro.
            letra = (len(nome) >= 5 and len(achados[nome]) <= 2 and len(achados[outro]) >= 4 and nome[0] == outro[0]
                     and _uma_letra(nome, outro) and nome.rstrip("s") != outro.rstrip("s") and nome[:-1] != outro[:-1])
            if so_acento or letra:
                usados.add(nome)
                usados.add(outro)
                base = achados[outro][0]
                for x in achados[nome]:
                    yield nota("consistencia", "Nome com duas grafias", x["pagina"], x["bloco"], x["inicio"], nome,
                               f"Nos outros lugares está “{outro}” ({vezes(len(achados[outro]))}). É a mesma pessoa ou lugar?",
                               outro, outros=[base])
                break


def _hifens(livro):
    """E-mail e email, guarda-roupa e guardaroupa: a mesma palavra escrita de dois jeitos."""
    formas = defaultdict(lambda: defaultdict(list))
    for p, n, texto in livro.textos():
        for m in re.finditer(r"[^\W\d_]+(?:-[^\W\d_]+)*", texto):
            if len(m[0]) >= 5 and not ENCLISE.search(m[0]):
                formas[m[0].replace("-", "").lower()][m[0].lower()].append(lugar(p, n, m.start(), m[0]))
    for grupo in formas.values():
        if len(grupo) > 1:
            certa, *outras = sorted(grupo, key=lambda f: -len(grupo[f]))
            for forma in outras:
                for x in grupo[forma]:
                    if not livro.conhece(forma):
                        yield nota("consistencia", "Palavra com duas grafias", x["pagina"], x["bloco"], x["inicio"], x["trecho"],
                                   f"Em outros lugares está “{certa}” ({vezes(len(grupo[certa]))}). Escolha uma forma só.",
                                   outros=[grupo[certa][0]])


def siglas(livro):
    """{sigla: (lugares, {significado: lugar})}"""
    usos, significados = defaultdict(list), defaultdict(dict)
    for p, n, texto in livro.textos():
        if texto.isupper():
            continue
        for m in R_SIGNIFICADO.finditer(texto):
            significados[m[2]].setdefault(m[1], lugar(p, n, m.start(), m[0]))
        for m in R_SIGLA.finditer(texto):
            if not ROMANO.fullmatch(m[1]):
                usos[m[1]].append(lugar(p, n, m.start(), m[1]))
    return {s: (usos[s], significados.get(s, {})) for s in usos}


def _siglas(livro):
    for sigla, (_, significados) in siglas(livro).items():
        primeiros = {}
        for texto, x in significados.items():
            primeiros.setdefault(sem_acento(texto).casefold(), (texto, x))
        if len(primeiros) > 1 and not livro.conhece(sigla):
            (a, base), (b, x), *_ = primeiros.values()
            yield nota("consistencia", "Sigla com dois significados", x["pagina"], x["bloco"], x["inicio"], x["trecho"],
                       f"Antes, {sigla} era “{a}”. Aqui é “{b}”.", chave=sigla, outros=[base])


def datas(livro):
    for p, n, texto in livro.textos():
        for m in R_DATA.finditer(texto):
            yield p, n, m


def _dias_da_semana(livro):
    for p, n, m in datas(livro):
        if m[1] and m[4]:
            try:
                certo = DIAS[date(int(m[4]), MESES.index(m[3].lower()) + 1, int(m[2])).weekday()]
            except ValueError:
                yield nota("consistencia", "Data impossível", p, n, m.start(), m[0], "Esta data não existe no calendário.")
                continue
            if certo != m[1].lower():
                yield nota("consistencia", "Dia da semana", p, n, m.start(), m[0],
                           f"{m[2]} de {m[3]} de {m[4]} caiu em {'um ' + certo if certo in ('sábado', 'domingo') else 'uma ' + certo + '-feira'}.")


# (categoria, [(nome da forma, padrão)])
PADROES = [
    ("Aspas", [("aspas curvas “ ”", re.compile("[“”]")), ("aspas retas \" \"", re.compile('"')), ("aspas angulares « »", re.compile("[«»]"))]),
    ("Travessão nas falas", [("travessão —", re.compile("^—")), ("meia-risca –", re.compile("^–")), ("hífen -", re.compile("^-(?=\\s?\\w)"))]),
    ("Reticências", [("o sinal único …", re.compile("…")), ("três pontos ...", re.compile(r"\.\.\."))]),
]
TITULOS = [("número por extenso", re.compile(r"cap[ií]tulo (?:um|dois|três|quatro|cinco|seis|sete|oito|nove|dez|onze|doze|[a-zà-ÿ]+)\b", re.I)),
           ("algarismo", re.compile(r"cap[ií]tulo \d+", re.I)), ("número romano", re.compile(r"cap[ií]tulo [IVXLC]+\b"))]


def _padronizacao(livro):
    for categoria, formas in PADROES:
        lugares = {nome: [] for nome, _ in formas}
        for p, n, texto in livro.textos():
            for nome, padrao in formas:
                lugares[nome].extend(lugar(p, n, m.start(), m[0]) for m in padrao.finditer(texto))
        yield from _minoria("Padronização", categoria, lugares)
    lugares = {nome: [] for nome, _ in TITULOS}
    for p, pagina in enumerate(livro.paginas):
        for n, b in enumerate(pagina["blocos"]):
            if b["tipo"] == "titulo":
                for nome, padrao in reversed(TITULOS):
                    if m := padrao.match(b["texto"]):
                        lugares[nome].append(lugar(p, n, 0, m[0]))
                        break
    yield from _minoria("Padronização", "Numeração dos capítulos", lugares)


def _minoria(categoria, assunto, lugares):
    """Um aviso por forma que destoa, apontando todos os lugares de uma vez."""
    usadas = sorted((k for k in lugares if lugares[k]), key=lambda k: -len(lugares[k]))
    for nome in usadas[1:]:
        a, *resto = lugares[nome]
        yield nota("consistencia", categoria, a["pagina"], a["bloco"], a["inicio"], a["trecho"],
                   f"{assunto}: o livro costuma usar {usadas[0]} ({vezes(len(lugares[usadas[0]]))}). Aqui está {nome} "
                   f"({vezes(len(lugares[nome]))}).", chave=f"{assunto}: {nome}", outros=resto)


def revisar(livro):
    yield from _nomes_diferentes(livro)
    yield from _hifens(livro)
    yield from _padronizacao(livro)
    if livro.pt:
        yield from _siglas(livro)
        yield from _dias_da_semana(livro)


def biblia(livro):
    """O que dá para levantar sem IA: nomes, siglas e datas, com os lugares em que aparecem."""
    def ficha(categoria, nome, lugares, fatos=()):
        return {"categoria": categoria, "nome": nome, "vezes": len(lugares), "paginas": sorted({x["pagina"] for x in lugares}),
                "grafias": [], "fatos": list(fatos), **lugares[0]}

    saida = [ficha("nome", n, xs) for n, xs in nomes(livro).items() if len(xs) > 1]
    for sigla, (xs, significados) in siglas(livro).items():
        saida.append(ficha("sigla", sigla, xs, [{"texto": s, "pagina": x["pagina"], "bloco": x["bloco"]} for s, x in significados.items()]))
    vistas = {}
    for p, n, m in datas(livro):
        vistas.setdefault(m[0].lower(), []).append(lugar(p, n, m.start(), m[0]))
    saida.sort(key=lambda x: -x["vezes"])
    return saida + [ficha("data", xs[0]["trecho"], xs) for xs in vistas.values()]


CAMADA = Camada(
    "consistencia", "Consistência", "Nomes, siglas, datas e padrões iguais no livro todo.", revisar,
    "Nomes, lugares, termos, siglas, datas, idades, parentescos, objetos e linha do tempo. Compare com a bíblia do livro, que "
    "traz o que já foi levantado, e use buscar para conferir outros capítulos. Registre na bíblia, com registrar_na_biblia e "
    "registrar_evento, o que esta parte afirma sobre personagens, lugares e tempo: só o que está escrito, sem deduzir. "
    "Anote o que contradiz outro ponto e indique a outra página e o outro bloco. "
    "Categorias: Contradição, Nome com duas grafias, Linha do tempo.", 5)
