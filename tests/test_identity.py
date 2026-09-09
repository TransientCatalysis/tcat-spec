"""The tool declares every library it imports; the declaration is the identity."""

from tcat_tool.sdk.identity import import_closure

from tcat_spec.cli import SPEC


def test_the_tool_declares_every_tcat_library_it_imports():
    measured = import_closure("tcat_spec") - {"tcat_spec"}
    assert measured <= set(SPEC.libraries), (
        f"imported but not declared: {sorted(measured - set(SPEC.libraries))} -- an undeclared "
        "library is a behaviour change that never reaches the artifact id")


def test_nothing_is_declared_that_is_not_imported():
    measured = import_closure("tcat_spec") - {"tcat_spec"}
    assert set(SPEC.libraries) <= measured, sorted(set(SPEC.libraries) - measured)


def test_the_spoke_is_this_repository():
    assert SPEC.spoke == "tcat-spec"
