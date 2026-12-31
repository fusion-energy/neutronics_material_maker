//! What a material is made of, and its density.

use crate::Error;
use crate::fluids::fluid_density;
use serde::Deserialize;
use serde::de::{Deserializer, MapAccess, Visitor};
use std::marker::PhantomData;

/// The mass in g of one atomic mass unit, the value that the Python package uses.
const ATOMIC_MASS_UNIT: f64 = 1.660539040e-24;

/// What the fractions in a composition count.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
pub enum Fraction {
    /// Numbers of atoms.
    #[serde(rename = "ao")]
    Atom,
    /// Weights.
    #[serde(rename = "wo")]
    Weight,
}

/// How the density of a material is found. These are the densities with
/// natural isotopes, in g/cm3.
#[derive(Debug, Clone, PartialEq)]
pub enum Density {
    /// The same density at any temperature and pressure.
    Fixed(f64),
    /// A density that is linear in the temperature.
    Linear {
        /// The density at `temperature`.
        density: f64,
        /// The temperature in K that `density` is at.
        temperature: f64,
        /// The change in density for each K.
        slope: f64,
        /// The lowest and highest temperature that the fit was made for.
        range: (f64, f64),
        /// The density when no temperature is given.
        default: Option<f64>,
    },
    /// An equation of state, which needs a temperature and a pressure.
    EquationOfState {
        /// The name of the fluid, as for [`fluid_density`].
        fluid: String,
        /// The density when neither a temperature nor a pressure is given.
        default: Option<f64>,
    },
    /// The mass and volume of the unit cell of a crystal.
    UnitCell {
        /// How many times the chemical formula is in the cell.
        formula_units: f64,
        /// The volume of the cell in cm3.
        volume: f64,
    },
}

/// The conditions that a material is at. They are all optional, as most
/// materials do not depend on them.
#[derive(Debug, Clone, Copy, Default, PartialEq)]
pub struct Conditions {
    /// The temperature in K.
    pub temperature: Option<f64>,
    /// The pressure in Pa.
    pub pressure: Option<f64>,
    /// The atom percent of the isotope in [`Entry::enrichment_target`].
    pub enrichment: Option<f64>,
}

/// A material at given conditions.
#[derive(Debug, Clone, PartialEq)]
pub struct Material {
    /// The density in g/cm3.
    pub density: f64,
    /// Elements such as `"Fe"` or isotopes such as `"Li6"`, and how much there
    /// is of each. The amounts do not have to add up to 1.
    pub composition: Vec<(String, f64)>,
    /// What the amounts in the composition count.
    pub fraction: Fraction,
    /// Set when the density is extrapolated outside the range of its equation.
    pub warning: Option<String>,
}

/// A material in a library.
#[derive(Debug, Clone, PartialEq)]
pub struct Entry {
    /// The name of the material.
    pub name: String,
    /// Where the composition and density come from.
    pub comment: String,
    /// The number of the material in the PNNL report.
    pub number: Option<u32>,
    /// The chemical formula, if the source has one.
    pub formula: Option<String>,
    /// The natural composition: elements such as `"Fe"` or isotopes such as
    /// `"Li6"`, and how much there is of each.
    pub composition: Vec<(String, f64)>,
    /// What the amounts in the composition count.
    pub fraction: Fraction,
    /// How the density is found.
    pub density: Density,
    /// The isotope that can be enriched.
    pub enrichment_target: Option<String>,
}

impl Entry {
    /// The material at the given conditions.
    ///
    /// `masses` gives the atomic mass of an element or an isotope. It is only
    /// used for materials that are enriched or that have a unit cell.
    pub fn material(
        &self,
        conditions: &Conditions,
        masses: &dyn Fn(&str) -> Option<f64>,
    ) -> Result<Material, Error> {
        for (quantity, value) in [
            ("temperature", conditions.temperature),
            ("pressure", conditions.pressure),
        ] {
            if value.is_some_and(|value| !(value.is_finite() && value > 0.0)) {
                return Err(Error(format!("the {quantity} must be greater than 0")));
            }
        }
        let (mut density, warning) = self.natural_density(conditions, masses)?;
        let mut composition = self.composition.clone();
        if let Some(percent) = conditions.enrichment {
            composition = self.enriched(percent)?;
            // Isotopes of an element take up the same space, so the density
            // changes by as much as the mass of the same number of atoms.
            density *= mass(&composition, masses)? / mass(&self.composition, masses)?;
        }
        Ok(Material {
            density,
            composition,
            fraction: self.fraction,
            warning,
        })
    }

