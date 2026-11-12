"""What enters a specification's id, and what cannot reach it.

The id is a content hash of the specification minus its top-level prose. These
tests plan ids with `--dry-run`'s own machinery (`Tool.plan`), so they check the
id a run would mint, without minting it.
"""

from __future__ import annotations

import copy
import json

import pytest

from tcat_spec import cli
from tcat_tool.sdk.contract import ToolError

DOCUMENT = {
    "schema_version": "0.9.0",
    "spec_id": "toy-two-step",
    "name": "A toy mechanism",
    "description": "Two steps, for hashing tests only.",
    "family": "microkinetic",
    "steps": [
        {"reaction": "CO + * <=> CO*", "reversible": True, "notes": "adsorption"},
        {"reaction": "CO* + O* -> CO2 + 2*", "reversible": False},
    ],
    "extensions": {"bands": [{"center_cm1": 2050.0}]},
}


def _plan(tmp_path, document, *params):
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    argv = ["--spec", str(path), "--dry-run", "--store", str(tmp_path / "store")]
    for p in params:
        argv += ["--param", p]
    args = cli.SPEC.build_parser().parse_args(argv)
    aid, _inputs, parameters = cli.SPEC.plan(args)
    return aid, parameters


def _edited(edit):
    document = copy.deepcopy(DOCUMENT)
    edit(document)
    return document


def test_a_top_level_prose_edit_keeps_the_id(tmp_path):
    base, _ = _plan(tmp_path, DOCUMENT)
    for edit in (lambda d: d.update(name="Renamed"),
                 lambda d: d.update(description="Reworded."),
                 lambda d: d.update(notes="A note added later.")):
        assert _plan(tmp_path, _edited(edit))[0] == base


def test_a_science_edit_moves_the_id(tmp_path):
    base, _ = _plan(tmp_path, DOCUMENT)
    flipped = _edited(lambda d: d["steps"][1].update(reversible=True))
    assert _plan(tmp_path, flipped)[0] != base


def test_an_edit_inside_extensions_moves_the_id(tmp_path):
    """Downstream tools read science from `extensions` (a band hypothesis's bands,
    a reduced specification's parameter lineage). Until this test it was prose, so
    two band hypotheses differing only in a band centre minted one id."""
    base, _ = _plan(tmp_path, DOCUMENT)
    moved = _edited(lambda d: d["extensions"]["bands"][0].update(center_cm1=2070.0))
    assert _plan(tmp_path, moved)[0] != base


def test_the_artifact_id_stamp_in_extensions_keeps_the_id(tmp_path):
    """The committed copy carries `extensions.artifact_id`; re-registering it must
    return the id it already carries, with or without other extensions."""
    for document in (DOCUMENT, {k: v for k, v in DOCUMENT.items() if k != "extensions"}):
        base, _ = _plan(tmp_path, document)
        stamped = copy.deepcopy(document)
        stamped.setdefault("extensions", {})["artifact_id"] = "spec-toy-2026-01-01-000000"
        assert _plan(tmp_path, stamped)[0] == base


def test_prose_nested_inside_a_science_block_is_hashed_by_design(tmp_path):
    """Only top-level prose is exempt; a step's `notes` travels with the step."""
    base, _ = _plan(tmp_path, DOCUMENT)
    noted = _edited(lambda d: d["steps"][0].update(notes="reworded"))
    assert _plan(tmp_path, noted)[0] != base


@pytest.mark.parametrize("param", [
    'specification={"steps": []}',
    "spec_id=another-name",
    "anything=1",
])
def test_no_param_can_reach_the_hash(tmp_path, param):
    """`--param specification=` used to REPLACE the hashed body through
    `setdefault`, so one id named a file it did not hash; any --param is refused."""
    with pytest.raises(ToolError, match="unknown parameter"):
        _plan(tmp_path, DOCUMENT, param)


def test_the_hashed_spec_id_is_the_documents(tmp_path):
    _aid, parameters = _plan(tmp_path, DOCUMENT)
    assert parameters["spec_id"] == "toy-two-step"
    assert "artifact_id" not in parameters["specification"].get("extensions", {})


def test_a_missing_discopt_mkm_is_a_named_refusal_with_the_install_line(tmp_path, monkeypatch):
    """discopt-mkm is GitHub-only, so it cannot be a declared dependency; without it
    the balance check must refuse by name instead of raising an ImportError."""
    from types import SimpleNamespace

    def missing(*_a, **_k):
        raise ModuleNotFoundError("No module named 'discopt'", name="discopt")

    monkeypatch.setattr(cli.mech_mod, "from_document", lambda d: SimpleNamespace(
        describe=lambda: "toy", n_constants=2))
    monkeypatch.setattr(cli.mech_mod, "validate_with_discopt", missing)
    monkeypatch.setattr("tcat_data.validate_model_spec",
                        lambda d: SimpleNamespace(ok=True, warnings=[], render=lambda: ""))
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(DOCUMENT), encoding="utf-8")
    ctx = SimpleNamespace(args=SimpleNamespace(spec=str(path)), log=lambda *_: None,
                          workdir=tmp_path, artifact_id="spec-x")
    with pytest.raises(ToolError, match="discopt-mkm is not installed.*pip install"):
        cli._spec(ctx)
