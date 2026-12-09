"""Scaffold sanity tests.

These tests exist to establish a green continuous integration baseline from
day one of the repository. They exercise only the package metadata exposed
by ``shiremoot_regulatory/__init__.py`` and verify that the import path is
clean; implementation-specific tests arrive with the first module commit
after the Priority #3 scope session.
"""

from __future__ import annotations


def test_package_imports_cleanly() -> None:
    """The package must import without raising, before any modules are added."""
    import shiremoot_regulatory

    assert shiremoot_regulatory is not None


def test_package_version_is_scaffold_string() -> None:
    """The scaffold version advertises its pre-implementation status explicitly."""
    import shiremoot_regulatory

    assert shiremoot_regulatory.__version__ == "0.0.1-scaffold"


def test_package_author_metadata_present() -> None:
    """Author and correspondence metadata is exposed at the package level."""
    import shiremoot_regulatory

    assert shiremoot_regulatory.__author__ == "Karan Sehgal"
    assert shiremoot_regulatory.__email__ == "K.Sehgal@kent.ac.uk"


def test_package_all_is_exported() -> None:
    """The ``__all__`` export list is explicit and contains the public metadata names."""
    import shiremoot_regulatory

    assert "__version__" in shiremoot_regulatory.__all__
    assert "__author__" in shiremoot_regulatory.__all__
    assert "__email__" in shiremoot_regulatory.__all__
