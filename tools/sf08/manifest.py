"""Check synthetic D23 release manifests. No eligibility or promotion decisions."""
from enum import Enum
from functools import cache
import json
from pathlib import Path

from jsonschema import Draft202012Validator

SPEC = Path(__file__).resolve().parents[2] / "docs/bootstrap/sf-08"


class Policy(Enum):
    HISTORICAL = "release-manifest.schema.json"
    BINDRUNE = "release-manifest.v1alpha2.schema.json"


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def _invalid_number(value):
    raise ValueError(f"expected integer, got {value}")


@cache
def _validator(policy):
    schema = json.loads((SPEC / policy.value).read_text(encoding="utf-8"),
                        object_pairs_hook=_unique)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def validate(raw: bytes, *, policy: Policy, targets: tuple[str, ...]) -> None:
    """Require a policy and ordered targets selected outside the submitted manifest."""
    if not isinstance(policy, Policy):
        raise ValueError("unknown release policy")
    if not raw.endswith(b"}\n"):
        raise ValueError("expected one final LF after the manifest object")
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                     parse_float=_invalid_number, parse_constant=_invalid_number)
    _validator(policy).validate(doc)
    product = "bindrune" if policy is Policy.BINDRUNE else "thingstead-forge"
    for item in doc["artifacts"]:
        suffix = item["kind"]
        if suffix == "binary":
            suffix = f"{item['os']}_{item['architecture']}"
        if item["filename"] != f"{product}_{doc['version']}_{suffix}.tar.gz":
            raise ValueError("archive name does not match release identity")
    actual = tuple(f"{item['os']}/{item['architecture']}" for item in doc["artifacts"]
                   if item["kind"] == "binary")
    if actual != targets:
        raise ValueError("archive targets differ from trusted selection")


def check_examples():
    """Keep the two published example shapes distinct even if both validate."""
    linux = ("linux/amd64",)
    for name, expected in (("linux", linux), ("linux-macos", linux + ("darwin/arm64",))):
        raw = (SPEC / "examples/v1alpha2" / f"{name}.json").read_bytes()
        validate(raw, policy=Policy.BINDRUNE, targets=expected)
    print("Validated two synthetic Bindrune v1alpha2 release manifests.")
