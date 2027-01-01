Rust crate
==========

The materials can be used from Rust with the `neutronics-material-maker
<https://crates.io/crates/neutronics-material-maker>`_ crate. It reads the same
data files as the Python package and gives the same densities, and needs neither
Python nor OpenMC.

.. code-block:: bash

   cargo add neutronics-material-maker

The libraries ``NMM`` and ``PNNL`` have the materials of the ``nmm`` and ``pnnl``
libraries of the Python package, which are listed in :doc:`material_list`. This
example makes lithium orthosilicate enriched to 60% lithium-6.

.. code-block:: rust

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

It prints

.. code-block:: text

   2.351 g/cm3 [("Li6", 2.4), ("Li7", 1.6), ("Si", 1.0), ("O", 4.0)]

The temperature in K, the pressure in Pa and the enrichment in atom percent are
set with ``Conditions``. A material that needs a temperature or a pressure gives
an error without it.

The crate does not mix materials or write the material cards of neutronics codes.
It gives the composition and the density for you to use in your own code. All of
its functions are described on `docs.rs
<https://docs.rs/neutronics-material-maker>`_.
