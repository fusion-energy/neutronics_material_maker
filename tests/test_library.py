import neutronics_material_maker as nmm
import pytest


def test_every_material_says_where_it_is_from():
    """Or says that this is not known"""
    without = [
        name for name, entry in nmm.material_dict.items() if not entry.get("comment")
    ]
    assert without == []


def test_polyethylene_has_no_boron():
    plain = nmm.Material.from_library("polyethylene").openmc_material
    assert plain.get_elements() == ["C", "H"]
    assert plain.density == 0.93

    borated = nmm.Material.from_library("polyethylene_borated").openmc_material
    assert borated.get_mass_density("B10") + borated.get_mass_density(
        "B11"
    ) == pytest.approx(0.1, rel=1e-3)


def test_zircaloy_4_oxygen():
    """0.125 wt%, typical of the grade"""
    zircaloy = nmm.Material.from_library("zircaloy_4")
    assert zircaloy.elements["O"] == 0.00125
    assert sum(zircaloy.elements.values()) == pytest.approx(1)


@pytest.mark.parametrize("name, density", [("Zr5Pb3", 9.71), ("Zr5Pb4", 10.40)])
def test_zirconium_lead_densities(name, density):
    """2 formula units in the measured cells of 368.47 and 410.4 cubic angstrom"""
    material = nmm.Material.from_library(name).openmc_material
    assert material.density == pytest.approx(density, abs=0.01)


@pytest.mark.parametrize("name", ["DT_plasma", "DD_plasma"])
def test_plasmas_have_a_magnetic_confinement_density(name):
    """1e20 ions per m3"""
    plasma = nmm.Material.from_library(name).openmc_material
    per_barn_cm = sum(plasma.get_nuclide_atom_densities().values())
    assert per_barn_cm * 1e30 == pytest.approx(1e20, rel=0.01)


def test_nb3sn_density():
    """2 formula units in the measured cubic cell, 5.293 angstrom wide"""
    nb3sn = nmm.Material.from_library("Nb3Sn").openmc_material
    grams = 2 * (3 * 92.906 + 118.71) / 6.02214076e23
    assert nb3sn.density == pytest.approx(grams / 5.293e-8**3, rel=0.002)
