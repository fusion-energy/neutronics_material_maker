# neutronics-material-maker

Materials for neutronics simulations: what they are made of, their density and
where the values come from. This crate has the same materials as the
[Python package](https://github.com/fusion-energy/neutronics_material_maker) of
the same name, and reads them from the same files. It needs neither Python nor
OpenMC. The Python package can also mix materials and write the material cards of
OpenMC, Serpent, MCNP, Shift and Fispact.

```bash
cargo add neutronics-material-maker
```

There are two libraries. `NMM` has fusion materials such as structural steels,
breeders and coolants. `PNNL` is the PNNL-15870 Rev. 2 compendium.

```rust
use neutronics_material_maker::{Conditions, NMM, PNNL};

// Atomic masses are given by you, so that the densities agree with the masses
// in the rest of your calculation. They are asked for by element or by isotope,
// and only for materials whose density depends on them.
let masses = |name: &str| match name {
    "Li" => Some(6.94),
    "Li6" => Some(6.01512),
    "Li7" => Some(7.016),
    "Si" => Some(28.085),
    "O" => Some(15.999),
    _ => None,
};

let steel = PNNL.lookup("Steel, Stainless 304")?.material(&Conditions::default(), &masses)?;
assert_eq!(steel.density, 8.03); // g/cm3

let water = Conditions { temperature: Some(573.15), pressure: Some(15.5e6), ..Default::default() };
let water = NMM.lookup("H2O")?.material(&water, &masses)?;
assert!((water.density - 0.7265).abs() < 1e-3);

let enriched = Conditions { enrichment: Some(60.0), ..Default::default() };
let ceramic = NMM.lookup("Li4SiO4")?.material(&enriched, &masses)?;
assert_eq!(ceramic.composition[0], ("Li6".to_string(), 4.0 * 0.6));
# Ok::<(), neutronics_material_maker::Error>(())
```

Temperatures are in K, pressures in Pa, densities in g/cm3 and the enrichment is
the atom percent of the isotope in `Entry::enrichment_target`. A material that
needs a temperature or a pressure gives an error without it.

`Library::search` finds materials by a part of their name, and `Entry` has the
source of the values in its comment. `fluid_density` gives the density of water,
heavy water, helium, carbon dioxide, nitrogen, argon and xenon from their
equations of state.
