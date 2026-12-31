import sys
import warnings

import neutronics_material_maker as nmm
import pytest
from neutronics_material_maker.fluids import FLUIDS, fluid_density, fluid_pressure

COOLPROP_NAMES = {
    "water": "Water",
    "heavy water": "HeavyWater",
    "helium": "Helium",
    "carbon dioxide": "CO2",
    "nitrogen": "Nitrogen",
    "argon": "Argon",
    "xenon": "Xenon",
}
COOLANTS = ["He", "H2O", "D2O", "CO2", "nitrogen", "argon", "xenon"]


@pytest.mark.parametrize(
    "temperature, density, pressure_in_mpa",
    [
        (300, 996.5560, 0.0992418352),
        (300, 1005.308, 20.0022515),
        (300, 1188.202, 700.004704),
        (500, 0.4350000, 0.0999679423),
        (500, 838.0250, 10.0003858),
        (647, 358.0000, 22.0384756),
        (900, 0.2410000, 0.100062559),
        (900, 870.7690, 700.000006),
    ],
)
def test_water_matches_the_iapws_check_values(temperature, density, pressure_in_mpa):
    """Table 7 of the IAPWS release R6-95(2018)"""
    pressure = fluid_pressure("water", density, temperature) / 1e6
    assert pressure == pytest.approx(pressure_in_mpa, rel=1e-8)


@pytest.mark.parametrize(
    "temperature, density_in_mol_per_l, pressure_in_mpa",
    [
        (4, 40, 1.593262),
        (4, 2, 0.0554523),
        (10, 50, 12.65519),
        (10, 2, 0.1588571),
        (300, 25, 85.769640),
        (300, 1, 2.524130),
    ],
)
def test_helium_matches_the_nist_check_values(
    temperature, density_in_mol_per_l, pressure_in_mpa
):
    """Table 3 of NIST IR 8474"""
    pressure = fluid_pressure("helium", density_in_mol_per_l * 4.002602, temperature)
    assert pressure / 1e6 == pytest.approx(pressure_in_mpa, rel=1e-6)


@pytest.mark.parametrize("name", FLUIDS)
def test_densities_match_coolprop(name):
    """Liquid, gas and supercritical, and both sides of the boiling pressure.

    CoolProp is one of the test dependencies, so this fails without it instead
    of being skipped.
    """
    from CoolProp.CoolProp import PropsSI

    other = COOLPROP_NAMES[name]
    fluid = FLUIDS[name]

    states = [
        (temperature, pressure)
        for temperature in (293.15, 323.15, 373.15, 473.15, 573.15, 623.15, 700)
        for pressure in (1e4, 1e5, 1e6, 3e6, 5e6, 8e6, 10e6, 15.5e6, 22e6, 30e6)
    ]
    lowest, highest = fluid["min_temperature"], fluid["critical_temperature"]
    for fraction in (0.1, 0.3, 0.6, 0.9, 0.99):
        temperature = lowest + fraction * (highest - lowest)
        boiling = PropsSI("P", "T", temperature, "Q", 0, other)
        states += [(temperature, boiling * x) for x in (0.5, 0.99, 1.01, 2, 20)]

    for temperature, pressure in states:
        assert fluid_density(name, temperature, pressure) == pytest.approx(
            PropsSI("D", "T", temperature, "P", pressure, other), rel=1e-5
        ), f"{name} at {temperature} K and {pressure} Pa"


def test_boiling_is_an_error():
    with pytest.raises(ValueError, match="water boils at 373.15 K"):
        fluid_density("water", 373.15, 101325)
    assert fluid_density("water", 372, 101325) == pytest.approx(959.2, abs=0.1)
    assert fluid_density("water", 374, 101325) == pytest.approx(0.596, abs=0.001)


def test_conditions_out_of_range():
    with pytest.raises(ValueError, match="below 273.16 K"):
        fluid_density("water", 250, 1e5)
    with pytest.raises(ValueError, match="greater than 0"):
        fluid_density("water", 300, 0)
    with pytest.raises(ValueError, match="no fluid named wine"):
        fluid_density("wine", 300, 1e5)
    with pytest.warns(UserWarning, match="extrapolated"):
        fluid_density("argon", 900, 1e5)


def test_coolants_do_not_need_coolprop(monkeypatch):
    # None makes any import of CoolProp fail
    monkeypatch.setitem(sys.modules, "CoolProp", None)
    monkeypatch.setitem(sys.modules, "CoolProp.CoolProp", None)
    for name in COOLANTS:
        material = nmm.Material.from_library(
            name, library="nmm", temperature=573.15, pressure=8e6
        )
        assert material.openmc_material.density > 0


def test_density_units():
    """Helium is in kg/m3 and the other coolants in g/cm3"""
    helium = nmm.Material.from_library(
        "He", library="nmm", temperature=673.15, pressure=8e6
    )
    assert helium.openmc_material.density_units == "kg/m3"
    assert helium.openmc_material.density == pytest.approx(5.64, abs=0.01)

    water = nmm.Material.from_library(
        "H2O", library="nmm", temperature=573.15, pressure=15.5e6
    )
    assert water.openmc_material.density_units == "g/cm3"
    assert water.openmc_material.density == pytest.approx(0.7265, abs=0.0005)

    with pytest.raises(ValueError, match="density_unit"):
        nmm.Material.from_library(
            "H2O",
            library="nmm",
            temperature=573.15,
            pressure=15.5e6,
            density_unit="atom/b-cm",
        ).openmc_material


