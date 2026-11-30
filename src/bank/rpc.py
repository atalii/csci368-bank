from collections.abc import Iterable
from dataclasses import dataclass
import json
import inspect
from typing import Any, Callable, Tuple, IO


@dataclass
class RemoteProcedure:
    name: str
    args: dict[str, Any]


def make_proc(f: Callable, **kwargs) -> RemoteProcedure:
    sig = inspect.signature(f)
    args = {x.name: kwargs[x.name] for _, x in sig.parameters.items()}
    return RemoteProcedure(f.__name__, args)


def prepare(f: str, **kwargs) -> RemoteProcedure:
    return RemoteProcedure(f, kwargs)


def send(f: IO, obj: Any):
    # TODO: add a random padding attribute the object so that length of request
    # can't leak info about what the request was.
    json.dump(obj, f)
    f.write("\n")
    f.flush()


def recv(f: IO) -> Any:
    # json.load(f) won't stop reading once a valid object is read; it'll just
    # wait for stream termination. So as a bit of a hack to get around this,
    # let's just read a line at a time.
    s = f.readline(1024 * 1024)  # 1MB ought to be enough for anybody
    return json.loads(s)


def call(f: IO, proc: RemoteProcedure) -> Any:
    query = {"name": proc.name, "args": proc.args}
    send(f, query)

    val = recv(f)
    if val["name"] != proc.name:
        raise ValueError(
            f"Remote gave us a response for {val['name']}, but we wanted {proc.name}"
        )

    if not val["ok"]:
        raise ValueError(f"RPC call failed: {val['msg']}")

    return val["vals"]


ok_msg = lambda name, vals: {"ok": True, "name": name, "vals": vals}
err_msg = lambda name, msg: {"ok": False, "name": name, "msg": msg}


def ret(f: IO, handlers: dict[str, Callable]):
    obj = recv(f)

    if obj["name"] not in handlers:
        send(f, err_msg(obj["name"], "No such command."))
        return

    cmd = handlers[obj["name"]]
    sig = inspect.signature(cmd)
    try:
        typecheck(sig, obj["args"])
        vals = cmd(**obj["args"])
        send(f, ok_msg(obj["name"], vals))
    except Exception as e:
        send(f, err_msg(obj["name"], {"msg": str(e)}))
        raise e


def typecheck(sig: inspect.Signature, val: dict[str, Any]):
    if len(sig.parameters.items()) != len(val):
        raise ValueError("Wrong number of arguments.")

    for _, π in sig.parameters.items():
        name = π.name
        τ = π.annotation
        if name not in val or type(val[name]) != τ:
            raise ValueError(f"Expected {name} to be a {τ}, got {type(val[name])}")


def genzip[T, U](a: T | Iterable[T], b: U | Iterable[U]) -> Iterable[Tuple[T, U]]:
    """This extends zip with trivial behavior on non-iterables."""
    a = a if isinstance(a, Iterable) else [a]
    b = b if isinstance(b, Iterable) else [b]
    return zip(a, b)
