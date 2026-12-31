import json

import neutronics_material_maker as nmm
import pytest


def test_the_library_has_to_be_named():
    with pytest.raises(TypeError, match="library"):
        nmm.Material.from_library("eurofer")
    with pytest.raises(TypeError, match="library"):
        nmm.AvailableMaterials()


def test_a_material_is_only_found_in_its_own_library():
    assert nmm.AvailableLibraries()[:2] == ["nmm", "pnnl"]
    assert len(nmm.AvailableMaterials("pnnl")) == 411

    steel = "Steel, Stainless 304"
    assert nmm.Material.from_library(steel, library="pnnl").density == 8.03
    with pytest.raises(ValueError, match=r"not found in the nmm library.*\['pnnl'\]"):
        nmm.Material.from_library(steel, library="nmm")


def test_unknown_names_are_explained():
    with pytest.raises(ValueError, match="Did you mean .*eurofer"):
        nmm.Material.from_library("eurofe", library="nmm")
    with pytest.raises(ValueError, match="the libraries are .*nmm.*pnnl"):
        nmm.Material.from_library("eurofer", library="endf")


def test_the_same_name_can_be_in_two_libraries(tmp_path, monkeypatch):
    monkeypatch.setattr(nmm.utils, "material_dict", dict(nmm.material_dict))
    monkeypatch.setattr(nmm.material, "material_dict", nmm.utils.material_dict)
    entry = {"elements": {"Fe": 1}, "percent_type": "ao"}
    entry.update(density=7.0, density_unit="g/cm3")
    (tmp_path / "mine.json").write_text(json.dumps({"eurofer": entry}))
    before = nmm.Material.from_library("eurofer", library="nmm").density

    nmm.AddMaterialFromFile(tmp_path / "mine.json", library="mine")

    assert nmm.Material.from_library("eurofer", library="mine").density == 7.0
    assert nmm.Material.from_library("eurofer", library="nmm").density == before


@pytest.mark.parametrize("library", ["nmm", "pnnl", "", True])
def test_own_materials_need_their_own_library(library, tmp_path):
    (tmp_path / "mine.json").write_text("{}")
    with pytest.raises(ValueError, match="library"):
        nmm.AddMaterialFromFile(tmp_path / "mine.json", library)
    with pytest.raises(ValueError, match="library"):
        nmm.AddMaterialFromDir(tmp_path, library)
