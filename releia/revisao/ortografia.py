"""Ortografia e gramática. As regras locais são poucas e conservadoras; a IA cuida do resto."""

import re

from .base import Camada, nota

FALA = re.compile(r"[-–—] ?[A-ZÀ-Ý¿¡“\"]")
REPETIDAS = "de da do das dos que e o a os as em um uma para com no na por é"
TROCAS = {
    "derrepente": "de repente", "derepente": "de repente", "concerteza": "com certeza",
    "porisso": "por isso", "apartir": "a partir", "excessão": "exceção", "excessões": "exceções",
    "previlégio": "privilégio", "previlégios": "privilégios", "mecher": "mexer", "mecheu": "mexeu",
    "mechendo": "mexendo", "ancioso": "ansioso", "anciosa": "ansiosa", "anciedade": "ansiedade",
    "menas": "menos", "seje": "seja", "sejem": "sejam", "esteje": "esteja", "estejem": "estejam",
    "voçê": "você", "voçês": "vocês", "nada haver": "nada a ver", "agente se": "a gente se",
    "com migo": "comigo", "com tigo": "contigo", "com sigo": "consigo", "beneficiente": "beneficente",
    "reinvindicar": "reivindicar", "reinvindicação": "reivindicação", "mendingo": "mendigo",
    "impecilho": "empecilho", "impecilhos": "empecilhos", "metereologia": "meteorologia",
    "cabelereiro": "cabeleireiro", "cabelereira": "cabeleireira", "sombrancelha": "sobrancelha",
    "sombrancelhas": "sobrancelhas", "degladiar": "digladiar", "extender": "estender",
    "extendeu": "estendeu", "expontâneo": "espontâneo", "expontânea": "espontânea",
    "excencial": "essencial", "encomodar": "incomodar", "encomodava": "incomodava",
    "entre eu e": "entre mim e", "meio-dia e meio": "meio-dia e meia", "á": "à", "ás vezes": "às vezes",
}
ACORDO = {
    "idéia": "ideia", "idéias": "ideias", "vôo": "voo", "vôos": "voos", "enjôo": "enjoo",
    "platéia": "plateia", "assembléia": "assembleia", "européia": "europeia", "heróico": "heroico",
    "heróica": "heroica", "jóia": "joia", "jóias": "joias", "bóia": "boia", "jibóia": "jiboia",
    "paranóia": "paranoia", "estréia": "estreia", "geléia": "geleia", "colméia": "colmeia",
    "feiúra": "feiura", "vêem": "veem", "lêem": "leem", "crêem": "creem", "dêem": "deem",
    "abençôo": "abençoo", "perdôo": "perdoo", "auto-estima": "autoestima", "anti-social": "antissocial",
}


def como(original: str, novo: str) -> str:
    """Repete na troca as maiúsculas do original."""
    if original.isupper() and len(original) > 1:
        return novo.upper()
    return novo[0].upper() + novo[1:] if original[0].isupper() else novo


def _dicionario(tabela):
    palavras = "|".join(re.escape(p) for p in sorted((k for k, v in tabela.items() if k != v), key=len, reverse=True))
    return re.compile(rf"(?<![\w-])({palavras})(?![\w-])", re.I)


R_TROCAS, R_ACORDO = _dicionario(TROCAS), _dicionario(ACORDO)
TREMA = {"ü": "u", "Ü": "U"}

INFINITIVO = r"(?:[a-zà-ÿ]{2,}(?:ar|er|ir)|ser|ter|ver|ler|dar|vir|rir|ir)(?:-(?:me|te|se|lhes?|nos|[oa]s?))?"
DIAS = "segunda|terça|quarta|quinta|sexta|sábado|domingo"

