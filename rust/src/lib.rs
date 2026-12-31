#![doc = include_str!("../README.md")]

mod fluids;
mod library;
mod material;

pub use fluids::fluid_density;
pub use library::{Library, NMM, PNNL, libraries};
pub use material::{Conditions, Density, Entry, Fraction, Material};

/// Why a material could not be made.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Error(String);

impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        f.write_str(&self.0)
    }
}

impl std::error::Error for Error {}
