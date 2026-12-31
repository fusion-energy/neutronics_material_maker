//! Densities of coolants from their published equations of state.
//!
//! This is the same calculation as fluids.py in the Python package, with the
//! same coefficients. The equations give the residual Helmholtz energy as a sum
//! of terms.

use crate::Error;
use serde::Deserialize;
use std::collections::BTreeMap;
use std::sync::OnceLock;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Fluid {
    #[serde(rename = "source")]
    _source: String,
    /// J/(kg K)
    gas_constant: f64,
    /// kg/m3
    critical_density: f64,
    critical_temperature: f64,
    min_temperature: f64,
    max_temperature: f64,
    max_pressure: f64,
    /// `[n, d, t, l]`
    power: Vec<[f64; 4]>,
    /// `[n, d, t, eta, epsilon, beta, gamma]`
    gaussian: Vec<[f64; 7]>,
    /// `[n, a, b, beta, A, B, C, D]`
    critical: Vec<[f64; 8]>,
}

fn fluids() -> &'static BTreeMap<String, Fluid> {
    static FLUIDS: OnceLock<BTreeMap<String, Fluid>> = OnceLock::new();
    FLUIDS.get_or_init(|| {
        serde_json::from_str(include_str!(
            "../../src/neutronics_material_maker/fluids.json"
        ))
        .expect("fluids.json")
    })
}

/// The density in kg/m3 of a fluid from its equation of state, and a warning if
/// that is outside the range of the equation.
///
/// This is the density of the liquid or the gas, whichever is stable. Freezing
/// under pressure is not checked for. The fluids are `"water"`,
/// `"heavy water"`, `"helium"`, `"carbon dioxide"`, `"nitrogen"`, `"argon"` and
/// `"xenon"`. The temperature is in K and the pressure in Pa.
pub fn fluid_density(
    name: &str,
    temperature: f64,
    pressure: f64,
) -> Result<(f64, Option<String>), Error> {
    let Some(fluid) = fluids().get(name) else {
        let names: Vec<&str> = fluids().keys().map(String::as_str).collect();
        return Err(Error(format!(
            "no fluid named {name}, the fluids are {}",
            names.join(", ")
        )));
    };
    if !(pressure.is_finite() && pressure > 0.0) {
        return Err(Error("the pressure must be greater than 0".into()));
    }
    if !(temperature.is_finite() && temperature >= fluid.min_temperature) {
        return Err(Error(format!(
            "{name} at {temperature} K is below {} K, the lowest temperature of its \
             density equation",
            fluid.min_temperature
        )));
    }
    let warning =
        (temperature > fluid.max_temperature || pressure > fluid.max_pressure).then(|| {
            format!(
                "the density equation of {name} is made for up to {} K and {:e} Pa, and is \
             extrapolated to {temperature} K and {pressure:e} Pa",
                fluid.max_temperature, fluid.max_pressure
            )
        });

    // Below the critical temperature the pressure goes up, down and up again
    // with density. The first rise is the gas and the last the liquid, and in
    // between the fluid is not stable. Above it there is one rise, found twice.
    let gas = fluid.search(temperature, pressure, 1.03);
    let liquid = fluid.search(temperature, pressure, 0.98);
    let (gas, liquid) = match (gas, liquid) {
        (Some(gas), Some(liquid)) => (gas, liquid),
        (Some(density), None) | (None, Some(density)) => return Ok((density, warning)),
        (None, None) => {
            return Err(Error(format!(
                "no density found for {name} at {temperature} K and {pressure:e} Pa"
            )));
        }
    };
    if liquid - gas < 1e-6 * liquid {
        return Ok((liquid, warning));
    }

    // The stable phase has the lower Gibbs energy. Where the two are equal the
    // fluid boils, and a difference of 0.001 is 0.1% in pressure, or more near
    // the critical point.
    let difference = fluid.gibbs(liquid, temperature) - fluid.gibbs(gas, temperature);
    if difference.abs() < 1e-3 {
        return Err(Error(format!(
            "{name} boils at {temperature} K and {pressure:e} Pa, where it is a liquid of \
             {liquid:.1} kg/m3 or a gas of {gas:.4} kg/m3. Change the temperature or pressure, \
             or set the density"
        )));
    }
    Ok((if difference < 0.0 { liquid } else { gas }, warning))
}

