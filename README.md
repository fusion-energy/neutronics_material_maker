
[![N|Python](https://www.python.org/static/community_logos/python-powered-w-100x40.png)](https://www.python.org)
[![CI testing](https://github.com/fusion-energy/neutronics_material_maker/actions/workflows/ci_with_install.yml/badge.svg?branch=main)](https://github.com/fusion-energy/neutronics_material_maker/actions/workflows/ci_with_install.yml)
[![codecov](https://codecov.io/gh/fusion-energy/neutronics_material_maker/branch/main/graph/badge.svg)](https://codecov.io/gh/fusion-energy/neutronics_material_maker)
[![PyPI version](https://badge.fury.io/py/neutronics-material-maker.svg)](https://badge.fury.io/py/neutronics-material-maker)
[![Documentation Status](https://readthedocs.org/projects/neutronics-material-maker/badge/?version=latest)](https://neutronics-material-maker.readthedocs.io/en/latest/?badge=latest)
[![crates.io](https://img.shields.io/crates/v/neutronics-material-maker.svg)](https://crates.io/crates/neutronics-material-maker)
[![docs.rs](https://img.shields.io/docsrs/neutronics-material-maker)](https://docs.rs/neutronics-material-maker)


# **Neutronics Material Maker**

The aim of this project is to facilitate the creation of materials for use in
neutronics codes such as OpenMC, Serpent, MCNP, Shift and Fispact.

The hope is that by having this collection of materials it is easier to reuse
materials across projects, use a common source with less room for user error.

One nice aspect of this material maker is the ability to change the density of
a material based on isotope enrichment (e.g. the built-in lithium ceramics),
temperature and pressure.

The materials are available from two languages, which read the same data files
and give the same densities:

| | Python package | Rust crate |
| --- | --- | --- |
| Materials of the `nmm` and `pnnl` libraries | yes | yes |
| Densities that follow temperature, pressure and enrichment | yes | yes |
| Your own materials and libraries | yes | |
| Mixing materials | yes | |
| Material cards for OpenMC, Serpent, MCNP, Shift and Fispact | yes | |
| Works without OpenMC and Python | | yes |

:point_right: [Python documentation](https://neutronics-material-maker.readthedocs.io/en/latest/)

:point_right: [Rust documentation](https://docs.rs/neutronics-material-maker)

## Installation

### Conda

The recommended method for the Python package is to install from
[Conda Forge](https://conda-forge.org) which also installs all the dependencies
including OpenMC.

```bash
conda create --name new_env python=3.13
conda activate new_env
conda install neutronics_material_maker -c conda-forge
```

### Pip

The Python package can also be installed with pip. This does not install
[OpenMC](https://docs.openmc.org/en/latest/quickinstall.html), which has to be
installed separately. OpenMC is needed to make the material cards of every code.

```bash
pip install neutronics_material_maker
```

### Cargo

The Rust crate is on [crates.io](https://crates.io/crates/neutronics-material-maker)
and needs neither Python nor OpenMC.

```bash
cargo add neutronics-material-maker
```

## Features

Materials for using in neutronics codes have two main aspects; a list of
isotopes along with their abundance and the material density.

This code contains an internal collection of materials with their isotope
abundances and densities (sometimes temperature, pressure and enrichment
dependent), but you may also import your own materials collection.


## Usage - Finding Available Materials

The materials are in libraries. Two come with the package:

- `nmm` is this package's own collection of fusion materials
- `pnnl` is the [PNNL-15870 Rev. 2](https://www.pnnl.gov/main/publications/external/technical_reports/PNNL-15870Rev2.pdf) compendium

The same material can have different values in different libraries, so the
library always has to be named. The materials in a library can be found with the
```AvailableMaterials()``` command.

```python
import neutronics_material_maker as nmm
print(nmm.AvailableLibraries())
print(nmm.AvailableMaterials('nmm').keys())
```

### Usage - Material()

```python
import neutronics_material_maker as nmm
my_mat = nmm.Material(
    name='my_custom_material',
    isotopes={'Li6':0.5, 'Li7':0.5},
    density=2.01,
    percent_type='ao',
    density_unit='g/cm3'
)
my_mat.openmc_material
```

## Usage - Material from library

Here is an example that accesses a material from the internal collection called
eurofer which has about 60 isotopes of a density of 7.78g/cm3.

```python
import neutronics_material_maker as nmm
my_mat = nmm.Material.from_library('eurofer', library='nmm')
my_mat.openmc_material
```


## Usage - Hot Pressurised Material

For several materials within the collection the temperature and the pressure impacts the density of the material. The neutronics_material_maker adjusts the density to take temperature and the pressure into account when appropriate. Densities are calculated either by a material specific formula (for example [FLiBe](https://github.com/fusion-energy/neutronics_material_maker/blob/main/src/neutronics_material_maker/data/nmm/multiplier_and_breeder_materials.json)) or from the published equation of state of the fluid, which needs both a temperature and a pressure (for example [coolants](https://github.com/fusion-energy/neutronics_material_maker/blob/main/src/neutronics_material_maker/data/nmm/coolant_materials.json))

```python
import neutronics_material_maker as nmm
my_mat1 = nmm.Material.from_library(name='H2O', library='nmm', temperature=600, pressure=15e6)
my_mat1.openmc_material
```

## Usage - Enriched Material

Fusion breeder blankets often use lithium enriched in lithium-6. This makes the
material lighter, as lithium-6 takes up the same space as lithium-7. The density
of every lithium material in the nmm library follows the enrichment: the
ceramics, lithium-lead, the molten salts and pure lithium. For the liquids it
also follows the temperature. If you give a density yourself then it is used as
it is.

```python
import neutronics_material_maker as nmm
my_mat2 = nmm.Material.from_library(name='Li4SiO4', library='nmm', enrichment=60)
my_mat2.openmc_material
```


## Usage - Material.from_mixture

Materials can also be mixed together using the from_mixture method. This
accepts a list of ```neutronics_material_maker.Materials``` or 
```openmc.Material``` objects along with the material fractions (fracs).

```python
import neutronics_material_maker as nmm
my_mat1 = nmm.Material.from_library(name='Li4SiO4', library='nmm', packing_fraction=0.64)
my_mat2 = nmm.Material.from_library(name='Be12Ti', library='nmm')
my_mat3 = nmm.Material.from_mixture(materials=[my_mat1, my_mat2],
                        fracs=[0.4, 0.6],
                        percent_type='vo')
my_mat3.openmc_material
```


## Usage - Importing Your Own Material Library

Assuming you have a JSON file saved as ```mat_lib.json``` containing materials
defined in the same format as the
[existing materials](https://github.com/fusion-energy/neutronics_material_maker/tree/main/src/neutronics_material_maker/data)
then you can import this file into the package using
```AddMaterialFromFile()```. Another option is to use ```AddMaterialFromDir()```
to import a directory of json files. Both need a name for your library, which
can not be one of the libraries that come with the package.

```python
import neutronics_material_maker as nmm
nmm.AddMaterialFromFile('mat_lib.json', library='my_library')
nmm.AvailableMaterials('my_library') # this will print the materials in your library
```

## Usage - Exporting To Different Neutronics Codes

You can export to OpenMC, Serpent, MCNP, Shift and Fispact with the appropriate
arguments.

```python
import neutronics_material_maker as nmm
my_mat = nmm.Material.from_library('tungsten', library='nmm')

# openmc
my_mat.openmc_material

# mcnp - required a material_id to be set
my_mat.material_id = 1
my_mat.mcnp_material

# serpent
my_mat.serpent_material

# fispact - requires volume to be specified
my_mat.volume_in_cm3 = 1 / my_mat.density
my_mat.fispact_material
```

## Usage - Rust

The `NMM` and `PNNL` libraries of the crate have the same materials as the `nmm`
and `pnnl` libraries above. This example makes lithium orthosilicate enriched to
60% lithium-6:

```rust
use neutronics_material_maker::{Conditions, NMM};

fn main() -> Result<(), neutronics_material_maker::Error> {
    // the atomic masses are only used for densities that follow the enrichment
    let masses = |name: &str| match name {
        "Li" => Some(6.94),
        "Li6" => Some(6.0151),
        "Li7" => Some(7.016),
        "Si" => Some(28.085),
        "O" => Some(15.999),
        _ => None,
    };
    let conditions = Conditions { enrichment: Some(60.0), ..Default::default() };
    let ceramic = NMM.lookup("Li4SiO4")?.material(&conditions, &masses)?;
    println!("{:.3} g/cm3 {:?}", ceramic.density, ceramic.composition);
    Ok(())
}
```

It prints `2.351 g/cm3 [("Li6", 2.4), ("Li7", 1.6), ("Si", 1.0), ("O", 4.0)]`.
The crate does not write material cards, it gives the composition and the
density for you to use in your own code. There are more examples in the
[README of the crate](https://github.com/fusion-energy/neutronics_material_maker/blob/main/rust/README.md)
and in its [documentation](https://docs.rs/neutronics-material-maker).

## Further Examples

Further examples can be found in the
[neutronics workshop](https://github.com/fusion-energy/neutronics-workshop/tree/main/tasks/task_02_making_materials)
and in the [Documentation](https://neutronics-material-maker.readthedocs.io/en/latest/)


# Acknowledgement

Inspired by software projects [Pyne](https://pyne.io/) and making use of
[OpenMC](https://docs.openmc.org/en/stable/) functionality and the
[JSON](https://www.json.org/json-en.html) file format and
[PNNL](https://www.pnnl.gov/main/publications/external/technical_reports/PNNL-15870Rev2.pdf)
for many definitions.
