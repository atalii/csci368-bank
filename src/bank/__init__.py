import os
from pathlib import Path
import json
from ssl import SSLSocket
import tempfile
from typing import Any, Callable, Self, Tuple

from bank import client
from bank.paths import Paths
from sec.ca import CA
from bank.server import BankServer
from sec.util import bundle_private

__ALL__ = ["BankServerBuilder", "ATMPlanner"]


class BankServerBuilder:
    _port: None | int
    _auth_file: None | str

    def __init__(self):
        self._port = None
        self._auth_file = None

    def with_port(self, port: int) -> Self:
        self._port = port
        return self

    def into_file(self, file: str) -> Self:
        self._auth_file = file
        return self

    def gen_auth_file(self) -> CA:
        assert self._auth_file is not None

        ca = CA()

        atm_key, atm_cert = ca.new_cert()
        bundle = {
            "ca": ca.bundle_public(),
            "auth": bundle_private(atm_key, atm_cert),
        }

        with open(self._auth_file, "w") as f:
            json.dump(bundle, f)

        return ca

    def serve(self):
        assert self._port is not None

        ca = self.gen_auth_file()
        BankServer(self._port, ca).serve()


class ATMPlanner:
    _pending: None | Callable[[SSLSocket, Paths], Any] = None
    _paths: Paths

    def __init__(self, card_file: Path, auth_file: Path):
        bank_cert_path, client_cert_path = split_auth_file(auth_file)
        self._paths = Paths(card_file, bank_cert_path, client_cert_path)

    def plan_new(self, amt: str, account: str):
        self._pending = client.New(amt, account)

    def plan_deposit(self, amt: str, acc: str):
        self._pending = client.Deposit(amt, acc)

    def plan_withdraw(self, amt: str, acc: str):
        self._pending = client.Withdraw(amt, acc)

    def plan_display(self):
        self._pending = client.Display()

    def execute(self, conn: client.Conn):
        try:
            if self._pending is None:
                raise ValueError("ATMPlanner unready for execution.")

            v = self._pending(
                conn.setup(
                    our_cert=self._paths.client_cert, bank_cert=self._paths.bank_cert
                ),
                self._paths,
            )
            print(json.dumps(v))
        finally:
            # Since the CA is so short-lived, it's not a big deal to keep these.
            # Nevertheless, let's try to clean up:
            os.unlink(self._paths.bank_cert)
            os.unlink(self._paths.client_cert)


def split_auth_file(auth_file: Path) -> Tuple[Path, Path]:
    bank_cert = tempfile.NamedTemporaryFile(mode="w+", delete=False)
    client_cert = tempfile.NamedTemporaryFile(mode="w+", delete=False)

    with open(auth_file, "r") as f:
        # If this is giving problems, extract this into an object with
        # serialize/deserialize methods so that we can have better types.
        materials = json.load(f)
        assert type(materials["ca"]) == str
        assert type(materials["auth"]) == str
        bank_cert.write(materials["ca"])
        client_cert.write(materials["auth"])

    return Path(bank_cert.name), Path(client_cert.name)