impl Fluid {
    /// The residual Helmholtz energy over RT, and its derivative with the
    /// reduced density multiplied by the reduced density.
    fn residual(&self, density: f64, temperature: f64) -> (f64, f64) {
        let delta = density / self.critical_density;
        let tau = self.critical_temperature / temperature;
        let (mut energy, mut slope) = (0.0, 0.0);
        for &[n, d, t, l] in &self.power {
            let decay = if l > 0.0 { delta.powf(l) } else { 0.0 };
            let term = n * delta.powf(d) * tau.powf(t) * (-decay).exp();
            energy += term;
            slope += term * (d - l * decay);
        }
        for &[n, d, t, eta, epsilon, beta, gamma] in &self.gaussian {
            let bell = (-eta * (delta - epsilon).powi(2) - beta * (tau - gamma).powi(2)).exp();
            let term = n * delta.powf(d) * tau.powf(t) * bell;
            energy += term;
            slope += term * (d - 2.0 * eta * delta * (delta - epsilon));
        }
        let x = (delta - 1.0).powi(2);
        for &[n, a, b, beta, big_a, big_b, big_c, big_d] in &self.critical {
            let theta = 1.0 - tau + big_a * x.powf(0.5 / beta);
            let distance = theta.powi(2) + big_b * x.powf(a);
            // the critical point, where the term vanishes
            if distance == 0.0 {
                continue;
            }
            let bell = (-big_c * x - big_d * (tau - 1.0).powi(2)).exp();
            let term = n * distance.powf(b) * delta * bell;
            energy += term;
            slope += term * (1.0 - 2.0 * big_c * delta * (delta - 1.0));
            if x > 0.0 {
                let change = big_a * theta / beta * x.powf(0.5 / beta) + big_b * a * x.powf(a);
                slope += term * delta * b * 2.0 * change / (delta - 1.0) / distance;
            }
        }
        (energy, slope)
    }

    /// The pressure in Pa.
    fn pressure(&self, density: f64, temperature: f64) -> f64 {
        let (_, slope) = self.residual(density, temperature);
        density * self.gas_constant * temperature * (1.0 + slope)
    }

    /// The Gibbs energy over RT, less a part that only depends on temperature.
    fn gibbs(&self, density: f64, temperature: f64) -> f64 {
        let (energy, slope) = self.residual(density, temperature);
        energy + slope + density.ln()
    }

    /// The density that gives the pressure, stepping up from a thin gas or down
    /// from a dense liquid, or `None` if the pressure turns back before that.
    fn search(&self, temperature: f64, pressure: f64, step: f64) -> Option<f64> {
        let up = step > 1.0;
        // The start has to be thin enough to be a gas at any temperature. The
        // first to turn back is water near 273 K, at 0.0003 of the critical
        // density.
        let mut density = if up { 0.0001 } else { 4.0 } * self.critical_density;
        // start on the far side of the pressure
        while (self.pressure(density, temperature) < pressure) != up {
            density /= step;
            if !density.is_normal() {
                return None;
            }
        }
        let mut last = self.pressure(density, temperature);
        while (last < pressure) == up {
            density *= step;
            let here = self.pressure(density, temperature);
            if !here.is_finite() || (here > last) != up {
                return None;
            }
            last = here;
        }

        let (mut low, mut high) = (density.min(density / step), density.max(density / step));
        while high - low > 1e-13 * high {
            let middle = 0.5 * (low + high);
            if !(low < middle && middle < high) {
                break;
            }
            if self.pressure(middle, temperature) < pressure {
                low = middle;
            } else {
                high = middle;
            }
        }
        Some(0.5 * (low + high))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The values in table 7 of the IAPWS-95 release, for checking programs.
    #[test]
    fn water_has_the_pressures_of_the_release() {
        let water = &fluids()["water"];
        for (temperature, density, pressure) in [
            (300.0, 996.556, 0.992418352e5),
            (300.0, 1005.308, 0.200022515e8),
            (500.0, 0.4350, 0.999679423e5),
            (500.0, 838.025, 0.100003858e8),
            (647.0, 358.0, 0.220384756e8),
            (900.0, 0.2410, 0.100062559e6),
            (900.0, 870.769, 0.700000006e9),
        ] {
            let found = water.pressure(density, temperature);
            assert!(
                (found / pressure - 1.0).abs() < 1e-8,
                "{temperature} K: {found}"
            );
        }
    }

    #[test]
    fn every_search_ends() {
        for (name, fluid) in fluids() {
            for temperature in [fluid.min_temperature, 300.0, 1e4, 1e6, 1e12] {
                for pressure in [1e-300, 1e-6, 1.0, 1e5, 1e9, 1e13, 1e300] {
                    if let Ok((density, _)) = fluid_density(name, temperature, pressure) {
                        assert!(density.is_finite() && density > 0.0);
                    }
                }
            }
        }
    }

    #[test]
    fn unusable_conditions_are_errors() {
        let error = |name, t, p| fluid_density(name, t, p).unwrap_err().to_string();
        assert!(error("coffee", 300.0, 1e5).contains("the fluids are argon"));
        assert!(error("water", 250.0, 1e5).contains("lowest temperature"));
        assert!(error("water", f64::NAN, 1e5).contains("lowest temperature"));
        assert!(error("water", 300.0, 0.0).contains("greater than 0"));
        assert!(error("water", 373.124, 101325.0).contains("boils"));
        let (_, warning) = fluid_density("helium", 5000.0, 1e6).unwrap();
        assert!(warning.unwrap().contains("extrapolated"));
    }
}
