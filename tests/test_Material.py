#!/usr/bin/env python3

__author__ = "neutronics material maker development team"


import json
import re
import unittest

import neutronics_material_maker as nmm
import pytest


class test_object_properties(unittest.TestCase):
    def test_error_raised_when_enrichment_and_enrichment_target(self):
        def error_raised_correctly():
            test_material = nmm.Material.from_library(
                name="WC", library="nmm", enrichment=90, enrichment_target=None
            )
            test_material.openmc_material

        self.assertRaises(ValueError, error_raised_correctly)

    def test_temperature_to_neutronics_code_openmc(self):
        """Creates a material with a temperature and check that this can be
        selectivly propagated to the openmc_material and that the density
        remains unchanged"""

        test_mat = nmm.Material.from_library(
            "FLiBe", library="nmm", temperature=80, pressure=1
        )

        assert test_mat.temperature == 80
        assert test_mat.openmc_material.temperature == 80

        test_mat_2 = nmm.Material.from_library(
            name="FLiBe",
            library="nmm",
            temperature=80,
            pressure=1,
            temperature_to_neutronics_code=False,
        )

        assert test_mat_2.temperature == 80
        assert test_mat_2.openmc_material.temperature is None
        assert test_mat.openmc_material.density == test_mat_2.openmc_material.density

    def test_temperature_to_neutronics_code_serpent(self):
        """Creates a material with a temperature and check that this can be
        selectivly propagated to the serpent_material and that the density
        remains unchanged"""

        test_mat = nmm.Material.from_library(
            name="FLiBe", library="nmm", temperature=180, pressure=2
        )

        assert test_mat.temperature == 180
        assert test_mat.openmc_material.temperature == 180
        assert test_mat.serpent_material.split("\n")[0].endswith(" tmp 180")

        test_mat_2 = nmm.Material.from_library(
            name="FLiBe",
            library="nmm",
            temperature=180,
            pressure=1,
            temperature_to_neutronics_code=False,
        )

        assert test_mat_2.temperature == 180
        assert test_mat_2.openmc_material.temperature is None
        assert test_mat_2.serpent_material.split("\n")[0].endswith(" tmp 180") is False
        assert test_mat.openmc_material.density == test_mat_2.openmc_material.density

    def test_density_of_material_is_set_from_equation(self):
        test_mat = nmm.Material.from_library(
            "FLiBe", library="nmm", temperature=80, pressure=1
        )
        assert test_mat.density is not None

    def test_density_of_material_is_set_from_crystal(self):
        test_mat = nmm.Material.from_library("Li4SiO4", library="nmm")
        assert test_mat.density is not None

    def test_density_of_material_is_set(self):
        test_mat = nmm.Material.from_library("eurofer", library="nmm")
        assert test_mat.density is not None

    def test_material_from_elements(self):
        test_mat = nmm.Material(
            name="test",
            elements={"Li": 0.4, "Zr": 0.6},
            percent_type="ao",
            density=1,
            density_unit="g/cm3",
        )
        test_mat.openmc_material
        assert "Li6" in test_mat.openmc_material.get_nuclides()
        assert "Li7" in test_mat.openmc_material.get_nuclides()

    def test_material_from_isotopes(self):
        test_mat = nmm.Material(
            name="test",
            isotopes={"Li6": 0.4, "Li7": 0.6},
            percent_type="ao",
            density=1,
            density_unit="g/cm3",
        )
        assert "Li6" in test_mat.openmc_material.get_nuclides()
        assert "Li7" in test_mat.openmc_material.get_nuclides()

    def test_material_from_zaid_int_isotopes(self):
        test_mat = nmm.Material(
            name="test",
            isotopes={3006: 0.4, 3007: 0.6},
            percent_type="ao",
            density=1,
            density_unit="g/cm3",
        )
        test_mat.openmc_material
        assert "Li6" in test_mat.openmc_material.get_nuclides()
        assert "Li7" in test_mat.openmc_material.get_nuclides()

    def test_material_from_zaid_str_isotopes(self):
        test_mat = nmm.Material(
            name="test",
            isotopes={"3006": 0.4, "3007": 0.6},
            percent_type="ao",
            density=1,
            density_unit="g/cm3",
        )
        test_mat.openmc_material
        assert "Li6" in test_mat.openmc_material.get_nuclides()
        assert "Li7" in test_mat.openmc_material.get_nuclides()

    def test_iron_density(self):
        test_mat = nmm.Material.from_library("Iron", library="pnnl")
        assert test_mat.openmc_material.density == 7.874

        test_mat = nmm.Material.from_library("Iron", library="pnnl")
        serpent_density = test_mat.serpent_material.split("\n")[0].split()[2]
        assert float(serpent_density) == pytest.approx(-7.874)

        test_mat = nmm.Material.from_library("Iron", library="pnnl", material_id=45)
        mcnp_density = test_mat.mcnp_material.split("\n")[0].split()[3]
        assert float(mcnp_density) == pytest.approx(7.874)

        test_mat = nmm.Material.from_library("Iron", library="pnnl", volume_in_cm3=100)
        fispact_density = test_mat.fispact_material.split("\n")[0].split()[1]
        assert float(fispact_density) == pytest.approx(7.874)

    def test_fispact_material(self):
        test_mat = nmm.Material.from_library(
            "Li4SiO4", library="nmm", volume_in_cm3=1.0
        )
        line_by_line_material = test_mat.fispact_material.split("\n")

        assert len(line_by_line_material) == 10
        assert line_by_line_material[0].startswith("DENSITY 2.392877152")
        assert line_by_line_material[1] == "FUEL 8"

        dict_of_fispact_mats = {}
        for entry in line_by_line_material:
            isotope_and_fraction = entry.split()
            dict_of_fispact_mats[isotope_and_fraction[0]] = float(
                isotope_and_fraction[1]
            )

        assert dict_of_fispact_mats["Li6"] == pytest.approx(3.650093e21)
        assert dict_of_fispact_mats["Li7"] == pytest.approx(4.444706e22)
        assert dict_of_fispact_mats["Si28"] == pytest.approx(1.108996e22)
        assert dict_of_fispact_mats["Si29"] == pytest.approx(5.631167e20)
        assert dict_of_fispact_mats["Si30"] == pytest.approx(3.712090e20)
        assert dict_of_fispact_mats["O16"] == pytest.approx(4.798271e22)
        assert dict_of_fispact_mats["O17"] == pytest.approx(1.822882e19)
        assert dict_of_fispact_mats["O18"] == pytest.approx(9.621355e19)

    def test_fispact_material_with_volume(self):
        test_mat = nmm.Material.from_library(
            "Li4SiO4", library="nmm", volume_in_cm3=2.0
        )
        line_by_line_material = test_mat.fispact_material.split("\n")

        assert len(line_by_line_material) == 10
        assert line_by_line_material[0].startswith("DENSITY 2.3928771")
        assert line_by_line_material[1] == "FUEL 8"

        dict_of_fispact_mats = {}
        for entry in line_by_line_material:
            isotope_and_fraction = entry.split()
            dict_of_fispact_mats[isotope_and_fraction[0]] = float(
                isotope_and_fraction[1]
            )

        assert dict_of_fispact_mats["Li6"] == pytest.approx(7.300186e21)
        assert dict_of_fispact_mats["Li7"] == pytest.approx(8.889413e22)
        assert dict_of_fispact_mats["Si28"] == pytest.approx(2.217993e22)
        assert dict_of_fispact_mats["Si29"] == pytest.approx(1.126233e21)
        assert dict_of_fispact_mats["Si30"] == pytest.approx(7.424181e20)
        assert dict_of_fispact_mats["O16"] == pytest.approx(9.596543e22)
        assert dict_of_fispact_mats["O17"] == pytest.approx(3.645764e19)
        assert dict_of_fispact_mats["O18"] == pytest.approx(1.924271e20)

    def test_mcnp_material_suffix(self):
        test_material1 = nmm.Material.from_library(
            name="Nb3Sn", library="nmm", zaid_suffix=".21c", material_id=27
        )
        mcnp_material1 = test_material1.mcnp_material
        test_material2 = nmm.Material.from_library(
            name="Nb3Sn", library="nmm", zaid_suffix=".30c", material_id=27
        )
        mcnp_material2 = test_material2.mcnp_material
        test_material3 = nmm.Material.from_library(
            name="Nb3Sn", library="nmm", material_id=27
        )
        mcnp_material3 = test_material3.mcnp_material

        assert len(mcnp_material3) < len(mcnp_material2)
        assert len(mcnp_material1) == len(mcnp_material2)
        assert mcnp_material1.count("21c") == mcnp_material2.count("30c")

    def test_mcnp_material_lines(self):
        test_material = nmm.Material.from_library(
            name="Nb3Sn",
            library="nmm",
            density=3,
            zaid_suffix=".30c",
            decimal_places=6,
            material_id=27,
        )
        line_by_line_material = test_material.mcnp_material.split("\n")

        assert len(line_by_line_material) == 13

        assert line_by_line_material[0].split()[0] == "c"
        assert line_by_line_material[0].split()[1] == "Nb3Sn"
        assert line_by_line_material[0].split()[2] == "density"
        assert float(line_by_line_material[0].split()[3]) == pytest.approx(3)
        assert line_by_line_material[0].split()[4] == "g/cm3"

        assert line_by_line_material[1] == "M27   041093.30c  7.500000e-01"

        assert "      050120.30c  8.145000e-02" in line_by_line_material
        assert "      050119.30c  2.147500e-02" in line_by_line_material
        assert "      050115.30c  8.500000e-04" in line_by_line_material
        assert "      050112.30c  2.425000e-03" in line_by_line_material
        assert "      050118.30c  6.055000e-02" in line_by_line_material
        assert "      050122.30c  1.157500e-02" in line_by_line_material
        assert "      050124.30c  1.447500e-02" in line_by_line_material
        assert "      050114.30c  1.650000e-03" in line_by_line_material
        assert "      050117.30c  1.920000e-02" in line_by_line_material
        assert "      050116.30c  3.635000e-02" in line_by_line_material

    def test_mcnp_material_lines_with_decimal_places(self):
        test_material = nmm.Material.from_library(
            name="Nb3Sn",
            library="nmm",
            density=3,
            zaid_suffix=".30c",
            material_id=27,
            decimal_places=3,
        )
        line_by_line_material = test_material.mcnp_material.split("\n")

        assert len(line_by_line_material) == 13

        assert line_by_line_material[0].split()[0] == "c"
        assert line_by_line_material[0].split()[1] == "Nb3Sn"
        assert line_by_line_material[0].split()[2] == "density"
        assert float(line_by_line_material[0].split()[3]) == pytest.approx(3)
        assert line_by_line_material[0].split()[4] == "g/cm3"

        assert line_by_line_material[1] == "M27   041093.30c  7.500e-01"

        assert "      050120.30c  8.145e-02" in line_by_line_material
        assert "      050119.30c  2.148e-02" in line_by_line_material  # rounded up
        assert "      050115.30c  8.500e-04" in line_by_line_material
        assert "      050112.30c  2.425e-03" in line_by_line_material
        assert "      050118.30c  6.055e-02" in line_by_line_material
        assert "      050122.30c  1.158e-02" in line_by_line_material  # rounded up
        assert "      050124.30c  1.448e-02" in line_by_line_material  # rounded up
        assert "      050114.30c  1.650e-03" in line_by_line_material
        assert "      050117.30c  1.920e-02" in line_by_line_material
        assert "      050116.30c  3.635e-02" in line_by_line_material

    def test_mcnp_material_lines_contain_underscore(self):
        test_material = nmm.Material(
            chemical_equation="Nb3Sn",
            name="test2",
            density=3.2,
            density_unit="g/cm3",
            material_id=1,
            percent_type="wo",
        )
        line_by_line_material = test_material.mcnp_material.split("\n")

        assert len(line_by_line_material) == 13

        assert line_by_line_material[0].split()[0] == "c"
        assert line_by_line_material[0].split()[1] == "test2"
        assert line_by_line_material[0].split()[2] == "density"
        assert float(line_by_line_material[0].split()[3]) == pytest.approx(3.2)
        assert line_by_line_material[0].split()[4] == "g/cm3"

        assert "-" in line_by_line_material[1]
        assert "-" in line_by_line_material[2]
        assert "-" in line_by_line_material[3]
        assert "-" in line_by_line_material[4]
        assert "-" in line_by_line_material[5]
        assert "-" in line_by_line_material[6]
        assert "-" in line_by_line_material[7]
        assert "-" in line_by_line_material[8]
        assert "-" in line_by_line_material[9]
        assert "-" in line_by_line_material[10]
        assert "-" in line_by_line_material[11]

    def test_serpent_material_density_is_negative(self):
        """Serpent reads a negative density as g/cm3 and a positive density as
        atoms/barn-cm, so the mass density needs a minus sign whichever units
        or method were used to make the material"""
        iron = nmm.Material.from_library("Iron", library="pnnl")
        iron_in_kg_m3 = nmm.Material(
            name="iron_kg_m3",
            elements={"Fe": 1.0},
            percent_type="ao",
            density=7874,
            density_unit="kg/m3",
        )
        iron_in_atoms = nmm.Material(
            name="iron_atoms",
            elements={"Fe": 1.0},
            percent_type="ao",
            density=0.0849,
            density_unit="atom/b-cm",
        )
        hot_water = nmm.Material.from_library(
            "H2O", library="nmm", temperature=573, pressure=15e6
        )
        mixture = nmm.Material.from_mixture(
            name="mixture",
            materials=[iron, nmm.Material.from_library("eurofer", library="nmm")],
            fracs=[0.4, 0.6],
            percent_type="vo",
        )

        for mat in [iron, iron_in_kg_m3, iron_in_atoms, hot_water, mixture]:
            serpent_density = float(mat.serpent_material.split("\n")[0].split()[2])
            assert serpent_density < 0
            assert -serpent_density == pytest.approx(
                mat.openmc_material.get_mass_density()
            )

    def test_serpent_material_name_is_one_word(self):
        """Serpent splits its input on white space and starts a comment at a
        percent sign, so the name must be one word without special characters"""
        for library, name, serpent_name in [
            ("nmm", "eurofer", "eurofer"),
            ("nmm", "SS_316L_N_IG", "SS_316L_N_IG"),
            ("nmm", "ej-204-plastic-scintillator", "ej-204-plastic-scintillator"),
            ("pnnl", "Steel, Stainless 316", "Steel_Stainless_316"),
            ("pnnl", "Boral (65% Al-35% B4C)", "Boral_65_Al-35_B4C"),
            ("pnnl", "Concrete, Magnuson's", "Concrete_Magnuson_s"),
        ]:
            test_mat = nmm.Material.from_library(name, library=library)
            words = test_mat.serpent_material.split("\n")[0].split()
            assert words[:2] == ["mat", serpent_name]
            assert float(words[2]) < 0
            assert test_mat.name == name

    def test_serpent_material_names_in_library_are_valid_and_unique(self):
        """Different materials must not end up with the same Serpent name"""
        names = [
            name
            for library in ("nmm", "pnnl")
            for name in nmm.AvailableMaterials(library)
        ]
        serpent_names = [nmm.utils.make_serpent_name(name) for name in names]
        assert len(set(serpent_names)) == len(names)
        for serpent_name in serpent_names:
            assert re.fullmatch(r"[A-Za-z0-9._-]+", serpent_name)

    def test_serpent_material_without_a_usable_name(self):
        """Without a name Serpent would read the density as the name"""
        for name in [None, "", " ", "%"]:
            test_mat = nmm.Material(
                name=name,
                elements={"Fe": 1.0},
                percent_type="ao",
                density=7.8,
                density_unit="g/cm3",
            )
            with pytest.raises(ValueError, match="Material.name needs setting"):
                test_mat.serpent_material

    def test_serpent_material_lines_contain_underscore(self):
        test_material = nmm.Material(
            chemical_equation="Nb3Sn",
            name="test2",
            density=3.2,
            density_unit="g/cm3",
            material_id=1,
            percent_type="wo",
        )
        line_by_line_material = test_material.serpent_material.split("\n")

        assert len(line_by_line_material) == 12

        assert line_by_line_material[0].split()[0] == "mat"
        assert line_by_line_material[0].split()[1] == "test2"
        assert float(line_by_line_material[0].split()[2]) == pytest.approx(-3.2)

        assert "-" in line_by_line_material[1]
        assert "-" in line_by_line_material[2]
        assert "-" in line_by_line_material[3]
        assert "-" in line_by_line_material[4]
        assert "-" in line_by_line_material[5]
        assert "-" in line_by_line_material[6]
        assert "-" in line_by_line_material[7]
        assert "-" in line_by_line_material[8]
        assert "-" in line_by_line_material[9]
        assert "-" in line_by_line_material[10]
        assert "-" in line_by_line_material[11]

    def test_serpent_material_suffix(self):
        test_material1 = nmm.Material.from_library(
            name="Nb3Sn", library="nmm", zaid_suffix=".21c"
        )
        serpent_material1 = test_material1.serpent_material

        test_material2 = nmm.Material.from_library(
            name="Nb3Sn", library="nmm", zaid_suffix=".30c"
        )
        serpent_material2 = test_material2.serpent_material

        test_material3 = nmm.Material.from_library(name="Nb3Sn", library="nmm")
        serpent_material3 = test_material3.serpent_material

        assert len(serpent_material3) < len(serpent_material2)
        assert len(serpent_material1) == len(serpent_material2)
        assert serpent_material1.count("21c") == serpent_material2.count("30c")

    def test_serpent_material_lines(self):
        test_material = nmm.Material.from_library(
            name="Nb3Sn", library="nmm", density=3, zaid_suffix=".30c"
        )
        line_by_line_material = test_material.serpent_material.split("\n")

        assert len(line_by_line_material) == 12
        assert line_by_line_material[0].split()[0] == "mat"
        assert line_by_line_material[0].split()[1] == "Nb3Sn"
        assert float(line_by_line_material[0].split()[2]) == pytest.approx(-3)
        assert "      041093.30c  7.50000000e-01" in line_by_line_material
        assert "      050120.30c  8.14500000e-02" in line_by_line_material
        assert "      050119.30c  2.14750000e-02" in line_by_line_material
        assert "      050115.30c  8.50000000e-04" in line_by_line_material
        assert "      050112.30c  2.42500000e-03" in line_by_line_material
        assert "      050118.30c  6.05500000e-02" in line_by_line_material
        assert "      050122.30c  1.15750000e-02" in line_by_line_material
        assert "      050124.30c  1.44750000e-02" in line_by_line_material
        assert "      050114.30c  1.65000000e-03" in line_by_line_material
        assert "      050117.30c  1.92000000e-02" in line_by_line_material
        assert "      050116.30c  3.63500000e-02" in line_by_line_material

    def test_serpent_material_lines_with_decimal_places(self):
        test_material = nmm.Material.from_library(
            name="Nb3Sn",
            library="nmm",
            density=3.3333,
            zaid_suffix=".30c",
            decimal_places=4,
        )
        line_by_line_material = test_material.serpent_material.split("\n")

        assert len(line_by_line_material) == 12
        assert line_by_line_material[0].split()[0] == "mat"
        assert line_by_line_material[0].split()[1] == "Nb3Sn"
        assert float(line_by_line_material[0].split()[2]) == pytest.approx(-3.3333)
        assert "      041093.30c  7.5000e-01" in line_by_line_material
        assert "      050120.30c  8.1450e-02" in line_by_line_material
        assert "      050119.30c  2.1475e-02" in line_by_line_material
        assert "      050115.30c  8.5000e-04" in line_by_line_material
        assert "      050112.30c  2.4250e-03" in line_by_line_material
        assert "      050118.30c  6.0550e-02" in line_by_line_material
        assert "      050122.30c  1.1575e-02" in line_by_line_material
        assert "      050124.30c  1.4475e-02" in line_by_line_material
        assert "      050114.30c  1.6500e-03" in line_by_line_material
        assert "      050117.30c  1.9200e-02" in line_by_line_material
        assert "      050116.30c  3.6350e-02" in line_by_line_material

    def test_material_creation_from_chemical_formula_with_enrichment(self):
        pb_fraction = 3
        li_fraction = 7
        enrichment = 20

        lithium_lead_elements = "Li" + str(li_fraction) + "Pb" + str(pb_fraction)
        test_material = nmm.Material.from_library(
            "Pb-17Li",
            library="nmm",
            enrichment=enrichment,
            enrichment_target="Li6",
            enrichment_type="ao",
            chemical_equation=lithium_lead_elements,
            temperature=450,
        )
        nucs = test_material.openmc_material.nuclides
        pb_atom_count = 0
        li_atom_count = 0
        li6_atom_count = 0
        li7_atom_count = 0
        for entry in nucs:
            if entry[0].startswith("Pb"):
                pb_atom_count = pb_atom_count + entry[1]
            if entry[0].startswith("Li"):
                li_atom_count = li_atom_count + entry[1]
            if entry[0] == "Li6":
                li6_atom_count = li6_atom_count + entry[1]
            if entry[0] == "Li7":
                li7_atom_count = li7_atom_count + entry[1]
        print(nucs)
        assert pb_atom_count == pytest.approx(pb_fraction / (pb_fraction + li_fraction))
        assert li_atom_count == pytest.approx(li_fraction / (pb_fraction + li_fraction))
        assert li6_atom_count * 4.0 == pytest.approx(li7_atom_count)

        assert li6_atom_count == pytest.approx(
            (enrichment / 100.0) * (li_fraction / (pb_fraction + li_fraction)),
            rel=0.01,
        )
        assert li7_atom_count == pytest.approx(
            ((100.0 - enrichment) / 100) * (li_fraction / (pb_fraction + li_fraction)),
            rel=0.01,
        )

    def test_material_creation_from_chemical_formula_with_enrichment2(self):
        pb_fraction = 3
        li_fraction = 7
        enrichment = 20

        lithium_lead_elements = "Li" + str(li_fraction) + "Pb" + str(pb_fraction)
        test_material = nmm.Material.from_library(
            "Pb-17Li",
            library="nmm",
            enrichment=enrichment,
            enrichment_target="Li6",
            enrichment_type="ao",
            chemical_equation=lithium_lead_elements,
            temperature=450,
        )
        nucs = test_material.openmc_material.nuclides
        pb_atom_count = 0
        li_atom_count = 0
        li6_atom_count = 0
        li7_atom_count = 0
        for entry in nucs:
            if entry[0].startswith("Pb"):
                pb_atom_count = pb_atom_count + entry[1]
            if entry[0].startswith("Li"):
                li_atom_count = li_atom_count + entry[1]
            if entry[0] == "Li6":
                li6_atom_count = li6_atom_count + entry[1]
            if entry[0] == "Li7":
                li7_atom_count = li7_atom_count + entry[1]
        print(nucs)
        assert pb_atom_count == pytest.approx(pb_fraction / 10)
        assert li_atom_count == pytest.approx(li_fraction / 10)
        # assert li6_atom_count*5. == li7_atom_count #todo use approximatly
        assert li6_atom_count == pytest.approx(
            enrichment * li_fraction / 1000, rel=0.01
        )
        assert li7_atom_count == pytest.approx(
            (100.0 - enrichment) * li_fraction / 1000, rel=0.01
        )

    def test_density_of_crystals(self):
        # these tests fail because the density value is too far away from calculated value
        # however, this could be becuase the density values are rounded to 2 dp

        test_mat = nmm.Material.from_library(name="Li4SiO4", library="nmm")
        assert test_mat.openmc_material.density == pytest.approx(2.393, rel=0.001)

        test_mat = nmm.Material.from_library(name="Li2SiO3", library="nmm")
        assert test_mat.openmc_material.density == pytest.approx(2.532, rel=0.001)

        test_mat = nmm.Material.from_library(name="Li2ZrO3", library="nmm")
        assert test_mat.openmc_material.density == pytest.approx(4.159, rel=0.001)

        test_mat = nmm.Material.from_library(name="Li2TiO3", library="nmm")
        assert test_mat.openmc_material.density == pytest.approx(3.414, rel=0.001)

        test_mat = nmm.Material.from_library(name="Li8PbO6", library="nmm")
        assert test_mat.openmc_material.density == pytest.approx(4.297, rel=0.001)

        test_mat = nmm.Material.from_library(name="Be", library="nmm")
        assert test_mat.openmc_material.density == pytest.approx(1.88, rel=0.01)

        test_mat = nmm.Material.from_library(name="Be12Ti", library="nmm")
        assert test_mat.openmc_material.density == pytest.approx(2.28, rel=0.01)

        test_mat = nmm.Material.from_library(name="Ba5Pb3", library="nmm")
        assert test_mat.openmc_material.density == pytest.approx(5.84, rel=0.01)

        test_mat = nmm.Material.from_library(name="Nd5Pb4", library="nmm")
        assert test_mat.openmc_material.density == pytest.approx(8.79, rel=0.01)

        test_mat = nmm.Material.from_library(name="Zr5Pb3", library="nmm")
        assert test_mat.openmc_material.density == pytest.approx(9.71, rel=0.01)

        #  TODO extra checks for all the crystals needed here

    def test_density_of_enriched_crystals(self):
        test_mat = nmm.Material.from_library(name="Li4SiO4", library="nmm")
        test_mat_enriched = nmm.Material.from_library(
            name="Li4SiO4",
            library="nmm",
            enrichment=50.0,
            enrichment_target="Li6",
            enrichment_type="ao",
        )
        assert (
            test_mat.openmc_material.density > test_mat_enriched.openmc_material.density
        )

    def test_density_of_packed_crystals(self):
        test_mat = nmm.Material.from_library(name="Li4SiO4", library="nmm")
        test_mat_packed = nmm.Material.from_library(
            name="Li4SiO4", library="nmm", packing_fraction=0.35
        )
        assert (
            test_mat.openmc_material.density * 0.35
            == test_mat_packed.openmc_material.density
        )

    def test_material_creation_from_chemical_formula(self):
        pb_fraction = 3
        li_fraction = 7

        lithium_lead_elements = "Li" + str(li_fraction) + "Pb" + str(pb_fraction)
        test_material = nmm.Material.from_library(
            "Pb-17Li",
            library="nmm",
            chemical_equation=lithium_lead_elements,
            temperature=450,
        )
        nucs = test_material.openmc_material.nuclides
        pb_atom_count = 0
        li_atom_count = 0
        for entry in nucs:
            if entry[0].startswith("Pb"):
                pb_atom_count = pb_atom_count + entry[1]
            if entry[0].startswith("Li"):
                li_atom_count = li_atom_count + entry[1]
        assert pb_atom_count == pytest.approx(pb_fraction / (pb_fraction + li_fraction))
        assert li_atom_count == pytest.approx(li_fraction / (pb_fraction + li_fraction))

    def test_incorrect_settings(self):
        def enrichment_too_high():
            """checks a ValueError is raised when enrichment is over 100"""

            nmm.Material.from_library("Li4SiO4", library="nmm", enrichment=200)

        self.assertRaises(ValueError, enrichment_too_high)

        def enrichment_too_low():
            """checks a ValueError is raised when enrichment is under 0"""

            nmm.Material.from_library("Li4SiO4", library="nmm", enrichment=-10)

        self.assertRaises(ValueError, enrichment_too_low)

        def incorrect_pressure():
            """checks a ValueError is raised when pressure is below 0"""

            nmm.Material.from_library(
                "H2O", library="nmm", temperature=283, pressure=-1e6
            )

        self.assertRaises(ValueError, incorrect_pressure)

        def incorrect_temperature():
            """checks a ValueError is raised when temperature is below 0"""

            nmm.Material.from_library(
                "H2O", library="nmm", temperature=-10, pressure=1e6
            )

        self.assertRaises(ValueError, incorrect_temperature)

        def incorrect_temperature_too_low():
            """checks a ValueError is raised when temperature is below absolute zero"""

            nmm.Material.from_library(
                "H2O", library="nmm", temperature=-1, pressure=1e6
            )

        self.assertRaises(ValueError, incorrect_temperature_too_low)

        def incorrect_elements_chemical_equation_usage():
            """checks a ValueError is raised when the both chemical_equation and elements are used"""

            nmm.Material(
                name="my_mat",
                enrichment=50.0,
                chemical_equation="Li4SiO4",
                elements={"C": 0.3333, "O": 0.666},
                enrichment_type="ao",
            )

        self.assertRaises(ValueError, incorrect_elements_chemical_equation_usage)

        def incorrect_enrichment_target():
            """checks a ValueError is raised when the enrichment target is not a natural isotope"""

            nmm.Material.from_library(
                name="Li4SiO4",
                library="nmm",
                enrichment=50.0,
                enrichment_target="Li9",
                enrichment_type="ao",
            )

        self.assertRaises(ValueError, incorrect_enrichment_target)

        def test_missing_temperature_He():
            """checks a ValueError is raised when the temperature is not set"""

            nmm.Material.from_library(
                name="He",
                library="nmm",
                pressure=1e6,
            )

        self.assertRaises(ValueError, test_missing_temperature_He)

        def test_missing_temperature_H2O():
            """checks a ValueError is raised when the temperature is not set"""

            nmm.Material.from_library(
                name="H2O",
                library="nmm",
                pressure=1e6,
            )

        self.assertRaises(ValueError, test_missing_temperature_H2O)

        def test_missing_temperature_CO2():
            """checks a ValueError is raised when the temperature is not set"""

            nmm.Material.from_library(
                name="CO2",
                library="nmm",
                pressure=1e6,
            )

        self.assertRaises(ValueError, test_missing_temperature_CO2)

        def test_incorrect_name_type():
            """checks a ValueError is raised when the temperature is not set"""

            test_material = nmm.Material.from_library(
                "H2O", library="nmm", temperature=283, pressure=-1e6
            )
            test_material.name = 1

        self.assertRaises(ValueError, test_incorrect_name_type)

        def test_incorrect_density_unit_type():
            """checks a ValueError is raised when the temperature is not set"""

            nmm.Material.from_library(
                "eurofer", library="nmm", density=1.0, density_unit="grams per cm3"
            )

        self.assertRaises(ValueError, test_incorrect_density_unit_type)

        def test_incorrect_percent_type_type():
            """checks a ValueError is raised when the temperature is not set"""

            nmm.Material.from_library(
                "eurofer", library="nmm", density=1.0, percent_type="weight percent"
            )

        self.assertRaises(ValueError, test_incorrect_percent_type_type)

        def test_incorrect_enrichment_type_type():
            """checks a ValueError is raised when the temperature is not set"""

            nmm.Material.from_library(
                "eurofer", library="nmm", density=1.0, enrichment_type="weight percent"
            )

        self.assertRaises(ValueError, test_incorrect_enrichment_type_type)

        def test_incorrect_atoms_per_unit_cell():
            """checks a ValueError is raised when the temperature is not set"""

            nmm.Material.from_library(
                "eurofer", library="nmm", atoms_per_unit_cell=-1.0
            )

        self.assertRaises(ValueError, test_incorrect_atoms_per_unit_cell)

        def test_incorrect_volume_of_unit_cell_cm3():
            """checks a ValueError is raised when the temperature is not set"""

            nmm.Material.from_library(
                "eurofer", library="nmm", volume_of_unit_cell_cm3=-1.0
            )

        self.assertRaises(ValueError, test_incorrect_volume_of_unit_cell_cm3)

        def test_incorrect_temperature():
            """checks a ValueError is raised when the temperature is not set"""

            nmm.Material.from_library("eurofer", library="nmm", temperature=-1.0)

        self.assertRaises(ValueError, test_incorrect_temperature)

        def test_incorrect_zaid_suffix_type():
            """checks a ValueError is raised when the temperature is not set"""

            nmm.Material.from_library("eurofer", library="nmm", zaid_suffix=0.80)

        self.assertRaises(ValueError, test_incorrect_zaid_suffix_type)

        def test_incorrect_packing_fraction():
            """checks a ValueError is raised when the packing_fraction is the
            wrong type"""

            nmm.Material.from_library("eurofer", library="nmm", packing_fraction="1")

        self.assertRaises(ValueError, test_incorrect_packing_fraction)

        def test_too_large_packing_fraction():
            """checks a ValueError is raised when the packing_fraction is the
            too large"""

            nmm.Material.from_library("eurofer", library="nmm", packing_fraction=1.1)

        self.assertRaises(ValueError, test_too_large_packing_fraction)

        def test_too_small_packing_fraction():
            """checks a ValueError is raised when the packing_fraction is the
            too large"""

            nmm.Material.from_library("eurofer", library="nmm", packing_fraction=-0.1)

        self.assertRaises(ValueError, test_too_small_packing_fraction)

        def test_chemical_equation_wrong_type():
            """checks a ValueError is raised when the chemical_equation is the
            not a str"""

            nmm.Material.from_library("eurofer", library="nmm", chemical_equation=-0.1)

        self.assertRaises(ValueError, test_chemical_equation_wrong_type)

        def test_enrichment_too_high():
            """checks a ValueError is raised when the enrichment is the
            too large"""

            nmm.Material.from_library(
                "Li4SiO4", library="nmm", enrichment=101, enrichment_target="Li6"
            )

        self.assertRaises(ValueError, test_enrichment_too_high)

        def test_enrichment_too_low():
            """checks a ValueError is raised when the enrichment is the
            too small"""

            nmm.Material.from_library(
                "Li4SiO4", library="nmm", enrichment=-1, enrichment_target="Li6"
            )

        self.assertRaises(ValueError, test_enrichment_too_low)

        def test_pressure_too_low():
            """checks a ValueError is raised when the pressure is the
            too small"""

            nmm.Material.from_library("Li4SiO4", library="nmm", pressure=-1)

        self.assertRaises(ValueError, test_pressure_too_low)

        def test_comment_wrong_type():
            """checks a ValueError is raised when the comment is the
            not a string"""

            nmm.Material.from_library("Li4SiO4", library="nmm", comment=-1)

        self.assertRaises(ValueError, test_comment_wrong_type)

        def test_material_id_wrong_type():
            """checks a ValueError is raised when the material_id is the
            not an int"""

            nmm.Material.from_library("Li4SiO4", library="nmm", material_id="one")

        self.assertRaises(ValueError, test_material_id_wrong_type)

        # TODO get this working
        # def no_enrichment_target():
        #     """checks a ValueError is raised when the enrichment target is set to none"""

        #     nmm.Material.from_library(
        #         name="my_mat",
        #         chemical_equation="Li4SiO",
        #         enrichment=50.0,
        #         enrichment_target=None,
        #         enrichment_type=None,
        #     )
        # self.assertRaises(ValueError, no_enrichment_target)

        def incorrect_comment_type():
            """checks a ValueError is raised when the comment is an int"""

            nmm.Material.from_library(
                name="Li4SiO4",
                library="nmm",
                enrichment=50.0,
                enrichment_target="Li6",
                enrichment_type="ao",
                comment=1,
            )

        self.assertRaises(ValueError, incorrect_comment_type)

        def incorrect_setting_for_id():
            """checks a ValueError is raised when the id is not set
            and an mcnp material card is need"""

            test_material = nmm.Material.from_library(
                name="Li4SiO4",
                library="nmm",
                enrichment=50.0,
                enrichment_target="Li6",
                enrichment_type="ao",
                material_id=1.0,
            )

            test_material.mcnp_material

        self.assertRaises(ValueError, incorrect_setting_for_id)

        def incorrect_setting_for_id2():
            """checks a ValueError is raised when the id is set as a str
            and an mcnp material card is need"""

            test_material = nmm.Material.from_library(
                name="Li4SiO4",
                library="nmm",
                enrichment=50.0,
                enrichment_target="Li6",
                enrichment_type="ao",
                material_id="1.0",
            )

            test_material.mcnp_material

        self.assertRaises(ValueError, incorrect_setting_for_id2)

        def incorrect_setting_for_volume_in_cm3_1():
            """checks a ValueError is raised when the volume_in_cm3 is set to a string"""

            test_material = nmm.Material.from_library(
                name="Li4SiO4",
                library="nmm",
                enrichment=50.0,
                enrichment_target="Li6",
                enrichment_type="ao",
                volume_in_cm3="1.0",
            )

            test_material.fispact_material

        self.assertRaises(ValueError, incorrect_setting_for_volume_in_cm3_1)

        def incorrect_setting_for_volume_in_cm3_2():
            """checks a ValueError is raised when the id is not set
            and an mcnp material card is need"""

            test_material = nmm.Material.from_library(
                name="Li4SiO4",
                library="nmm",
                enrichment=50.0,
                enrichment_target="Li6",
                enrichment_type="ao",
                material_id=None,
            )

            test_material.fispact_material

        self.assertRaises(ValueError, incorrect_setting_for_volume_in_cm3_2)

    def test_setting_for_volume_int(self):
        """checks the volume_in_cm3 is set to an int"""

        nmm.Material.from_library(
            name="Li4SiO4",
            library="nmm",
            enrichment=50.0,
            enrichment_target="Li6",
            enrichment_type="ao",
            volume_in_cm3=1,
        )

    def test_setting_for_volume_float(self):
        """checks the volume_in_cm3 is set to an float"""

        nmm.Material.from_library(
            name="Li4SiO4",
            library="nmm",
            enrichment=50.0,
            enrichment_target="Li6",
            enrichment_type="ao",
            volume_in_cm3=1.1,
        )

    def test_json_dump_works(self):
        test_material = nmm.Material.from_library(
            name="H2O", library="nmm", temperature=373, pressure=1e6
        )
        assert isinstance(json.dumps(test_material), str)

    def test_json_dump_contains_correct_keys(self):
        test_material = nmm.Material.from_library(
            name="H2O", library="nmm", temperature=373, pressure=1e6, comment="test"
        )
        test_material_in_json_form = test_material.to_json()

        assert "density" in test_material_in_json_form["H2O"].keys()
        assert "density_unit" in test_material_in_json_form["H2O"].keys()
        assert "chemical_equation" in test_material_in_json_form["H2O"].keys()
        assert "packing_fraction" in test_material_in_json_form["H2O"].keys()
        assert "percent_type" in test_material_in_json_form["H2O"].keys()
        assert "pressure" in test_material_in_json_form["H2O"].keys()
        assert "comment" in test_material_in_json_form["H2O"].keys()
        assert "temperature" in test_material_in_json_form["H2O"].keys()

    def test_json_dump_contains_correct_keys_2(self):
        test_material = nmm.Material.from_library(
            name="Li4SiO4", library="nmm", enrichment=90
        )
        test_material_in_json_form = test_material.to_json()

        assert "atoms_per_unit_cell" in test_material_in_json_form["Li4SiO4"].keys()
        assert "density" in test_material_in_json_form["Li4SiO4"].keys()
        assert "density_unit" in test_material_in_json_form["Li4SiO4"].keys()
        assert "chemical_equation" in test_material_in_json_form["Li4SiO4"].keys()
        assert "enrichment_type" in test_material_in_json_form["Li4SiO4"].keys()
        assert "packing_fraction" in test_material_in_json_form["Li4SiO4"].keys()
        assert "percent_type" in test_material_in_json_form["Li4SiO4"].keys()
        assert "comment" in test_material_in_json_form["Li4SiO4"].keys()
        assert "enrichment" in test_material_in_json_form["Li4SiO4"].keys()
        assert "enrichment_target" in test_material_in_json_form["Li4SiO4"].keys()
        assert "volume_of_unit_cell_cm3" in test_material_in_json_form["Li4SiO4"].keys()

    def test_json_dump_contains_correct_values(self):
        test_material = nmm.Material.from_library(
            "H2O", library="nmm", temperature=373, pressure=1e6
        )
        test_material_in_json_form = test_material.to_json()

        assert test_material_in_json_form["H2O"]["pressure"] == 1e6
        assert test_material_in_json_form["H2O"]["temperature"] == 373
        assert list(test_material_in_json_form.keys())[0] == "H2O"

    def test_temperature_from_C_in_materials(self):
        """checks that the temperature set in C ends up in the temperature
        attribute of the openmc materials"""

        test_material = nmm.Material.from_library(
            "H2O", library="nmm", temperature=383, pressure=15.5e6
        )

        assert test_material.temperature == 383
        assert test_material.openmc_material.temperature == 383

        line_by_line_material = test_material.serpent_material.split("\n")

        assert line_by_line_material[0].split()[-1] == "383"
        assert line_by_line_material[0].split()[-2] == "tmp"

    def test_temperature_from_K_in_materials(self):
        """checks that the temperature set in K ends up in the temperature
        attribute of the openmc materials"""

        test_material = nmm.Material.from_library(
            "H2O", library="nmm", temperature=300, pressure=15.5e6
        )

        assert test_material.temperature == 300
        assert test_material.openmc_material.temperature == 300

        line_by_line_material = test_material.serpent_material.split("\n")

        assert line_by_line_material[0].split()[-1] == "300"
        assert line_by_line_material[0].split()[-2] == "tmp"

    def test_temperature_not_in_materials(self):
        """checks that the temperature set in K ends up in the temperature
        attribute of the openmc materials"""

        test_material = nmm.Material.from_library("WC", library="nmm")
        assert test_material.openmc_material.temperature is None

        line_by_line_material = test_material.serpent_material.split("\n")

        assert line_by_line_material[0].split()[-1] != "300"
        assert line_by_line_material[0].split()[-2] != "tmp"

    @staticmethod
    def test_restricted_eval():
        """Test that arbitrary commands cannot be injected."""
        # The string "os.system('ls')" is passed as a density *expression* to
        # the asteval sandbox, which must reject it.  os.system is never called.
        with pytest.raises(NameError):
            nmm.Material.from_library(
                name="Nb3Sn",
                library="nmm",
                temperature=373,
                pressure=1e6,
                density="os.system('ls')",
            )