    fn natural_density(
        &self,
        conditions: &Conditions,
        masses: &dyn Fn(&str) -> Option<f64>,
    ) -> Result<(f64, Option<String>), Error> {
        let name = &self.name;
        let needed = |value: Option<f64>, quantity: &str| {
            value.ok_or_else(|| {
                Error(format!(
                    "a {quantity} is needed to calculate the density of {name}"
                ))
            })
        };
        match &self.density {
            Density::Fixed(density) => Ok((*density, None)),
            Density::Linear {
                density,
                temperature: at,
                slope,
                range: (lowest, highest),
                default,
            } => {
                if let (None, Some(default)) = (conditions.temperature, default) {
                    return Ok((*default, None));
                }
                let temperature = needed(conditions.temperature, "temperature")?;
                let warning = (!(*lowest..=*highest).contains(&temperature)).then(|| {
                    format!(
                        "the density equation of {name} is made for {lowest} to {highest} K, \
                         and is extrapolated to {temperature} K"
                    )
                });
                Ok((density + slope * (temperature - at), warning))
            }
            Density::EquationOfState { fluid, default } => {
                if let (None, None, Some(default)) =
                    (conditions.temperature, conditions.pressure, default)
                {
                    return Ok((*default, None));
                }
                let temperature = needed(conditions.temperature, "temperature")?;
                let pressure = needed(conditions.pressure, "pressure")?;
                let (density, warning) = fluid_density(fluid, temperature, pressure)?;
                Ok((1e-3 * density, warning))
            }
            Density::UnitCell {
                formula_units,
                volume,
            } => {
                let formula = mass(&self.composition, masses)?;
                Ok((formula_units * formula * ATOMIC_MASS_UNIT / volume, None))
            }
        }
    }

    /// The composition with `percent` of the atoms of the element of
    /// `enrichment_target` being that isotope. Use this with a density of your
    /// own, as [`Entry::material`] also needs what the density depends on.
    pub fn enriched(&self, percent: f64) -> Result<Vec<(String, f64)>, Error> {
        let Some(target) = &self.enrichment_target else {
            return Err(Error(format!("{} can not be enriched", self.name)));
        };
        if !(0.0..=100.0).contains(&percent) {
            return Err(Error("the enrichment must be between 0 and 100".into()));
        }
        let (element, other) = isotope_pair(target)?;
        let part = percent / 100.0;
        let mut composition = Vec::new();
        for (key, atoms) in &self.composition {
            if key == element {
                composition.push((target.clone(), atoms * part));
                composition.push((other.to_string(), atoms * (1.0 - part)));
            } else {
                composition.push((key.clone(), *atoms));
            }
        }
        Ok(composition)
    }
}

/// The element of an isotope that can be enriched, and its other isotope.
fn isotope_pair(target: &str) -> Result<(&'static str, &'static str), Error> {
    match target {
        "Li6" => Ok(("Li", "Li7")),
        "Li7" => Ok(("Li", "Li6")),
        _ => Err(Error(format!("enriching in {target} is not supported"))),
    }
}

/// The mass of the atoms in a composition of numbers of atoms.
fn mass(composition: &[(String, f64)], masses: &dyn Fn(&str) -> Option<f64>) -> Result<f64, Error> {
    composition
        .iter()
        .map(|(key, atoms)| {
            let mass = masses(key).ok_or_else(|| Error(format!("no atomic mass for {key}")))?;
            Ok(atoms * mass)
        })
        .sum()
}

/// The numbers of atoms in a chemical formula such as `"Li4SiO4"`, in the order
/// that the elements first appear.
fn atoms_in(formula: &str) -> Result<Vec<(String, f64)>, Error> {
    let wrong = || Error(format!("can not read the chemical formula {formula}"));
    let mut atoms: Vec<(String, f64)> = Vec::new();
    let mut rest = formula;
    while !rest.is_empty() {
        if !rest.starts_with(|c: char| c.is_ascii_uppercase()) {
            return Err(wrong());
        }
        let end = |s: &str, more: fn(&char) -> bool| s.chars().take_while(more).count();
        let (element, after) = rest.split_at(1 + end(&rest[1..], char::is_ascii_lowercase));
        let (count, after) = after.split_at(end(after, char::is_ascii_digit));
        let count = if count.is_empty() {
            1.0
        } else {
            count.parse().map_err(|_| wrong())?
        };
        match atoms.iter_mut().find(|(known, _)| known == element) {
            Some((_, total)) => *total += count,
            None => atoms.push((element.to_string(), count)),
        }
        rest = after;
    }
    if atoms.is_empty() {
        return Err(wrong());
    }
    Ok(atoms)
}

