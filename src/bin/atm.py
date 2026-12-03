import argparse
import traceback
from pathlib import Path
from sys import stderr

from bank import ATMPlanner
from bank.client import Conn

argparser = argparse.ArgumentParser(prog="atm", description="Run the ATM client.")
argparser.add_argument(
    "-s",
    "--auth-file",
    type=str,
    default="bank.auth",
    help="Auth file path.",
)
argparser.add_argument(
    "-p", "--port", type=int, default=3000, help="Port on which the bank runs."
)
argparser.add_argument(
    "-i", "--host", type=str, default="localhost", help="Host to connect to."
)
argparser.add_argument("-c", "--card-file", type=str, help="Card file to use.")
argparser.add_argument(
    "-a", "--account", type=str, required=True, help="The account to act on."
)
argparser.add_argument(
    "-n",
    "--new",
    type=str,
    help="Providing this argument will create a new account with the given balance.",
)
argparser.add_argument(
    "-d",
    "--deposit",
    type=str,
    help="Providing this argument will deposit the given amount.",
)
argparser.add_argument(
    "-w",
    "--withdraw",
    type=str,
    help="Providing this argument will withdraw the given amount.",
)
argparser.add_argument(
    "-g",
    "--display",
    action="store_true",
    help="Display the current balance of the account.",
)
argparser.add_argument(
    "-v",
    "--verbose",
    action="store_true",
    help="Print info for debugging.",
)


def atm() -> int:
    ns = argparser.parse_args()
    try:
        atm_inner(ns)
        return 0
    except Exception as e:
        print(f"A fatal exception occured: {e}", file=stderr)
        if ns.verbose:
            traceback.print_exception(e)

        return 255


def resolve_card_file(ns: argparse.Namespace) -> Path:
    return Path(ns.card_file if ns.card_file is not None else f"{ns.account}.card")


def exactly_one_arg_of(ns: argparse.Namespace, opts: list[str]) -> str:
    nsd = vars(ns)
    missing = lambda x: nsd[x] is None or (type(nsd[x]) == bool and not nsd[x])

    for candidate in opts:
        if missing(candidate):
            continue
        for f in opts:
            if f == candidate or missing(f):
                continue
            raise ValueError(f"Can't run both actions: {candidate}, {f}.")

        return candidate

    raise ValueError("No action specified.")


def atm_inner(ns: argparse.Namespace):
    card_file = resolve_card_file(ns)
    action = exactly_one_arg_of(ns, ["new", "deposit", "withdraw", "display"])

    plan = ATMPlanner(card_file, ns.auth_file)
    match action:
        case "new":
            plan.plan_new(ns.new, ns.account)
        case "deposit":
            plan.plan_deposit(ns.deposit, ns.account)
        case "withdraw":
            plan.plan_withdraw(ns.withdraw, ns.account)
        case "display":
            plan.plan_display()
        case _:
            # Unreachable; action is a member of the arguments passed to
            # exactly_one_arg_of
            assert False

    conn = Conn(ns.host, ns.port)
    plan.execute(conn)


if __name__ == "__main__":
    atm()
