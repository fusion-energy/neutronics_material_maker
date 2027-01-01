import json
from pathlib import Path

import openmc
import neutronics_material_maker as nmm
import pytest

DATA = Path(nmm.__file__).parent / "data"


def test_every_material_says_where_it_is_from():
    without = [
        (library, name)
        for library in nmm.AvailableLibraries()
        for name, entry in nmm.AvailableMaterials(library).items()
        if not entry.get("comment") or "not known" in entry["comment"]
    ]
    assert without == []


def test_borated_heavy_concrete():
    """3.6 g/cm3 with 0.42 wt% boron and the traces that decide the activation"""
    concrete = nmm.Material.from_library("concrete_boronated_heavy", library="nmm")
    material = concrete.openmc_material
    assert material.get_mass_density() == pytest.approx(3.6)
    assert material.get_mass_density("B10") + material.get_mass_density(
        "B11"
    ) == pytest.approx(3.6 * 0.00418, rel=1e-3)
    assert {"Co59", "Ta181", "Eu151"} <= set(material.get_nuclides())


def test_polyethylene_has_no_boron():
    plain = nmm.Material.from_library("polyethylene", library="nmm").openmc_material
    assert plain.get_elements() == ["C", "H"]
    assert plain.density == 0.93

    borated = nmm.Material.from_library(
        "polyethylene_borated", library="nmm"
    ).openmc_material
    assert borated.get_mass_density("B10") + borated.get_mass_density(
        "B11"
    ) == pytest.approx(0.1, rel=1e-3)


def test_zircaloy_4_oxygen():
    """0.125 wt%, typical of the grade"""
    zircaloy = nmm.Material.from_library("zircaloy_4", library="nmm")
    assert zircaloy.elements["O"] == 0.00125
    assert sum(zircaloy.elements.values()) == pytest.approx(1)


@pytest.mark.parametrize("name, density", [("Zr5Pb3", 9.71), ("Zr5Pb4", 10.40)])
def test_zirconium_lead_densities(name, density):
    """2 formula units in the measured cells of 368.47 and 410.4 cubic angstrom"""
    material = nmm.Material.from_library(name, library="nmm").openmc_material
    assert material.density == pytest.approx(density, abs=0.01)


@pytest.mark.parametrize("name", ["DT_plasma", "DD_plasma"])
def test_plasmas_have_a_magnetic_confinement_density(name):
    """1e20 ions per m3"""
    plasma = nmm.Material.from_library(name, library="nmm").openmc_material
    per_barn_cm = sum(plasma.get_nuclide_atom_densities().values())
    assert per_barn_cm * 1e30 == pytest.approx(1e20, rel=0.01)


def test_nb3sn_density():
    """2 formula units in the measured cubic cell, 5.293 angstrom wide"""
    nb3sn = nmm.Material.from_library("Nb3Sn", library="nmm").openmc_material
    grams = 2 * (3 * 92.906 + 118.71) / 6.02214076e23
    assert nb3sn.density == pytest.approx(grams / 5.293e-8**3, rel=0.002)


@pytest.mark.parametrize(
    "name, density",
    [
        ("Li4SiO4", 2.393),
        ("Li2SiO3", 2.532),
        ("Li2ZrO3", 4.159),
        ("Li2TiO3", 3.414),
        ("Li8PbO6", 4.297),
    ],
)
def test_lithium_ceramic_densities(name, density):
    """From their measured unit cells, with natural and with enriched lithium"""
    natural = nmm.Material.from_library(name, library="nmm").openmc_material
    assert natural.density == pytest.approx(density, abs=0.001)

    enriched = nmm.Material.from_library(name, library="nmm", enrichment=90)
    assert enriched.openmc_material.density < natural.density


@pytest.mark.parametrize("name", ["P91", "SST91"])
def test_grade_91_steels_are_within_the_grade(name):
    """ranges of ASTM grade 91 in weight percent"""
    steel = nmm.Material.from_library(name, library="nmm").openmc_material
    ranges = {
        "C": (0.08, 0.12),
        "Cr": (8.0, 9.5),
        "Mo": (0.85, 1.05),
        "V": (0.18, 0.25),
        "Nb": (0.06, 0.10),
        "Mn": (0.30, 0.60),
        "Si": (0.20, 0.50),
    }
    for element, (low, high) in ranges.items():
        isotopes = [
            n for n in steel.get_nuclides() if n.rstrip("0123456789") == element
        ]
        grams = sum(steel.get_mass_density(isotope) for isotope in isotopes)
        assert low <= 100 * grams / steel.density <= high, element


def test_names_have_no_stray_spaces():
    names = [
        name for path in DATA.rglob("*.json") for name in json.loads(path.read_text())
    ]
    assert len(names) > 411
    assert [name for name in names if name != " ".join(name.split())] == []


def test_pnnl_lyso_is_doped_with_cerium():
    """density and atom fractions of entry 206 of PNNL-15870 Rev. 2"""
    (path,) = DATA.rglob("pnnl_materials.json")
    pnnl = json.loads(path.read_text())
    assert len(pnnl) == 411
    lyso = pnnl["Lutetium Yttrium OxyorthoSilicate: 0.5 atom% Cerium (LYSO)"]
    assert lyso["density"] == 7.25
    assert lyso["elements"]["Ce"] == 0.005
    assert sum(lyso["elements"].values()) == pytest.approx(1, abs=1e-4)


def test_materials_with_impurities_only_add_impurities():
    """The base metal, which comes first, makes up the balance"""
    materials = nmm.AvailableMaterials("nmm")
    pairs = [name for name in materials if f"{name}-with-impurities" in materials]
    assert len(pairs) == 5
    for name in pairs:
        pure, impure = materials[name], materials[f"{name}-with-impurities"]
        assert pure["density"] == impure["density"]
        assert sum(pure["elements"].values()) == pytest.approx(1, abs=1e-6)
        assert sum(impure["elements"].values()) == pytest.approx(1, abs=1e-6)
        assert len(pure["elements"]) < len(impure["elements"])
        for element, fraction in list(pure["elements"].items())[1:]:
            assert impure["elements"][element] == fraction


def test_pb_17li_is_17_atom_percent_lithium():
    lead_lithium = nmm.Material.from_library("Pb-17Li", library="nmm").openmc_material
    atoms = lead_lithium.get_nuclide_atom_densities()
    lithium = atoms["Li6"] + atoms["Li7"]
    assert lithium / sum(atoms.values()) == pytest.approx(0.17)

    enriched = nmm.Material.from_library("Pb-17Li", library="nmm", enrichment=90)
    atoms = enriched.openmc_material.get_nuclide_atom_densities()
    assert atoms["Li6"] / (atoms["Li6"] + atoms["Li7"]) == pytest.approx(0.9)


def test_natural_uranium_has_the_natural_abundances():
    """The PNNL report lists its isotopes, with older abundances"""
    uranium = nmm.Material.from_library("Uranium, Natural (NU)", library="pnnl")
    fractions = {n.name: n.percent for n in uranium.openmc_material.nuclides}
    assert fractions == {
        name: pytest.approx(openmc.data.NATURAL_ABUNDANCE[name])
        for name in ("U234", "U235", "U238")
    }


def test_pnnl_entries_have_the_number_and_formula_of_the_report():
    entries = nmm.AvailableMaterials("pnnl")
    assert [entry["number"] for entry in entries.values()] == list(range(1, 412))
    assert sum("formula" in entry for entry in entries.values()) == 227
    assert entries["Water, Liquid"]["formula"] == "H2O"
