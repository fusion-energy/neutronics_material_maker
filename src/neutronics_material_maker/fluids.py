"""Densities of coolants from their published equations of state.

fluids.json has the coefficients of each equation, and the publication they are
from. The equations all give the residual Helmholtz energy as a sum of terms:

    power:    [n, d, t, l]
    gaussian: [n, d, t, eta, epsilon, beta, gamma]
    critical: [n, a, b, beta, A, B, C, D]

fluids.json is not in the data directory, as every file there is read as a
collection of materials.
"""

import json
import warnings
from math import exp, log
from pathlib import Path

FLUIDS = json.loads((Path(__file__).parent / "fluids.json").read_text())


def _residual(fluid: dict, density: float, temperature: float) -> tuple:
    """The residual Helmholtz energy over RT, and its derivative with the
    reduced density multiplied by the reduced density"""
    delta = density / fluid["critical_density"]
    tau = fluid["critical_temperature"] / temperature
    energy = slope = 0.0
    for n, d, t, l in fluid["power"]:
        decay = delta**l if l else 0.0
        term = n * delta**d * tau**t * exp(-decay)
        energy += term
        slope += term * (d - l * decay)
    for n, d, t, eta, epsilon, beta, gamma in fluid["gaussian"]:
        bell = exp(-eta * (delta - epsilon) ** 2 - beta * (tau - gamma) ** 2)
        term = n * delta**d * tau**t * bell
        energy += term
        slope += term * (d - 2 * eta * delta * (delta - epsilon))
    x = (delta - 1) ** 2
    for n, a, b, beta, A, B, C, D in fluid["critical"]:
        theta = 1 - tau + A * x ** (0.5 / beta)
        distance = theta**2 + B * x**a
        if distance == 0:  # the critical point, where the term vanishes
            continue
        term = n * distance**b * delta * exp(-C * x - D * (tau - 1) ** 2)
        energy += term
        slope += term * (1 - 2 * C * delta * (delta - 1))
        if x > 0:
            change = A * theta / beta * x ** (0.5 / beta) + B * a * x**a
            slope += term * delta * b * 2 * change / (delta - 1) / distance
    return energy, slope


def fluid_pressure(name: str, density: float, temperature: float) -> float:
    """The pressure in Pa of a fluid at a density in kg/m3 and temperature in K"""
    fluid = FLUIDS[name]
    slope = _residual(fluid, density, temperature)[1]
    return density * fluid["gas_constant"] * temperature * (1 + slope)


def fluid_density(name: str, temperature: float, pressure: float) -> float:
    """The density of a fluid from its equation of state.

    Args:
        name: One of the fluids in fluids.json, e.g. "water".
        temperature: The temperature in K.
        pressure: The pressure in Pa.

    Returns:
        The density in kg/m3 of the liquid or the gas, whichever is stable.
        Freezing under pressure is not checked for.
    """
    if name not in FLUIDS:
        raise ValueError(f"no fluid named {name}, the fluids are {list(FLUIDS)}")
    fluid = FLUIDS[name]
    if pressure <= 0:
        raise ValueError("Material.pressure must be greater than 0")
    if temperature < fluid["min_temperature"]:
        raise ValueError(
            f"{name} at {temperature} K is below {fluid['min_temperature']} K, the "
            "lowest temperature of its density equation"
        )
    if temperature > fluid["max_temperature"] or pressure > fluid["max_pressure"]:
        warnings.warn(
            f"the density equation of {name} is made for up to "
            f"{fluid['max_temperature']} K and {fluid['max_pressure']:g} Pa, and "
            f"is extrapolated to {temperature} K and {pressure:g} Pa"
        )

    # Below the critical temperature the pressure goes up, down and up again
    # with density. The first rise is the gas and the last the liquid, and in
    # between the fluid is not stable. Above it there is one rise, found twice.
    gas = _search(name, temperature, pressure, 1.03)
    liquid = _search(name, temperature, pressure, 0.98)
    if gas is None or liquid is None:
        return liquid or gas
    if liquid - gas < 1e-6 * liquid:
        return liquid

    # The stable phase has the lower Gibbs energy. Where the two are equal the
    # fluid boils, and a difference of 0.001 is 0.1% in pressure, or more
    # near the critical point.
    difference = _gibbs(fluid, liquid, temperature) - _gibbs(fluid, gas, temperature)
    if abs(difference) < 1e-3:
        raise ValueError(
            f"{name} boils at {temperature} K and {pressure:g} Pa, where it is a "
            f"liquid of {liquid:.4g} kg/m3 or a gas of {gas:.4g} kg/m3. Change the "
            "temperature or pressure, or set the density"
        )
    return liquid if difference < 0 else gas


def _gibbs(fluid: dict, density: float, temperature: float) -> float:
    """The Gibbs energy over RT, less a part that only depends on temperature"""
    energy, slope = _residual(fluid, density, temperature)
    return energy + slope + log(density)


def _search(name: str, temperature: float, pressure: float, step: float):
    """The density that gives the pressure, stepping up from a thin gas or down
    from a dense liquid, or None if the pressure turns back before that"""
    up = step > 1
    # The start has to be thin enough to be a gas at any temperature. The first
    # to turn back is water near 273 K, at 0.0003 of the critical density.
    density = (0.0001 if up else 4) * FLUIDS[name]["critical_density"]
    # start on the far side of the pressure
    while (fluid_pressure(name, density, temperature) < pressure) != up:
        density /= step
    last = fluid_pressure(name, density, temperature)
    while (last < pressure) == up:
        density *= step
        here = fluid_pressure(name, density, temperature)
        if (here > last) != up:
            return None
        last = here

    low, high = sorted((density, density / step))
    while high - low > 1e-13 * high:
        middle = 0.5 * (low + high)
        if not low < middle < high:
            break
        if fluid_pressure(name, middle, temperature) < pressure:
            low = middle
        else:
            high = middle
    return 0.5 * (low + high)