/// A JSON object as a list, which keeps the order of the file.
#[derive(Debug)]
pub(crate) struct Ordered<T>(pub Vec<(String, T)>);

impl<'de, T: Deserialize<'de>> Deserialize<'de> for Ordered<T> {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        struct Pairs<T>(PhantomData<T>);
        impl<'de, T: Deserialize<'de>> Visitor<'de> for Pairs<T> {
            type Value = Ordered<T>;
            fn expecting(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
                f.write_str("an object")
            }
            fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> Result<Self::Value, A::Error> {
                let mut pairs = Vec::new();
                while let Some(pair) = map.next_entry()? {
                    pairs.push(pair);
                }
                Ok(Ordered(pairs))
            }
        }
        deserializer.deserialize_map(Pairs(PhantomData))
    }
}

/// A material as it is in the data files. An unknown field is an error, so that
/// a new one can not be added to the files and missed here.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct RawEntry {
    number: Option<u32>,
    formula: Option<String>,
    comment: String,
    percent_type: Fraction,
    density_unit: RawUnit,
    density: Option<RawDensity>,
    atoms_per_unit_cell: Option<f64>,
    volume_of_unit_cell_cm3: Option<f64>,
    chemical_equation: Option<String>,
    elements: Option<Ordered<f64>>,
    isotopes: Option<Ordered<f64>>,
    enrichment_target: Option<String>,
    enrichment_type: Option<Fraction>,
}

#[derive(Debug, Clone, Copy, Deserialize)]
enum RawUnit {
    #[serde(rename = "g/cm3")]
    GramPerCm3,
    #[serde(rename = "kg/m3")]
    KilogramPerM3,
}

#[derive(Debug, Deserialize)]
#[serde(untagged)]
enum RawDensity {
    Fixed(f64),
    Calculated(RawCalculated),
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct RawCalculated {
    default: Option<f64>,
    linear: Option<RawLinear>,
    equation_of_state: Option<String>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct RawLinear {
    density: f64,
    temperature: f64,
    slope: f64,
    min_temperature: f64,
    max_temperature: f64,
}

impl Entry {
    pub(crate) fn new(name: &str, raw: RawEntry) -> Result<Entry, Error> {
        let unit = match raw.density_unit {
            RawUnit::GramPerCm3 => 1.0,
            RawUnit::KilogramPerM3 => 1e-3,
        };
        let cell = raw.atoms_per_unit_cell.zip(raw.volume_of_unit_cell_cm3);
        let density = match (raw.density, cell) {
            (Some(RawDensity::Fixed(density)), None) => Density::Fixed(unit * density),
            (Some(RawDensity::Calculated(calculated)), None) => {
                let default = calculated.default.map(|density| unit * density);
                match (calculated.linear, calculated.equation_of_state) {
                    (Some(fit), None) => Density::Linear {
                        density: unit * fit.density,
                        temperature: fit.temperature,
                        slope: unit * fit.slope,
                        range: (fit.min_temperature, fit.max_temperature),
                        default,
                    },
                    (None, Some(fluid)) => Density::EquationOfState { fluid, default },
                    _ => return Err(Error("needs one density equation".into())),
                }
            }
            (None, Some((formula_units, volume))) => Density::UnitCell {
                formula_units,
                volume,
            },
            _ => return Err(Error("needs either a density or a unit cell".into())),
        };
        let mut composition = Vec::new();
        for part in [raw.isotopes, raw.elements].into_iter().flatten() {
            composition.extend(part.0);
        }
        if let Some(formula) = &raw.chemical_equation {
            composition.extend(atoms_in(formula)?);
        }
        // both of these count atoms
        let atoms_needed = raw.enrichment_target.is_some() || cell.is_some();
        if atoms_needed && raw.percent_type != Fraction::Atom
            || raw.enrichment_target.is_some() && raw.enrichment_type != Some(Fraction::Atom)
        {
            return Err(Error("needs atom fractions".into()));
        }
        Ok(Entry {
            name: name.to_string(),
            comment: raw.comment,
            number: raw.number,
            formula: raw.chemical_equation.or(raw.formula),
            composition,
            fraction: raw.percent_type,
            density,
            enrichment_target: raw.enrichment_target,
        })
    }
}
