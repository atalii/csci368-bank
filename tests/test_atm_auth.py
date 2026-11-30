import os
from pathlib import Path
import ssl
import time
from subprocess import Popen, PIPE
import tempfile
from typing import Callable, Generator

from bank import ATMPlanner, BankServerBuilder
from bank.client import Conn
import pytest

PORT: int = 3001  # If we have a test server running simultaneously, don't fail to bind.


def get_temp():
    _, fname = tempfile.mkstemp(text=True)
    return fname


@pytest.fixture(scope="module")
def auth_file() -> str:
    return get_temp()


@pytest.fixture(scope="module")
def card_file() -> str:
    return get_temp()


def long_running_server(port: int, auth_file: str) -> Generator[Popen[bytes]]:
    """
    Keep a server running to test against. Arguably not an ideal solution, but
    blame it on Simon Willison:

        https://til.simonwillison.net/pytest/subprocess-server

    """

    subprocess = Popen(["bank", "--auth-file", auth_file, "--port", str(port)])
    time.sleep(0.5)  # We could use actual retry logic if it mattered.
    yield subprocess
    subprocess.terminate()
    os.unlink(auth_file)


@pytest.fixture(scope="module", autouse=True)
def server(auth_file: str):
    yield from long_running_server(PORT, auth_file)


def test_can_connect_with_auth(card_file: str, auth_file: str):
    plan = ATMPlanner(Path(card_file), Path(auth_file))
    conn = Conn("localhost", PORT)
    plan.plan_display()
    plan.execute(conn)


def test_cant_connect_without_auth(card_file: str):
    # Generate an invalid auth file by running another bank server. (Thus,
    # regardless of how the bank.auth file format changes, this test will still
    # function.)
    auth_file = tempfile.NamedTemporaryFile(delete=False).name
    BankServerBuilder().with_port(0).into_file(auth_file).write_auth_file()

    with pytest.raises(ssl.SSLCertVerificationError):
        try:
            plan = ATMPlanner(Path(card_file), Path(auth_file))
            conn = Conn("localhost", PORT)
            plan.plan_display()  # Doesn't matter what action we choose.
            plan.execute(conn)
        finally:
            if auth_file is not None:
                os.unlink(auth_file)
