"""Repetições e vícios de linguagem. Esta camada só destaca: nunca sugere apagar nada."""

import re
import unicodedata
from collections import defaultdict

from .base import Camada, lugar, nota

COMUNS = set("""a o as os um uma uns umas de da do das dos em na no nas nos por pela pelo pelas pelos para com sem sob sobre entre até
desde contra e ou mas nem que se como quando onde porque pois então também já ainda só mais menos muito muita muitos muitas pouco tão
tanto tudo nada algo alguém ninguém cada todo toda todos todas outro outra outros outras mesmo mesma este esta estes estas esse essa
esses essas isto isso aquele aquela aqueles aquelas aquilo ele ela eles elas eu tu você vocês nós me te lhe lhes meu minha meus minhas
seu sua seus suas nosso nossa dele dela deles delas não sim ser era eram foi foram fora seria sido sendo está estão estava estavam esteve
estar tem têm tinha tinham teve ter havia houve haver vai vão ia iam ir pode podia poder qual quais quem cujo cuja sempre nunca depois
antes agora aqui ali aí lá bem mal assim apenas enquanto embora disse dizer fazer faz fez capítulo parte""".split())
JANELA = 30  # palavras
NAO_ADVERBIO = set("""mente semente somente clemente inclemente demente veemente aumente comente lamente experimente alimente argumente
fomente atormente cimente documente complemente implemente suplemente movimente cumprimente fundamente ornamente regulamente""".split())
MULETAS = ["na verdade", "de certa forma", "de alguma forma", "por assim dizer", "com certeza", "meio que", "tipo assim", "sendo que",
           "a nível de", "no sentido de", "o fato de que", "nesse sentido", "de repente", "basicamente", "literalmente",
           "simplesmente", "realmente", "praticamente", "acabou por", "é que"]
R_MULETAS = re.compile(rf"(?<!\w)({'|'.join(map(re.escape, MULETAS))})(?!\w)", re.I)
MIN_MULETAS = 3  # por capítulo
R_PALAVRA = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))


def _raiz(palavra):
    """Junta singular e plural, sem tentar mais do que isso."""
    p = palavra.casefold()
    return p[:-1] if len(p) > 4 and p.endswith("s") else p


def revisar(livro):
    if not livro.pt:
        return
    for p, pagina in enumerate(livro.paginas):
        palavras = []  # (posição no capítulo, bloco, início, palavra)
        muletas = defaultdict(list)
        for n, b in enumerate(pagina["blocos"]):
            if b["tipo"] != "texto":
                continue
            frases = list(R_MULETAS.finditer(b["texto"]))
            for m in frases:
                if not livro.conhece(m[0]):
                    muletas[m[0].casefold()].append(lugar(p, n, m.start(), m[0]))
            for m in R_PALAVRA.finditer(b["texto"]):
                if any(f.start() <= m.start() < f.end() for f in frases):
                    continue  # já conta como muleta
                palavras.append((len(palavras), n, m.start(), m[0]))
        for frase, lugares in muletas.items():
            if len(lugares) >= MIN_MULETAS:
                a = lugares[0]
                yield nota("repeticoes", "Muleta", p, a["bloco"], a["inicio"], a["trecho"],
                           f"“{frase}” aparece {len(lugares)} vezes neste capítulo.", outros=lugares[1:])
        yield from _proximas(livro, p, palavras)
        yield from _adverbios(livro, p, palavras)
        yield from _ecos(livro, p, palavras)


def _grupos(itens, distancia):
    """Junta itens em que cada um está perto do anterior."""
    grupo = []
    for x in itens:
        if grupo and x[0] - grupo[-1][0] > distancia:
            yield grupo
            grupo = []
        grupo.append(x)
    if grupo:
        yield grupo


def _de(livro, p, categoria, grupo, motivo, chave):
    _, n, i, t = grupo[0]
    return nota("repeticoes", categoria, p, n, i, t, motivo, chave=chave, outros=[lugar(p, *x[1:]) for x in grupo[1:]])


def _proximas(livro, p, palavras):
    por_raiz = defaultdict(list)
    maiusculas = {t for _, _, i, t in palavras if i and t[0].isupper()}
    for x in palavras:
        t = x[3]
        # Nome próprio se repete por natureza.
        if len(t) >= 5 and t.casefold() not in COMUNS and t not in maiusculas and not livro.conhece(t):
            por_raiz[_raiz(t)].append(x)
    for raiz, itens in por_raiz.items():
        for g in _grupos(itens, JANELA):
            if len(g) >= 2:
                yield _de(livro, p, "Palavra repetida", g,
                          f"“{g[0][3].lower()}” aparece {len(g)} vezes bem perto uma da outra.", g[0][3])


def _adverbios(livro, p, palavras):
    itens = [x for x in palavras if len(x[3]) > 6 and x[3].lower().endswith("mente")
             and x[3].lower() not in NAO_ADVERBIO and not livro.conhece(x[3])]
    for g in _grupos(itens, 40):
        if len(g) >= 3 or (len(g) == 2 and g[1][0] - g[0][0] <= 15):
            yield _de(livro, p, "Advérbios em -mente", g,
                      f"{len(g)} advérbios em “-mente” no mesmo trecho: {', '.join(x[3].lower() for x in g)}.", "Advérbios em -mente")


def _ecos(livro, p, palavras):
    """Rima acidental: palavras diferentes com o mesmo final, quase coladas."""
    por_final = defaultdict(list)
    for x in palavras:
        t = x[3].lower().rstrip("s")
        if len(t) >= 6 and t not in COMUNS and not t.endswith("mente") and not livro.conhece(x[3]):
            final = "ção" if re.search("[çs]ão$", t) else _sem_acento(t)[-4:]
            por_final[final].append(x)
    for final, itens in por_final.items():
        for g in _grupos(itens, 6):
            distintas = {_raiz(x[3]) for x in g}
            # Dois infinitivos ou imperfeitos seguidos são gramática, não rima.
            minimo = 3 if re.search("(ar|er|ir|ava|ia|ndo|do|da|ram|vam)$", final) else 2
            if len(distintas) >= minimo:
                yield _de(livro, p, "Eco", g, f"Rima dentro da prosa: {', '.join(dict.fromkeys(x[3].lower() for x in g))}. "
                          "Leia em voz alta e veja se incomoda.", "Eco")


CAMADA = Camada("repeticoes", "Repetições e vícios", "Só destaca: palavras próximas, ecos, “-mente” e muletas.", revisar, "", 0)
