"""`tcat-spec`: the CLI, split out of tcat_coox/tools.py on 2026-09-08 by call graph --
every name here is reachable from this tool's registration and no other tool's.

The original tools.py docstring, for the record:

---

The three conforming commands this spoke provides.

    tcat-ingest-coox     --manifest <dataset.json>      -> canonical artifact
    tcat-calibrate-coox  --in RAW --in CAL              -> derived artifact
    tcat-fit-coox        --in CONC [--in CONC ...]      -> uncertainty ensemble

Each is checked black-box against the hub's declaration:

    tcat-conform tcat-fit-coox --as tcat-fit

The contract obligations -- exactly one artifact id on stdout, deterministic
ids, `--dry-run` that writes nothing, atomic commit, a provenance record -- are
carried by the SDK's `Tool`. What is left here is the three things only this
spoke knows: its flags, which of them enter the hash, and what to write.
"""

from __future__ import annotations
import argparse
import json
from pathlib import Path
from tcat_spec import __version__  # noqa: E402
from tcat_tool.sdk.contract import RunContext, Tool, ToolError, entry_point
from tcat_kinetics import mechanism as mech_mod
from tcat_kinetics._cli import _short_name  # noqa: F401

#: This repository, stamped into every record this tool writes (not hashed:
#: the identity is the source digest; this says where that source lives).
SPOKE = "tcat-spec"


def _spec_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument("--spec", required=True, metavar="PATH",
                   help="model-spec document to register (the boundary exception: "
                        "minting a specification's first id is what this does)")


#: Fields of a specification that describe it to a READER and do not change what
#: it computes. Everything not listed here enters the artifact id.
SPEC_PROSE = frozenset({
    "name", "description", "notes", "derivation", "derived_from",
    "reaction_system", "access_status", "license", "schema_version",
    "extensions", "$comment",
})


def _spec_hashed(args, params: dict) -> dict:
    """Hash the specification body itself.

    THE reason a mechanism can be an artifact at all. The id is a content hash of
    what the mechanism actually says, so two mechanisms differing in a single
    reversibility flag get different ids with nobody coordinating to make that
    true -- which is exactly what a curated name registry was there to guarantee,
    and could only guarantee by review.
    """
    out = dict(params)
    document = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    out.setdefault("spec_id", document.get("spec_id", "unknown"))
    # DENY-list the prose; hash everything else. This used to ALLOW-list six keys,
    # and `reactor` and `thermodynamics` were not among them -- so two committed
    # specs differing only in the reactor model had byte-identical hashed bodies
    # and were kept apart by their spec_id strings alone (CLAUDE.md fragile 50).
    # A new science block is hashed by default now; a new prose field has to be
    # added here, and forgetting to costs a re-hash rather than a collision.
    body = {k: v for k, v in document.items() if k not in SPEC_PROSE}
    out.setdefault("specification", body)
    return out


def _spec_name(args, _inputs) -> str:
    document = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    return _short_name(document.get("spec_id", "spec"))


def _spec(ctx: RunContext) -> None:
    path = Path(ctx.args.spec).resolve()
    document = json.loads(path.read_text(encoding="utf-8"))

    from tcat_data import validate_model_spec

    report = validate_model_spec(document)
    if not report.ok:
        raise ToolError(
            f"{path.name} is not a valid model specification:\n{report.render()}"
        )
    for warning in report.warnings:
        ctx.log(f"warning {warning}")

    # Parse it here as well as validate it. The schema says the document is
    # well formed; this says the mechanism is one this spoke can actually build,
    # and finding that out now beats finding out inside a fit.
    if document.get("family") == "microkinetic":
        parsed = mech_mod.from_document(document)
        ctx.log(parsed.describe())
        checked = mech_mod.validate_with_discopt(
            parsed, [1.0] * parsed.n_constants, 500.0
        )
        if not checked["ok"]:
            raise ToolError(
                "discopt-mkm rejects this mechanism (element or site balance): "
                + "; ".join(checked["errors"])
            )
        ctx.log(f"discopt-mkm validates it; {parsed.n_constants} free constants")

    # Stamp the artifact id into the committed copy, under extensions -- the
    # designated escape hatch, ignored by validation and NOT part of the hashed
    # body. Downstream documents (the model product) cite the mechanism by this
    # id; without the stamp they would have to reconstruct it from provenance,
    # which a document reader may not have access to.
    committed = dict(document)
    committed.setdefault("extensions", {})["artifact_id"] = ctx.artifact_id
    (ctx.workdir / "model-spec.json").write_text(
        json.dumps(committed, indent=2) + "\n", encoding="utf-8"
    )


SPEC = Tool(
    spoke=SPOKE,
    version=__version__,
    # The tcat-* libraries whose source is part of this tool's identity. Declared,
    # and a test asserts the declaration covers the measured import closure.
    libraries=("tcat_kinetics",),
    name="tcat-spec",
    prefix="spec",
    help="Register a model specification -- a mechanism -- as an artifact.",
    epilog=("The id is a content hash of the specification body, so two mechanisms\n"
            "cannot collide and neither needs anyone's approval to exist."),
    run=_spec,
    min_inputs=0,
    max_inputs=0,
    add_arguments=_spec_arguments,
    hashed_parameters=_spec_hashed,
    artifact_name=_spec_name,
    default_durability="durable",
    notes="tcat-campaign-coox. Validates against the standard and checks discopt "
          "can build the mechanism before committing it.",
)


spec_main = entry_point(SPEC)

