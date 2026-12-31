//! Makes the materials that are asked for on the standard input, as JSON, and
//! prints them. rust/tests/test_against_python.py uses this to check that the
//! crate and the Python package agree.

use neutronics_material_maker::{Conditions, Fraction, libraries};
use serde::Deserialize;
use serde_json::{Value, json};
use std::collections::HashMap;

#[derive(Deserialize)]
struct Input {
    masses: HashMap<String, f64>,
    cases: Vec<Case>,
}

#[derive(Deserialize)]
struct Case {
    library: String,
    name: String,
    temperature: Option<f64>,
    pressure: Option<f64>,
    enrichment: Option<f64>,
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let input: Input = serde_json::from_reader(std::io::stdin())?;
    let masses = |name: &str| input.masses.get(name).copied();
    let make = |case: &Case| -> Result<Value, Box<dyn std::error::Error>> {
        let library = libraries()
            .into_iter()
            .find(|library| library.name == case.library)
            .ok_or("no such library")?;
        let conditions = Conditions {
            temperature: case.temperature,
            pressure: case.pressure,
            enrichment: case.enrichment,
        };
        let entry = library.lookup(&case.name)?;
        let material = entry.material(&conditions, &masses)?;
        Ok(json!({
            "density": material.density,
            "composition": material.composition,
            "percent_type": match material.fraction {
                Fraction::Atom => "ao",
                Fraction::Weight => "wo",
            },
            "warning": material.warning,
            "comment": entry.comment,
        }))
    };
    let names: HashMap<&str, Vec<&str>> = libraries()
        .into_iter()
        .map(|library| {
            let names = library.entries().iter().map(|entry| entry.name.as_str());
            (library.name, names.collect())
        })
        .collect();
    let materials: Vec<Value> = input
        .cases
        .iter()
        .map(|case| make(case).unwrap_or_else(|error| json!({ "error": error.to_string() })))
        .collect();
    println!("{}", json!({ "names": names, "materials": materials }));
    Ok(())
}
