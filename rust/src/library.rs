//! The libraries of materials, read from the data files of the Python package.

use crate::material::{Entry, RawEntry};
use crate::{Error, material};
use std::sync::OnceLock;

/// A named collection of materials.
pub struct Library {
    /// The name of the library, `"nmm"` or `"pnnl"`.
    pub name: &'static str,
    /// A short citation for the library as a whole. Most materials in [`NMM`]
    /// have their own source, in [`Entry::comment`].
    pub citation: &'static str,
    /// Where the library can be read.
    pub url: &'static str,
    files: &'static [&'static str],
    entries: OnceLock<Vec<Entry>>,
}

macro_rules! data {
    ($($file:literal),* $(,)?) => {
        &[$(include_str!(concat!("../../src/neutronics_material_maker/data/", $file))),*]
    };
}

/// Fusion materials collected by this package, each with its own source.
pub static NMM: Library = Library::new(
    "nmm",
    "neutronics_material_maker",
    "https://github.com/fusion-energy/neutronics_material_maker",
    data![
        "nmm/breeder_materials.json",
        "nmm/breeder_materials_with_crystal_structure.json",
        "nmm/coolant_materials.json",
        "nmm/insulators.json",
        "nmm/magnet_materials.json",
        "nmm/moderators.json",
        "nmm/multiplier_and_breeder_materials.json",
        "nmm/multiplier_materials.json",
        "nmm/plasma_material.json",
        "nmm/scintillators.json",
        "nmm/structural_materials.json",
    ],
);

/// The Compendium of Material Composition Data for Radiation Transport
/// Modeling, PNNL-15870 Rev. 2.
pub static PNNL: Library = Library::new(
    "pnnl",
    "PNNL-15870, Rev. 2",
    "https://www.pnnl.gov/main/publications/external/technical_reports/PNNL-15870Rev2.pdf",
    data!["pnnl/pnnl_materials.json"],
);

/// Every library.
pub fn libraries() -> [&'static Library; 2] {
    [&NMM, &PNNL]
}

impl Library {
    const fn new(
        name: &'static str,
        citation: &'static str,
        url: &'static str,
        files: &'static [&'static str],
    ) -> Self {
        Library {
            name,
            citation,
            url,
            files,
            entries: OnceLock::new(),
        }
    }

    /// Every material, in the order of the data files. They are read once, on
    /// first use.
    pub fn entries(&self) -> &[Entry] {
        self.entries.get_or_init(|| {
            let read = |file: &&str| {
                let material::Ordered(entries) =
                    serde_json::from_str::<material::Ordered<RawEntry>>(file)
                        .unwrap_or_else(|e| panic!("data file of {}: {e}", self.name));
                entries
            };
            self.files
                .iter()
                .flat_map(read)
                .map(|(name, raw)| {
                    Entry::new(&name, raw).unwrap_or_else(|e| panic!("data of {name}: {e}"))
                })
                .collect()
        })
    }

    /// The material with exactly this name.
    pub fn entry(&self, name: &str) -> Option<&Entry> {
        self.entries().iter().find(|entry| entry.name == name)
    }

    /// The names of the materials that contain `query`, in any case.
    pub fn search(&self, query: &str) -> Vec<&str> {
        let query = query.to_lowercase();
        self.entries()
            .iter()
            .map(|entry| entry.name.as_str())
            .filter(|name| name.to_lowercase().contains(&query))
            .collect()
    }

    /// The material with exactly this name, or an error with the names that
    /// share the most words with it.
    pub fn lookup(&self, name: &str) -> Result<&Entry, Error> {
        if let Some(entry) = self.entry(name) {
            return Ok(entry);
        }
        let mut message = format!("no material named '{name}' in the {} library", self.name);
        let elsewhere = libraries().into_iter().find(|l| l.entry(name).is_some());
        if let Some(library) = elsewhere {
            message += &format!(". It is in the {} library", library.name);
            return Err(Error(message));
        }
        let query = name.to_lowercase();
        let words: Vec<&str> = query
            .split(|c: char| !c.is_alphanumeric())
            .filter(|word| word.len() > 2)
            .collect();
        let shared = |entry: &Entry| {
            let name = entry.name.to_lowercase();
            words.iter().filter(|word| name.contains(**word)).count()
        };
        let most = self.entries().iter().map(shared).max().unwrap_or(0);
        if most > 0 {
            let close: Vec<String> = self
                .entries()
                .iter()
                .filter(|entry| shared(entry) == most)
                .take(5)
                .map(|entry| format!("'{}'", entry.name))
                .collect();
            message += &format!(". Did you mean {}?", close.join(", "));
        }
        Err(Error(message))
    }
}