if __name__ == "__main__":
    unittest.main()


def test_coolprop_missing_gives_helpful_error():
    """ModuleNotFoundError for missing CoolProp should include install instructions.

    Without this fix the user sees a bare 'No module named CoolProp' with no
    hint on how to resolve it (reported in #27).  We trigger the import guard
    by calling _add_density directly on a minimal Material stub — this avoids
    needing OpenMC or CoolProp to be installed in the test environment.
    """
    import builtins
    import unittest.mock

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        # Block only the CoolProp import; let everything else through
        if name == "CoolProp.CoolProp":
            raise ModuleNotFoundError("No module named 'CoolProp'")
        return real_import(name, *args, **kwargs)

    # Build a minimal Material instance without going through __init__ so we
    # can set only the attributes _add_density reads before the CoolProp guard.
    mat = nmm.Material.__new__(nmm.Material)
    mat.density = "PropsSI('D', 'T', temperature, 'P', pressure, 'Water')/1000."
    mat.temperature = 300.0
    mat.pressure = 1e5

    with unittest.mock.patch("builtins.__import__", side_effect=fake_import):
        with pytest.raises(ModuleNotFoundError, match="pip install CoolProp"):
            mat._add_density(None)


def test_cucrzr_is_within_the_iter_grade():
    """ITER grade CuCrZr has 0.6-0.9 wt% Cr and 0.07-0.15 wt% Zr"""
    for name in ["CuCrZr-IG", "CuCrZr-IG-with-impurities", "CuCrZr_with_impurities"]:
        elements = nmm.material_dict["nmm"][name]["elements"]
        assert 0.006 <= elements["Cr"] <= 0.009
        assert 0.0007 <= elements["Zr"] <= 0.0015
        assert sum(elements.values()) == pytest.approx(1.0, abs=1e-6)
