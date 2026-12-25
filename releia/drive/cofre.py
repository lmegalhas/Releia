"""Cofre do Drive: o acesso à conta fica cifrado no disco com a senha da pessoa.

Sem a senha, quem copiar o arquivo não abre o Drive. Tentativas erradas travam o cofre por um
tempo que dobra a cada erro, e a contagem fica no disco: reiniciar o Releia não zera.
"""

import base64
import hashlib
import json
import os
import secrets
import threading
import time
from datetime import date

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .. import dados

ARQUIVO = "cofre.json"
TENTATIVAS = 5
ESPERA = 60  # segundos no primeiro bloqueio
ESPERA_MAXIMA = 3600
MIN_SENHA = 8
SCRYPT = {"n": 2 ** 15, "r": 8, "p": 1}
LIMITES = {"minutos": 15, "arquivos_por_dia": 30, "mb_por_arquivo": 100}


class ErroCofre(Exception):
    """A mensagem é mostrada à pessoa."""


class Trancado(ErroCofre):
    pass


def _derivar(senha: str, sal: bytes) -> bytes:
    return hashlib.scrypt(senha.encode(), salt=sal, maxmem=64 * 1024 * 1024, dklen=32, **SCRYPT)


def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


class Cofre:
    """Um cofre por computador. Aberto, guarda a chave só na memória e fecha sozinho por falta de uso."""

    def __init__(self):
        self.trava = threading.RLock()
        self.fechar()

    # ---------- estado ----------

    def existe(self) -> bool:
        return dados.ler(ARQUIVO) is not None

    def fechar(self):
        with self.trava:
            self._chave = self._conteudo = self._ficha = None
            self._ate = 0.0

    def aberto(self, ficha: str | None) -> bool:
        with self.trava:
            if self._chave and time.monotonic() > self._ate:
                self.fechar()
            return bool(self._chave and ficha and secrets.compare_digest(ficha, self._ficha))

    def exigir(self, ficha: str | None):
        """Confere a ficha da tela e renova o prazo."""
        with self.trava:
            if not self.aberto(ficha):
                raise Trancado("O acesso ao Drive está trancado. Digite a senha.")
            self._ate = time.monotonic() + self._conteudo["limites"]["minutos"] * 60

    def espera(self) -> int:
        """Segundos que faltam para poder tentar de novo."""
        return max(0, round((dados.ler(ARQUIVO) or {}).get("bloqueado_ate", 0) - time.time()))

    # ---------- senha ----------

    def criar(self, senha: str) -> str:
        with self.trava:
            if self.existe():
                raise ErroCofre("Já existe uma senha. Entre com ela.")
            self._conferir_nova(senha)
            self._trancar_com(senha, {"google": {}, "limites": dict(LIMITES), "uso": {}})
            return self._entrar()

    @staticmethod
    def _conferir_nova(senha):
        if len(senha) < MIN_SENHA:
            raise ErroCofre(f"Use uma senha com pelo menos {MIN_SENHA} caracteres.")
        if len(set(senha)) < 4 or senha.lower() in ("12345678", "123456789", "password", "senha123", "qwertyuiop"):
            raise ErroCofre("Esta senha é fácil demais de adivinhar. Escolha outra.")

    def abrir(self, senha: str) -> str:
        with self.trava:
            self._chave, self._conteudo = self._decifrar(senha)
            return self._entrar()

    def trocar_senha(self, atual: str, nova: str) -> str:
        with self.trava:
            _, conteudo = self._decifrar(atual)
            self._conferir_nova(nova)
            self._trancar_com(nova, conteudo)
            return self._entrar()

    def conferir(self, senha: str):
        """Pede a senha de novo antes de algo delicado, como mudar os limites."""
        with self.trava:
            self._decifrar(senha)

    def destruir(self):
        """Para quem esqueceu a senha: apaga o acesso guardado. Os arquivos no Drive não são tocados."""
        with self.trava:
            self.fechar()
            dados.apagar(ARQUIVO)

    def _decifrar(self, senha):
        guardado = dados.ler(ARQUIVO)
        if guardado is None:
            raise ErroCofre("Ainda não há uma senha. Crie uma.")
        if espera := self.espera():
            raise Trancado(f"Muitas tentativas erradas. Espere {self._por_extenso(espera)} e tente de novo.")
        sal, nonce, cifra = (base64.b64decode(guardado[k]) for k in ("sal", "nonce", "cifra"))
        chave = _derivar(senha, sal)
        try:
            conteudo = json.loads(AESGCM(chave).decrypt(nonce, cifra, b"releia"))
        except InvalidTag:
            erros = guardado.get("erros", 0) + 1
            guardado["erros"] = erros
            if erros >= TENTATIVAS:
                guardado["bloqueado_ate"] = time.time() + min(ESPERA * 2 ** (erros - TENTATIVAS), ESPERA_MAXIMA)
            dados.gravar(ARQUIVO, guardado)
            restam = TENTATIVAS - erros
            if restam > 0:
                raise Trancado(f"Senha errada. {'Resta 1 tentativa' if restam == 1 else f'Restam {restam} tentativas'}.") from None
            raise Trancado(f"Senha errada. O acesso ficou travado por {self._por_extenso(self.espera())}.") from None
        if guardado.pop("erros", 0) or guardado.pop("bloqueado_ate", 0):
            guardado.pop("bloqueado_ate", None)
            dados.gravar(ARQUIVO, guardado)
        return chave, conteudo

    @staticmethod
    def _por_extenso(segundos):
        minutos = (segundos + 59) // 60
        return "1 minuto" if minutos <= 1 else f"{minutos} minutos"

    def _trancar_com(self, senha, conteudo):
        sal = os.urandom(16)
        self._chave, self._conteudo = _derivar(senha, sal), conteudo
        self._gravar(sal=_b64(sal))

    def _entrar(self) -> str:
        """Só uma tela fica aberta por vez: entrar de novo invalida a ficha anterior."""
        self._ficha = secrets.token_urlsafe(32)
        self._ate = time.monotonic() + self._conteudo["limites"]["minutos"] * 60
        return self._ficha

    # ---------- conteúdo ----------

    def _gravar(self, **extra):
        nonce = os.urandom(12)
        cifra = AESGCM(self._chave).encrypt(nonce, json.dumps(self._conteudo).encode(), b"releia")
        dados.gravar(ARQUIVO, (dados.ler(ARQUIVO) or {}) | extra | {"nonce": _b64(nonce), "cifra": _b64(cifra)})

    def ler(self, nome):
        with self.trava:
            if self._conteudo is None:
                raise Trancado("O acesso ao Drive está trancado. Digite a senha.")
            return json.loads(json.dumps(self._conteudo[nome]))

    def mudar(self, nome, valor):
        with self.trava:
            if self._conteudo is None:
                raise Trancado("O acesso ao Drive está trancado. Digite a senha.")
            self._conteudo[nome] = valor
            self._gravar()

    def uso_de_hoje(self) -> int:
        uso = self.ler("uso")
        return uso.get("arquivos", 0) if uso.get("dia") == date.today().isoformat() else 0

    def gastar(self):
        """Conta um arquivo no limite do dia, ou recusa."""
        with self.trava:
            usados, limite = self.uso_de_hoje(), self.ler("limites")["arquivos_por_dia"]
            if usados >= limite:
                raise ErroCofre(f"O limite de hoje no Drive acabou ({limite} arquivos). Ele volta amanhã, ou mude em Ajustes.")
            self.mudar("uso", {"dia": date.today().isoformat(), "arquivos": usados + 1})
