import collections
import json
import socket
import copy
from sys import stderr
from ssl import CERT_REQUIRED, PROTOCOL_TLS_SERVER, SSLContext, SSLSocket
import tempfile
from pathlib import Path
import traceback
from typing import Optional, Tuple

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
    Entry = collections.namedtuple("Entry", ["name", "balance"])
    _vals: dict[int, Entry] = {}

    def lookup_balance(self, tok: AuthToken) -> Optional[Tuple[Money, str]]:
        match self._vals.get(tok.id):
            case None:
                return None
            case v:
                return (v.balance, v.name)

    def lookup_name(self, tok: AuthToken) -> Optional[str]:
        match self._vals.get(tok.id):
            case None:
                return None
            case v:
                return v[0]

    def open(self, sn: int, name: str, amt: Money):
        if sn in self._vals:
            return False

        self._vals[sn] = self.Entry(name=name, balance=amt)
        return True

    def deposit(self, tok: AuthToken, amt: Money) -> str:
        sn = tok.id
        if sn not in self._vals:
            raise KeyError("Unknown account.")

        self._vals[sn] = copy.replace(self._vals[sn], balance=self._vals[sn].balance + amt)
        return self._vals[sn].name

    def withdraw(self, tok: AuthToken, amt: Money) -> str:
        sn = tok.id
        if sn not in self._vals:
            raise KeyError("Unknown account.")

        old_balance = self._vals[sn].balance
        self._vals[sn] = copy.replace(self._vals[sn], balance=old_balance.checked_sub(amt))
        return self._vals[sn].name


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

    def new_fn(self):
        def new(*, amt: str, account: str):
            key, cert = self._ca.new_cert()
            if self._db.open(cert.serial_number, account, Money(amt)):
                print(json.dumps({"account": account, "initial_balance": Money(amt).evil_as_float()}))
                return {"bundle": util.bundle_private(key, cert)}
            else:
                raise ValueError("Account already exists.")


        return new

    def display_fn(self):
        def display(*, card: str):
            auth = self.check_auth(card)
            match self._db.lookup_balance(auth):
                case v, acc:
                    print(json.dumps({"account": acc, "balance": v.evil_as_float()}))
                    return {"amt": v.evil_as_float()}
                case None:
                    raise ValueError("No such account.")

        return display

    def deposit_fn(self):
        def deposit(*, card: str, amt: str):
            amtm = Money(amt)
            auth = self.check_auth(card)
            acc = self._db.deposit(auth, amtm)
            print(json.dumps({"account": acc, "deposit": Money(amt).evil_as_float()}))

        return deposit

    def withdraw_fn(self):
        def withdraw(*, card: str, amt: str):
            amtm = Money(amt)
            auth = self.check_auth(card)
            acc = self._db.withdraw(auth, amtm)
            print(json.dumps({"account": acc, "deposit": Money(amt).evil_as_float()}))

        return withdraw

    def check_auth(self, card: str) -> AuthToken:
        cert = cryptography.x509.load_pem_x509_certificate(card.encode("utf-8"))

        if not self._ca.verify_client(cert):
            raise ValueError("Auth failed.")

        return AuthToken(cert)