# (categoria, padrão, troca ou None, explicação, só português)
REGRAS = [
    ("Grafia", R_TROCAS, lambda m: como(m[0], TROCAS[m[0].lower()]), "Esta é a forma registrada nos dicionários.", True),
    ("Acordo Ortográfico", R_ACORDO, lambda m: como(m[0], ACORDO[m[0].lower()]),
     "Grafia anterior ao Acordo Ortográfico em vigor.", True),
    ("Acordo Ortográfico", re.compile(r"\w*(?:[gq]ü[eiêéí])\w*", re.I), lambda m: re.sub("[üÜ]", lambda t: TREMA[t[0]], m[0]),
     "O trema caiu com o Acordo Ortográfico. Só fica em nomes estrangeiros.", True),
    ("Digitação", re.compile(rf"(?<![\w-])({'|'.join(REPETIDAS.split())}) +\1(?![\w-])", re.I),
     lambda m: m[1], "Palavra repetida.", True),
    ("Crase", re.compile(rf"(?<![\w-])à(?= (?!mulher\b|colher\b){INFINITIVO}(?![\w-]))", re.I),
     lambda m: como(m[0], "a"), "Não há crase antes de verbo.", True),
    ("Crase", re.compile(r"(?<![\w-])à(?= (?:el[ea]s?|vocês?|mim|ti|cada|quem|ninguém|alguém|qualquer|ess[ea]s?|est[ea]s?|isso|isto|um|partir|pé|prazo|cavalo)(?![\w-]))", re.I),
     lambda m: como(m[0], "a"), "Não há crase antes desta palavra, porque ela não pede o artigo “a”.", True),
    ("Crase", re.compile(rf"(?<!\w)(de (?:{DIAS})(?:-feira)?) à(?= (?:{DIAS})(?!\w))", re.I), lambda m: m[1] + " a",
     "Em “de segunda a sexta” não há artigo antes do primeiro dia, então não há crase.", True),
    ("Crase", re.compile(r"(?<![\w-])a(?= medida que(?!\w))", re.I), lambda m: "À" if m[0] == "A" else "à",
     "A locução “à medida que” leva crase.", True),
    ("Pronome", re.compile(rf"(?<!\w)para mim(?= {INFINITIVO}(?![\w-]))", re.I),
     lambda m: como(m[0], "para eu"), "Antes de verbo no infinitivo, o sujeito é “eu”.", True),
    ("Porquês", re.compile(r"(?<!\w)(?:porque|por que)(?=\s*\?)", re.I), lambda m: como(m[0], "por quê"),
     "No fim da pergunta escreve-se “por quê”, separado e com acento.", True),
    ("Porquês", re.compile(r"(?:(?<=^)|(?<=[.!?…] )|(?<=[—–] ))Porque(?= [^.?!…]{3,120}\?)"), lambda m: "Por que",
     "No começo de uma pergunta escreve-se “por que”, separado.", True),
    ("Concordância", re.compile(r"(?<!\w)houveram(?= (?!de\b)\w)", re.I), lambda m: como(m[0], "houve"),
     "“Haver” no sentido de existir ou acontecer fica no singular.", True),
    ("Concordância", re.compile(r"(?<!\w)fazem(?= [\w ]{1,20}?(?:dias|semanas|meses|anos|horas|séculos) que(?!\w))", re.I),
     lambda m: como(m[0], "faz"), "“Fazer” indicando tempo fica no singular.", True),
    ("Concordância", re.compile(r"(?<!\w)a gente (?!mesmos\b)\w+[aeiuo]mos(?!\w)", re.I), None,
     "“A gente” pede verbo no singular. Se for fala de personagem, pode ser de propósito.", True),
    ("Grafia", re.compile(r"(?<=, )mais(?= (?:eu|ele|ela|não|nunca|nós|mesmo assim)(?!\w))"), lambda m: "mas",
     "“Mas” indica oposição. “Mais” indica quantidade.", True),
    ("Pontuação", re.compile(r"(?<=\w) +([,.;:!?])(?=\s|$)"), lambda m: m[1], "Espaço sobrando antes da pontuação.", True),
    ("Pontuação", re.compile(r"(?<=[^\W\d_]{2})([,;])(?=[^\W\d_]{2})"), lambda m: m[1] + " ",
     "Falta espaço depois da pontuação.", False),
    ("Pontuação", re.compile(r"(?<=[a-zà-ÿ]{2})([.!?])(?=[A-ZÀ-Ý][a-zà-ÿ])"), lambda m: m[1] + " ",
     "Falta espaço depois da pontuação.", False),
    ("Pontuação", re.compile(r",{2,}"), lambda m: ",", "Vírgula repetida.", False),
    ("Pontuação", re.compile(r"(?<![.])\.\.(?![.])"), lambda m: ".", "Ponto repetido. Se for reticências, use três.", False),
    ("Pontuação", re.compile(r"^[-–] ?(?=[A-ZÀ-Ý¿¡“\"])"), lambda m: "— ", "Fala de personagem começa com travessão.", True),
    # Só dentro de uma fala: "— Oi - disse ela."
    ("Pontuação", re.compile(r"(?<=\S )[-–] (?=[^\W\d_])"), lambda m: "— " if FALA.match(m.string) else m[0],
     "Dentro da fala, quem fala também vem depois de travessão.", True),
]


def revisar(livro):
    for p, n, texto in livro.textos():
        ocupado = []
        for categoria, padrao, troca, motivo, so_pt in REGRAS:
            if so_pt and not livro.pt:
                continue
            for m in padrao.finditer(texto):
                a, b = m.span()
                novo = troca(m) if troca else None
                if novo == m[0] or livro.conhece(m[0]) or any(a < f and b > i for i, f in ocupado):
                    continue
                # Leva as palavras vizinhas junto, para a sugestão ser legível.
                if novo is not None and not re.search(r"\w{2}", m[0]):
                    c = a - len(re.search(r"\w*$", texto[:a])[0])
                    d = b + len(re.match(r"\w*", texto[b:])[0])
                    if not any(c < f and d > i for i, f in ocupado):
                        a, b, novo = c, d, texto[c:a] + novo + texto[b:d]
                ocupado.append((a, b))
                chave = m[0] if re.search(r"\w{2}", m[0]) else f"{categoria}: {motivo}"
                yield nota("ortografia", categoria, p, n, a, texto[a:b], motivo, novo, chave)


CAMADA = Camada(
    "ortografia", "Ortografia e gramática", "Digitação, acentos, crase, concordância, regência e pontuação.", revisar,
    "Erros de digitação, acentuação, crase, concordância verbal e nominal, regência, colocação e pontuação, segundo o "
    "Acordo Ortográfico em vigor no idioma do livro. No comentário, diga a regra em uma frase simples. "
    "Categorias: Grafia, Acentuação, Crase, Concordância, Regência, Pontuação, Digitação.", 6)
