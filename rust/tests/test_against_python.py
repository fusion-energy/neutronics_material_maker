"""Checks that the Rust crate and the Python package make the same materials.

This is not with the tests of the Python package, as it needs cargo. Run it with
"pytest rust/tests/test_against_python.py".
"""

import json
import subprocess
import warnings
from pathlib import Path

import openmc
import pytest

import neutronics_material_maker as nmm

TEMPERATURES = (293.15, 573.15, 900.0, 1500.0)
PRESSURES = (1e5, 8e6, 15.5e6)


def every_case():
    for library in nmm.AvailableLibraries():
        for name, entry in nmm.AvailableMaterials(library).items():
            density = entry.get("density")
            conditions = [{}]
            if isinstance(density, dict):
                conditions += [{"temperature": t} for t in TEMPERATURES]
            if isinstance(density, dict) and "equation_of_state" in density:
                conditions += [
                    {"temperature": t, "pressure": p}
                    for t in TEMPERATURES
                    for p in PRESSURES
                ]
            if "enrichment_target" in entry:
                conditions += [{**c, "enrichment": 60} for c in conditions]
            for condition in conditions:
                yield {"library": library, "name": name, **condition}


def isotopes(composition, percent_type):
    """The atom fraction of each isotope"""
    material = openmc.Material()
    for name, amount in composition:
        if name[-1].isdigit():
            material.add_nuclide(name, amount, percent_type)
        else:
            material.add_element(name, amount, percent_type)
    return atom_fractions(material)


def atom_fractions(material):
    atoms = {}
    for name, amount, percent_type in material.nuclides:
        if percent_type == "wo":
            amount /= openmc.data.atomic_mass(name)
        atoms[name] = atoms.get(name, 0) + amount
    total = sum(atoms.values())
    return {name: amount / total for name, amount in atoms.items()}


@pytest.fixture(scope="module")
def masses():
    masses = {name: openmc.data.atomic_mass(name) for name in nmm.NATURAL_ABUNDANCE}
    for element in openmc.data.ELEMENT_SYMBOL.values():
        try:
            masses[element] = openmc.data.atomic_weight(element)
        except ValueError:  # it has no natural isotopes
            pass
    return masses


@pytest.fixture(scope="module")
def rust(masses):
    cases = list(every_case())
    result = subprocess.run(
        ["cargo", "run", "--quiet", "--release", "--example", "materials"],
        cwd=Path(__file__).parents[2],
        input=json.dumps({"masses": masses, "cases": cases}),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    output = json.loads(result.stdout)
    assert len(output["materials"]) == len(cases)
    return output["names"], list(zip(cases, output["materials"]))


def test_the_same_names_in_the_same_order(rust):
    names, _ = rust
    assert names == {
        library: list(nmm.AvailableMaterials(library))
        for library in nmm.AvailableLibraries()
    }


def test_the_same_materials(rust, monkeypatch):
    # OpenMC only uses the isotopes in this file, if it is set
    monkeypatch.delenv("OPENMC_CROSS_SECTIONS", raising=False)
    _, results = rust
    made = failed = 0
    for case, found in results:
        condition = {k: v for k, v in case.items() if k not in ("library", "name")}
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                python = nmm.Material.from_library(
                    case["name"], case["library"], **condition
                )
                material = python.openmc_material
            except ValueError as error:
                assert "error" in found, f"{case}: only Python fails, with {error}"
                failed += 1
                continue
        assert "error" not in found, f"{case}: only Rust fails, with {found}"
        made += 1

        density = material.density * {"g/cm3": 1, "kg/m3": 1e-3}[material.density_units]
        assert found["density"] == pytest.approx(density, rel=1e-9), case
        extrapolated = any("extrapolated" in str(w.message) for w in caught)
        assert (found["warning"] is not None) == extrapolated, case
        assert found["comment"] == python.comment
        composition = isotopes(found["composition"], found["percent_type"])
        assert composition == pytest.approx(atom_fractions(material), rel=1e-9), case

    # both have to be tested
    assert made > 500
    assert failed > 10
    print(f"{made} materials are the same, and {failed} are errors in both")
