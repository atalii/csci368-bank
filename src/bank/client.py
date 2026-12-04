import json
from pathlib import Path
import socket
import ssl
from typing import IO

from bank import rpc
from bank.money import Money
from bank.paths import Paths


class Conn:
    def __init__(self, host: str, port: int):
        self._sock = socket.create_connection((host, port))

    def setup(self, *, bank_cert: Path, our_cert: Path) -> ssl.SSLSocket:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.verify_mode = ssl.CERT_REQUIRED
        ctx.check_hostname = True
        ctx.load_verify_locations(bank_cert)
        ctx.load_cert_chain(our_cert)
        sock = ctx.wrap_socket(
            self._sock, server_hostname="banking.invalid.tali.network"
        )

        sock.do_handshake(block=True)
        sock.setblocking(True)
        sock.settimeout(10)

        return sock


class New:
    def __init__(self, amt: str, account: str):
        self._amt = amt
        self._account = account

    def __call__(self, conn: ssl.SSLSocket, paths: Paths):
        cf = conn.makefile(mode="rw", newline="\n", encoding="utf-8")
        v = rpc.call(cf, rpc.prepare("new", amt=self._amt, account=self._account))
        if "bundle" not in v:
            raise ValueError("Malformed server response")

        with open(paths.card_file, "w") as f:
            f.write(v["bundle"])

        return {"account": self._account, "initial_balance": Money(self._amt).evil_as_float()}


def get_cert(p: Path):
    with open(p, "r") as f:
        s = ""
        while "END PRIVATE KEY" not in s:
            s = f.readline()
        card = f.read()

    return card


class Deposit:
    amt: Money

    def __init__(self, amt: str, acc: str):
        self.amt = Money(amt)
        self.acc = acc

    def __call__(self, conn: ssl.SSLSocket, paths: Paths):
        card = get_cert(paths.card_file)
        cf = conn.makefile(mode="rw", newline="\n", encoding="utf-8")
        rpc.call(cf, rpc.prepare("deposit", card=card, amt=str(self.amt)))
        return {"account": self.acc, "deposit": self.amt.evil_as_float()}


class Withdraw:
    amt: Money

    def __init__(self, amt: str, acc: str):
        self.amt = Money(amt)
        self.acc = acc

    def __call__(self, conn: ssl.SSLSocket, paths: Paths):
        card = get_cert(paths.card_file)
        cf = conn.makefile(mode="rw", newline="\n", encoding="utf-8")
        rpc.call(cf, rpc.prepare("withdraw", card=card, amt=str(self.amt)))
        return {"account": self.acc, "withdraw": self.amt.evil_as_float()}


class Display:
    def __call__(self, conn: ssl.SSLSocket, paths: Paths):
        card = get_cert(paths.card_file)
        cf = conn.makefile(mode="rw", newline="\n", encoding="utf-8")
        v = rpc.call(cf, rpc.prepare("display", card=card))
        return v
