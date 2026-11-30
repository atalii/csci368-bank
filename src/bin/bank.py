import argparse

from bank import BankServerBuilder

argparser = argparse.ArgumentParser(prog="bank", description="Run the bank server.")
argparser.add_argument(
    "-p", "--port", type=int, default=3000, help="Port to listen on."
)
argparser.add_argument(
    "-s",
    "--auth-file",
    type=str,
    default="bank.auth",
    help="Path to store the auth file.",
)


def main():
    ns = argparser.parse_args()
    assert type(ns.port) == int
    assert type(ns.auth_file) == str

    builder = BankServerBuilder().with_port(ns.port).into_file(ns.auth_file)
    builder.serve()


if __name__ == "__main__":
    main()
