"""Writes the page that lists every material, from the package's JSON files"""

import json
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE.parents[1] / "src" / "neutronics_material_maker" / "data"

HEADER = """\
Available materials
===================

These are all the materials that ``Material.from_library`` can make, by the name of
their library and their own name.

.. code-block:: python

    import neutronics_material_maker as nmm

    my_mat = nmm.Material.from_library(name='eurofer', library='nmm')

Some of the densities depend on the temperature, or on the temperature and the
pressure, which are then needed as well. The densities of the lithium materials
are for natural lithium, and follow the enrichment.

.. raw:: html

    <style>
    .rst-content table.materials td { white-space: normal; overflow-wrap: anywhere; }
    .rst-content table.materials td code { white-space: normal; }
    </style>
    <p><input id="material-filter" type="search" placeholder="Filter by name, element or source"
              style="width: 100%; padding: 0.5em; box-sizing: border-box"></p>
    <script>
    document.getElementById("material-filter").addEventListener("input", (event) => {
        const words = event.target.value.toLowerCase().split(/\\s+/);
        for (const row of document.querySelectorAll("table.materials tbody tr")) {
            const text = row.textContent.toLowerCase();
            row.style.display = words.every((word) => text.includes(word)) ? "" : "none";
        }
    });
    </script>

.. contents:: Libraries
   :local:
"""


LIBRARIES = {
    "nmm": "This package's own collection of fusion materials.",
    "pnnl": "The compendium of material compositions PNNL-15870 Rev. 2.",
}


def composition(entry: dict) -> str:
    if "chemical_equation" in entry:
        return entry["chemical_equation"]
    parts = entry.get("elements") or entry["isotopes"]
    by = {"ao": "atoms", "wo": "weight"}[entry["percent_type"]]
    return ", ".join(f"{name} {value:g}" for name, value in parts.items()) + f" by {by}"


def density(entry: dict) -> str:
    value = entry.get("density")
    if value is None:
        return "from the crystal structure"
    if isinstance(value, dict):
        if "linear" in value:
            return "from the temperature"
        return "from the temperature and pressure"
    return f"{value} {entry['density_unit']}"


def escape(text: str) -> str:
    for character in "\\*`|":
        text = text.replace(character, "\\" + character)
    return text


def write_material_list(app=None) -> None:
    page = [HEADER]
    for path in sorted(DATA.glob("*/*.json")):
        library = path.parent.name
        if library in LIBRARIES:
            title = f"Library {library}"
            page.append(f"\n{title}\n{'-' * len(title)}\n\n{LIBRARIES.pop(library)}")
        title = path.stem.replace("_", " ").capitalize().replace("Pnnl", "PNNL")
        page += [
            f"\n{title}\n{'^' * len(title)}\n",
            ".. list-table::",
            "   :class: materials",
            "   :header-rows: 1",
            "   :widths: 22 32 18 28\n",
            "   * - Name\n     - Composition\n     - Density\n     - Source",
        ]
        for name, entry in json.loads(path.read_text()).items():
            cells = [
                f"``{name}``",
                escape(composition(entry)),
                escape(density(entry)),
                escape(entry.get("comment", "")),
            ]
            page.append("   * - " + "\n     - ".join(cells))
    (HERE / "material_list.rst").write_text("\n".join(page) + "\n")
