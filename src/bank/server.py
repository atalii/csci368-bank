import socket
from sys import stderr
from ssl import CERT_REQUIRED, PROTOCOL_TLS_SERVER, SSLContext, SSLSocket
import tempfile
from pathlib import Path
import traceback
from typing import Callable, Optional

from bank import rpc
from bank.money import Money
import cryptography.x509
from sec import util
from sec.ca import CA


class AuthToken:
    """Dummy class to make sure all database acceses are authenticated. Should
    never be constructed except in functions that check auth."""

    def __init__(self, cert: cryptography.x509.Certificate):
        self._id = cert.serial_number

    @property
    def id(self):
        return self._id


class DB:
    _vals: dict[int, Money] = {}

    def lookup(self, tok: AuthToken) -> Optional[Money]:
        return self._vals.get(tok.id)

    def open(self, sn: int, amt: Money):
        if sn in self._vals:
            return False

        self._vals[sn] = amt
        return True

    def deposit(self, tok: AuthToken, amt: Money):
        sn = tok.id
        if sn not in self._vals:
            raise KeyError("Unknown account.")

        self._vals[sn] += amt

    def withdraw(self, tok: AuthToken, amt: Money):
        sn = tok.id
        if sn not in self._vals:
            raise KeyError("Unknown account.")

        self._vals[sn] = self._vals[sn].checked_sub(amt)


class BankServer:
    def __init__(self, port: int, ca: CA):
        self._port = port
        self._ca = ca
        self._tls_ctx = SSLContext(protocol=PROTOCOL_TLS_SERVER)
        self._tls_ctx.verify_mode = CERT_REQUIRED
        self._db = DB()

        key, cert = ca.new_cert(server=True)
        bundle = util.bundle_private(key, cert) + ca.bundle_public()

        path = None
        try:
            with tempfile.NamedTemporaryFile(mode="w+", delete=False) as t:
                t.write(bundle)
                path = Path(t.name)

            self._tls_ctx.load_cert_chain(t.name)
            self._tls_ctx.load_verify_locations(t.name)

        finally:
            if path is not None:
                path.unlink()

    def serve(self):
        with socket.create_server(("0.0.0.0", self._port), reuse_port=True) as sock:
            sock.listen(1)
            while True:
                try:
                    conn, addr = sock.accept()
                    stream = self._tls_ctx.wrap_socket(conn, server_side=True)
                    self.handle(stream, addr)
                except Exception as e:
                    print(traceback.print_exception(e), file=stderr)

    def handle(self, stream: SSLSocket, addr: socket.AddressInfo):
        f = stream.makefile(mode="rw", encoding="utf-8", newline="\n")
        try:
            rpc.ret(
                f,
                {
                    "display": self.display_fn(),
                    "new": self.new_fn(),
                    "deposit": self.deposit_fn(),
                    "withdraw": self.withdraw_fn(),
                },
            )
        except Exception as e:
            traceback.print_exception(e)

        print("closing conn")

    def new_fn(self):
        def new(*, amt: str):
            key, cert = self._ca.new_cert()
            if self._db.open(cert.serial_number, Money(amt)):
                return {"bundle": util.bundle_private(key, cert)}
            else:
                raise ValueError("Account already exists.")

        return new

    def display_fn(self):
        def display(*, card: str):
            auth = self.check_auth(card)
            match self._db.lookup(auth):
                case Money() as v:
                    return {"amt": v.evil_as_float()}
                case None:
                    raise ValueError("No such account.")

        return display

    def deposit_fn(self):
        def deposit(*, card: str, amt: str):
            amtm = Money(amt)
            auth = self.check_auth(card)
            self._db.deposit(auth, amtm)

        return deposit

    def withdraw_fn(self):
        def withdraw(*, card: str, amt: str):
            amtm = Money(amt)
            auth = self.check_auth(card)
            self._db.withdraw(auth, amtm)

        return withdraw

    def check_auth(self, card: str) -> AuthToken:
        cert = cryptography.x509.load_pem_x509_certificate(card.encode("utf-8"))

        if not self._ca.verify_client(cert):
            raise ValueError("Auth failed.")

        return AuthToken(cert)