def test_heavy_water_density():
    """1.1 unless the temperature and pressure are given"""
    assert (
        nmm.Material.from_library("D2O", library="nmm").openmc_material.density == 1.1
    )

    hot = nmm.Material.from_library(
        "D2O", library="nmm", temperature=573.15, pressure=15.5e6
    )
    assert hot.openmc_material.density == pytest.approx(0.801, abs=0.001)

    with pytest.raises(ValueError, match="pressure is needed"):
        nmm.Material.from_library(
            "D2O", library="nmm", temperature=573.15
        ).openmc_material


@pytest.mark.parametrize(
    "name, density",
    [
        ("Pb", lambda t: 10.678 - 13.174e-4 * (t - 600.6)),
        ("Pb842Li158", lambda t: 99.90 * (0.1 - 16.8e-6 * (t - 273.15))),
        ("lithium-lead", lambda t: 99.90 * (0.1 - 16.8e-6 * (t - 273.15))),
        ("FLiBe", lambda t: 2.214 - 4.2e-4 * (t - 273.15)),
        ("Li", lambda t: 0.515 - 1.01e-4 * (t - 273.15 - 200)),
        ("Pb-17Li", lambda t: 10.52035 - 1.19051e-3 * t),
        ("FLiNaK", lambda t: 2.5793 - 6.24e-4 * t),
        ("FLiNaBe", lambda t: 2.43585 - 4.5e-4 * t),
    ],
)
def test_linear_densities(name, density):
    for temperature in (500, 600, 800):
        material = nmm.Material.from_library(
            name, library="nmm", temperature=temperature
        )
        assert material.openmc_material.density == pytest.approx(
            density(temperature), rel=1e-12
        )


@pytest.mark.parametrize("name", ["Pb", "Pb842Li158", "lithium-lead", "FLiBe", "Li"])
def test_linear_densities_need_a_temperature(name):
    with pytest.raises(ValueError, match="temperature is needed"):
        nmm.Material.from_library(name, library="nmm").openmc_material


@pytest.mark.parametrize(
    "name, density", [("Pb-17Li", 9.84), ("FLiNaK", 2.1), ("FLiNaBe", 2.05)]
)
def test_linear_densities_with_a_default(name, density):
    """The pressure makes no difference to them"""
    for pressure in (None, 5e6):
        material = nmm.Material.from_library(name, library="nmm", pressure=pressure)
        assert material.openmc_material.density == density


BREEDERS = [
    name
    for name, entry in nmm.AvailableMaterials("nmm").items()
    if entry.get("enrichment_target") == "Li6"
]


@pytest.mark.parametrize("name", BREEDERS)
def test_enrichment_changes_the_mass_but_not_the_number_of_atoms(name):
    """Li6 and Li7 atoms take up the same space"""
    natural, enriched = [
        nmm.Material.from_library(
            name, library="nmm", temperature=900, enrichment=enrichment
        ).openmc_material
        for enrichment in (None, 90)
    ]
    assert enriched.density < natural.density
    atoms, enriched_atoms = [
        sum(material.get_nuclide_atom_densities().values())
        for material in (natural, enriched)
    ]
    assert enriched_atoms == pytest.approx(atoms, rel=1e-6)


def test_every_lithium_breeder_is_enrichable():
    assert len(BREEDERS) == 12


def test_density_of_enriched_lithium():
    """Pure Li6 has 6.015 / 6.94 of the density of natural lithium"""
    densities = [
        nmm.Material.from_library(
            "Li", library="nmm", temperature=600, enrichment=enrichment
        ).openmc_material.density
        for enrichment in (None, 100)
    ]
    assert densities[1] / densities[0] == pytest.approx(6.0151 / 6.94, rel=1e-3)


def test_enrichment_is_only_applied_to_the_density_once():
    material = nmm.Material.from_library(
        "FLiBe", library="nmm", temperature=900, enrichment=90
    )
    assert material.openmc_material.density == material.openmc_material.density


def test_a_density_that_is_given_is_not_changed_by_enrichment():
    material = nmm.Material.from_library(
        "FLiBe", library="nmm", density=1.9, enrichment=90
    )
    assert material.openmc_material.density == 1.9


@pytest.mark.parametrize(
    "name, lowest, highest",
    [
        ("Pb", 600.6, 2022),
        ("Pb842Li158", 513.15, 623.15),
        ("lithium-lead", 513.15, 623.15),
        ("FLiBe", 731.15, 1073.15),
        ("Li", 473.15, 1873.15),
        ("Pb-17Li", 508, 880),
        ("FLiNaK", 933, 1170),
        ("FLiNaBe", 800, 1025),
    ],
)
def test_linear_densities_warn_outside_their_range(name, lowest, highest):
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        for temperature in (lowest, highest):
            nmm.Material.from_library(
                name, library="nmm", temperature=temperature
            ).openmc_material
    for temperature in (lowest - 1, highest + 1):
        with pytest.warns(UserWarning, match=f"{name} is made for {lowest} to"):
            nmm.Material.from_library(
                name, library="nmm", temperature=temperature
            ).openmc_material


def test_density_dictionary_needs_one_kind_of_density():
    for density in ({}, {"equation_of_state": "water", "linear": {}}):
        with pytest.raises(ValueError, match="needs either"):
            nmm.Material(
                name="test", elements={"H": 1}, percent_type="ao", density=density
            )
