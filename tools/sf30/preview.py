"""Compare public and trusted redirected previews with distinct SF-30B vectors.

This checks stream content only. It cannot attest to execution or consent.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

SHARED = Path(__file__).resolve().parents[2] / "docs/bootstrap/m15-shared"


@dataclass(frozen=True)
class Streams:
    status: int
    stdout: bytes
    stderr: bytes


def _pin(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


PINS = {
    "inventory": "3932511cc96af42e97cea43ec2d19b6d232c94e05afad56156752f567d534cb9",
    "unresolved": "850d2f956f6eb922264706cb7f1bed3d1775d41ffed206d2b8fb4187bf590c97",
    "onboarding": "7074efd70c4ee55509c25d34e91e5caf24f06563a7cf483b6dbb9d06e16bcbfe",
    "review-plan": "21cfb666416056e276c3da8538b76c66d34d5afe87dded36aff710886e1d2f4c",
}


def _fixture(name):
    raw = (SHARED / (name + ".json")).read_bytes()
    if sha256(raw).hexdigest() != PINS[name]:
        raise ValueError("unverified reference fixture")
    return json.loads(raw, object_pairs_hook=_unique)


def reference(layout, choice):
    """Reproduce the reviewed and deferred SF-27 vectors, never a live plan."""
    if layout not in ("parent", "independent") or choice not in (None, "pnpm"):
        raise ValueError("unsupported preview vector")
    plan = _fixture("review-plan")
    if plan.pop("planDigest") != _pin(plan):
        raise ValueError("invalid reference digest")
    plan["layout"] = layout
    if choice is None:
        # SF-27-32 withholds proposed bytes until the web conflict is resolved.
        web = next(d for d in plan["decisions"] if d["repository"] == "demo/app")
        web.update(configured=None, effective=None, reason="conflict")
        plan.update(outcome="needs_decision", changes=[], inputsDigest=_pin({
            "inventory": _fixture("inventory"),
            "resolution": _fixture("unresolved"),
            "pin": _fixture("onboarding")["pin"],
        }))
    return dict(plan, planDigest=_pin(plan))


def _summary(plan):
    lines = [f"Preview only   {plan['workspace']}   {plan['outcome']}"]
    for change in plan["changes"]:
        lines.append(f"{change['action']} {change['path']} ({change['reason']})")
    for decision in plan["decisions"]:
        lines.append(f"{decision['repository']} {decision['componentDigest']}   "
                     f"{decision['effective'] or 'unset'} ({decision['reason']})")
    ready = plan["readiness"]
    lines.append(f"Local {ready['local']}   Deployment {ready['deployment']}")
    return ("\n".join(lines) + "\n").encode()


def matches(layout, choice, text: Streams, machine: Streams) -> bool:
    """Compare both channels to an independent expectation without echoing input."""
    expected = reference(layout, choice)
    status = 5 if choice is None else 0
    if any(type(c.status) is not int or c.status != status or c.stderr or len(c.stdout) > 65536
           for c in (text, machine)):
        return False
    summary = _summary(expected)
    if not text.stdout.startswith(summary):
        return False
    for raw in (machine.stdout, text.stdout[len(summary):]):
        if not raw.endswith(b"\n") or raw.count(b"\n") != 1 or b"\r" in raw:
            return False
        try:
            plan = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        except (ValueError, RecursionError):
            return False
        if plan != expected:
            return False
    return True


def public_reference(layout):
    """Derive the unresolved built-in vector without copying candidate output."""
    plan = reference(layout, None)
    del plan["planDigest"]
    policy = _pin({"version": "1", "allowed": ["bun", "npm", "pnpm", "yarn"]})
    resolution = _fixture("unresolved")
    web, = (d for d in resolution["decisions"] if d["conflict"])
    if web["rules"] != [resolution["policyDigest"] + "#/allowed"]:
        raise ValueError("unexpected policy provenance")
    web["rules"] = [policy + "#/allowed"]
    resolution["policyDigest"] = policy
    plan.update(policyDigest=policy, readiness={"local": "unknown", "deployment": "unknown"},
                inputsDigest=_pin({"inventory": _fixture("inventory"), "resolution": resolution,
                                   "pin": _fixture("onboarding")["pin"]}))
    return dict(plan, planDigest=_pin(plan))


def public_bytes(layout):
    plan = public_reference(layout)
    wire = json.dumps(plan, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    return _summary(plan) + wire, wire


def matches_public(layout, text: Streams, machine: Streams) -> bool:
    plain, wire = public_bytes(layout)
    return (all(type(s.status) is int and s.status == 5 and s.stderr == b""
                for s in (text, machine))
            and machine.stdout == wire and text.stdout == plain)
