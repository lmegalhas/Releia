"""Semântica: o sentido das palavras e das frases."""

import re

from .base import Camada, nota
from .ortografia import como

# Parônimos só quando a palavra vizinha mostra que o sentido é o outro.
PARONIMOS = [
    (r"mandato(?= de (?:segurança|prisão|busca|despejo|condução))", "mandado", "“Mandado” é a ordem. “Mandato” é o período de um cargo."),
    (r"tráfego(?= de (?:drogas|armas|influência|pessoas|escravos|entorpecentes))", "tráfico", "“Tráfico” é o comércio ilegal. “Tráfego” é o trânsito."),
    (r"tráfico(?= (?:aéreo|de veículos|de carros|intenso na))", "tráfego", "“Tráfego” é o trânsito. “Tráfico” é o comércio ilegal."),
    (r"seção(?= de (?:cinema|terapia|autógrafos|fotos|tortura|massagem))", "sessão", "“Sessão” é o tempo que algo dura. “Seção” é uma parte ou divisão."),
    (r"sessão(?= (?:eleitoral|de (?:brinquedos|frios|roupas|calçados|livros|congelados)))", "seção", "“Seção” é uma parte ou divisão. “Sessão” é o tempo que algo dura."),
    (r"(?<=eminente )perigo|eminente(?= (?:perigo|risco|desastre|queda|colapso|ataque))", "iminente", "“Iminente” é o que está para acontecer. “Eminente” é ilustre."),
    (r"descriminação(?= (?:racial|religiosa|social|de gênero|sexual))", "discriminação", "“Discriminação” é separar ou tratar mal. “Descriminação” é deixar de ser crime."),
    (r"infligi(?:r|u|ram|a|am)(?= (?:a|as|uma|esta|essa|nossas?) (?:leis?|regras?|normas?))", None, "“Infringir” é desrespeitar. “Infligir” é aplicar um castigo ou uma dor."),
    (r"comprimentou|comprimentar|comprimentaram(?= )", None, "“Cumprimentar” é saudar. “Comprimento” é medida."),
    (r"vultuosa(?= (?:quantia|soma|dívida|herança|fortuna))", "vultosa", "“Vultosa” é volumosa. “Vultuosa” é inchada."),
    (r"perca(?= de (?:tempo|peso|memória|dinheiro|controle|sangue))", "perda", "“Perda” é o nome. “Perca” é forma do verbo: “não perca”."),
    (r"expectador(?:es)?(?= (?:d[aeo]|que|assist))", None, "“Espectador” assiste. “Expectador” espera."),
    (r"fragrante(?= delito)", "flagrante", "“Flagrante” é o que se vê na hora. “Fragrante” é perfumado."),
    (r"ao invés de(?= (?:\w+ ){1,3}[,.])", None, "“Ao invés de” indica o contrário. Para uma simples troca, use “em vez de”."),
    (r"de encontro aos?(?= (?:nossos? |seus? |meus? )?(?:desejos?|interesses?|expectativas?))", None, "“De encontro a” é choque. “Ao encontro de” é acordo. Confira qual dos dois você quis dizer."),
]
REDUNDANCIAS = {
    "subir para cima": "subir", "subiu para cima": "subiu", "descer para baixo": "descer", "desceu para baixo": "desceu",
    "entrar para dentro": "entrar", "entrou para dentro": "entrou", "sair para fora": "sair", "saiu para fora": "saiu",
    "elo de ligação": "elo", "surpresa inesperada": "surpresa", "encarar de frente": "encarar", "encarou de frente": "encarou",
    "certeza absoluta": "certeza", "acabamento final": "acabamento", "multidão de pessoas": "multidão",
    "planos para o futuro": "planos", "outra alternativa": "alternativa", "monopólio exclusivo": "monopólio",
    "metades iguais": "metades", "adiar para depois": "adiar", "hemorragia de sangue": "hemorragia",
    "principal protagonista": "protagonista", "repetir de novo": "repetir", "voltar atrás": "voltar", "gritar alto": "gritar",
}
R_REDUNDANCIAS = re.compile(rf"(?<!\w)({'|'.join(map(re.escape, REDUNDANCIAS))})(?!\w)", re.I)
R_HA_ATRAS = re.compile(r"(?<!\w)(há [\w ]{1,20}?(?:dias?|semanas?|meses|mês|anos?|horas?|séculos?)) atrás(?!\w)", re.I)
R_PARONIMOS = [(re.compile(rf"(?<!\w)(?:{padrao})", re.I), novo, motivo) for padrao, novo, motivo in PARONIMOS]


def revisar(livro):
    if not livro.pt:
        return
    for p, n, texto in livro.textos():
        for padrao, novo, motivo in R_PARONIMOS:
            for m in padrao.finditer(texto):
                yield nota("semantica", "Palavra parecida", p, n, m.start(), m[0], motivo, como(m[0], novo) if novo else None)
        for m in R_HA_ATRAS.finditer(texto):
            yield nota("semantica", "Redundância", p, n, m.start(), m[0],
                       "“Há” e “atrás” dizem a mesma coisa: que o tempo já passou.", m[1], "há … atrás")
        for m in R_REDUNDANCIAS.finditer(texto):
            yield nota("semantica", "Redundância", p, n, m.start(), m[0],
                       "A segunda parte repete o sentido da primeira. Se for ênfase de propósito, ignore.",
                       como(m[0], REDUNDANCIAS[m[0].lower()]))


CAMADA = Camada(
    "semantica", "Semântica", "Palavras imprecisas, contradições e duplo sentido sem querer.", revisar,
    "Problemas de sentido: palavra imprecisa ou trocada por outra parecida, contradição lógica entre parágrafos ou com a "
    "bíblia do livro, trecho com dupla leitura não intencional. Metáfora, ironia e fala de personagem não são erro. "
    "Contradição se comenta, não se resolve: a decisão é do autor. "
    "Categorias: Palavra imprecisa, Contradição, Duplo sentido, Redundância.", 5)
