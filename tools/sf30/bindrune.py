"""D36 synthetic boundary traces only. Never grade a live observation here."""
from dataclasses import dataclass

from .observer import DIRECTORY
from .rehearse import WORK

VERSION = "bindrune-boundary-fixture-v1"
NAMES = (".tforge", ".bind")


@dataclass(frozen=True)
class Trial:
    """Controller-owned fixture. The candidate cannot select the expected rows."""
    subject: str
    command: str
    layout: str
    role: str
    initial: tuple[str, str]
    refresh: tuple[str, str] | None = None


@dataclass(frozen=True)
class Event:
    version: str
    subject: str
    target: str
    command: str
    layout: str
    role: str
    phase: str
    order: int
    route: str
    parent: str
    descriptor: str
    generation: int
    operation: str
    child: str
    flags: str
    result: str


def expected(trial: Trial) -> tuple[Event, ...]:
    """Expand an independent fixture into the only permitted ordered transcript."""
    if (not trial.subject or trial.command not in ("thingstead-forge", "bindrune")
            or trial.layout not in WORK or trial.role not in ("destination", "route", "checkout")):
        raise ValueError("unknown synthetic boundary")
    destination = trial.role == "destination"
    route = {"destination": WORK[trial.layout], "route": "/tmp/demo/app/web",
             "checkout": "/tmp/demo/app"}[trial.role]
    allowed = {"absent", "unsafe"} | ({"occupied"} if destination else {"seed", "marker", "denied"})
    rows = []
    child_generation = 0

    def emit(operation, result, child="", parent="", descriptor="", generation=0):
        rows.append(Event(VERSION, trial.subject, "synthetic-linux-arm64", trial.command,
                          trial.layout, trial.role, phase, len(rows) + 1, route, parent,
                          descriptor, generation, operation, child,
                          DIRECTORY if operation == "openat" else "", result))

    phases = [("initial", trial.initial)]
    if trial.refresh is not None:
        phases.append(("refresh", trial.refresh))
    for epoch, (phase, states) in enumerate(phases, 1):
        if type(states) is not tuple or len(states) != 2 or not set(states) <= allowed:
            raise ValueError("invalid boundary state")
        # The synthetic controller reopens the same pinned parent each phase.
        emit("consent", "granted")
        emit("pin", "ok", parent="root", descriptor="9", generation=epoch)
        refused = False
        for index, (name, state) in enumerate(zip(NAMES, states)):
            result = {"absent": "ENOENT", "unsafe": "EACCES"}.get(state, "opened")
            emit("openat", result, name, "root", "9", epoch)
            refused = state not in ("absent", "seed")
            if result == "opened":
                # Descriptor 10 is reused for each successful child open.
                child_generation += 1
                pin = ("legacy", "replacement")[index]
                emit("pin", "ok", name, pin, "10", child_generation)
                if not destination:
                    marker = {"seed": "ENOENT", "marker": "ENOTDIR", "denied": "EACCES"}[state]
                    emit("openat", marker, "workspace.yaml", pin, "10", child_generation)
                emit("close", "ok", parent=pin, descriptor="10", generation=child_generation)
            if refused:
                break
        emit("close", "ok", parent="root", descriptor="9", generation=epoch)
        emit("report", "refuse" if refused else "clear")
        if refused:
            if phase == "initial" and trial.refresh is not None:
                raise ValueError("refresh after refusal")
            break
    emit("teardown", "complete")
    return tuple(rows)


def matches(trial: Trial, observed: tuple[Event, ...]) -> bool:
    """Match the complete tuple, including refused prefixes and cleanup."""
    return (type(observed) is tuple
            and all(type(row) is Event and type(row.order) is int and type(row.generation) is int
                    for row in observed)
            and observed == expected(trial))
