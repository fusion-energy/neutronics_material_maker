//! What the libraries hold, and how their densities follow the conditions.

use neutronics_material_maker::{Conditions, Density, Entry, NMM, PNNL, libraries};

fn masses(name: &str) -> Option<f64> {
    Some(match name {
        "Li" => 6.94,
        "Li6" => 6.0151229,
        "Li7" => 7.0160034,
        "O" => 15.999,
        "F" => 18.998,
        "Be" => 9.0122,
        "Na" => 22.99,
        "Si" => 28.085,
        "K" => 39.098,
        "Ti" => 47.867,
        "Zr" => 91.224,
        "Pb" => 207.2,
        _ => return None,
    })
}

fn density(entry: &Entry, conditions: Conditions) -> f64 {
    entry.material(&conditions, &masses).unwrap().density
}

fn at(temperature: f64) -> Conditions {
    Conditions {
        temperature: Some(temperature),
        ..Default::default()
    }
}

#[test]
fn every_entry_is_complete() {
    assert_eq!(PNNL.entries().len(), 411);
    assert!(NMM.entries().len() >= 64);
    for library in libraries() {
        for entry in library.entries() {
            assert!(!entry.composition.is_empty(), "{}", entry.name);
            // the PNNL report rounds two traces to zero
            assert!(entry.composition.iter().all(|(_, amount)| *amount >= 0.0));
            assert!(entry.composition.iter().any(|(_, amount)| *amount > 0.0));
            assert!(!entry.comment.is_empty(), "{}", entry.name);
            assert_eq!(
                library
                    .entries()
                    .iter()
                    .filter(|e| e.name == entry.name)
                    .count(),
                1
            );
        }
    }
}

#[test]
fn unknown_names_are_errors_with_suggestions() {
    let error = |name| PNNL.lookup(name).unwrap_err().to_string();
    assert!(error("Steel Stainless 304").contains("'Steel, Stainless 304'"));
    assert!(error("eurofer").contains("It is in the nmm library"));
    assert_eq!(error("zzz"), "no material named 'zzz' in the pnnl library");
    assert!(
        PNNL.search("stainless 304")
            .contains(&"Steel, Stainless 304")
    );
}

#[test]
fn ceramics_have_the_density_of_their_unit_cell() {
    let ceramic = NMM.lookup("Li4SiO4").unwrap();
    assert!(matches!(ceramic.density, Density::UnitCell { .. }));
    assert!((density(ceramic, Conditions::default()) - 2.393).abs() < 1e-3);
}

#[test]
fn enrichment_changes_the_mass_but_not_the_number_of_atoms() {
    let mut enrichable = 0;
    for entry in NMM
        .entries()
        .iter()
        .filter(|e| e.enrichment_target.is_some())
    {
        enrichable += 1;
        let natural = entry.material(&at(900.0), &masses).unwrap();
        let enriched = Conditions {
            enrichment: Some(90.0),
            ..at(900.0)
        };
        let enriched = entry.material(&enriched, &masses).unwrap();
        let mass = |composition: &[(String, f64)]| -> f64 {
            composition
                .iter()
                .map(|(key, n)| n * masses(key).unwrap())
                .sum()
        };
        let atoms = natural.density / mass(&natural.composition);
        let enriched_atoms = enriched.density / mass(&enriched.composition);
        assert!(
            (enriched_atoms / atoms - 1.0).abs() < 1e-12,
            "{}",
            entry.name
        );
        assert!(enriched.density < natural.density);
    }
    assert_eq!(enrichable, 10);
}

#[test]
fn conditions_that_are_missing_or_wrong_are_errors() {
    let error = |name, conditions| {
        let entry = NMM.lookup(name).unwrap();
        entry
            .material(&conditions, &masses)
            .unwrap_err()
            .to_string()
    };
    assert!(error("FLiBe", Conditions::default()).contains("a temperature is needed"));
    assert!(error("H2O", at(300.0)).contains("a pressure is needed"));
    assert!(error("H2O", at(-1.0)).contains("must be greater than 0"));
    let enriched = |percent| Conditions {
        enrichment: Some(percent),
        ..Default::default()
    };
    assert!(error("eurofer", enriched(50.0)).contains("can not be enriched"));
    assert!(error("Li4SiO4", enriched(101.0)).contains("between 0 and 100"));
    let ceramic = NMM.lookup("Li4SiO4").unwrap();
    let error = ceramic
        .material(&Conditions::default(), &|_| None)
        .unwrap_err();
    assert_eq!(error.to_string(), "no atomic mass for Li");
}

#[test]
fn a_default_is_used_without_a_temperature() {
    let lead_lithium = NMM.lookup("Pb-17Li").unwrap();
    assert_eq!(density(lead_lithium, Conditions::default()), 9.84);
    assert!((density(lead_lithium, at(600.0)) - 9.806044).abs() < 1e-9);
    let hot = lead_lithium.material(&at(1200.0), &masses).unwrap();
    assert!(hot.warning.unwrap().contains("508 to 880 K"));
}

#[test]
fn pnnl_entries_have_the_number_and_formula_of_the_report() {
    let numbers: Vec<u32> = PNNL.entries().iter().filter_map(|e| e.number).collect();
    assert_eq!(numbers, (1..=411).collect::<Vec<u32>>());
    assert_eq!(
        PNNL.entries()
            .iter()
            .filter(|e| e.formula.is_some())
            .count(),
        227
    );
    let water = PNNL.lookup("Water, Liquid").unwrap();
    assert_eq!(water.formula.as_deref(), Some("H2O"));
    assert_eq!(NMM.lookup("H2O").unwrap().formula.as_deref(), Some("H2O"));
    assert!(PNNL.url.starts_with("https://") && NMM.url.starts_with("https://"));
}

#[test]
fn a_composition_can_be_enriched_without_a_density() {
    let lithium = NMM.lookup("Li").unwrap();
    let enriched = lithium.enriched(60.0).unwrap();
    assert_eq!(enriched[0], ("Li6".to_string(), 0.6));
    assert_eq!(enriched[1].0, "Li7");
    assert!((enriched[1].1 - 0.4).abs() < 1e-12);
    assert!(NMM.lookup("copper").unwrap().enriched(60.0).is_err());
}
