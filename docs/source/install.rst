Installation
============

Install (conda)
---------------

This is the recommended method for the Python package, as it also installs
OpenMC. It needs `Miniforge <https://conda-forge.org/download/>`_ or another
version of conda.

.. code-block:: bash

   conda create --name new_env python=3.13
   conda activate new_env
   conda install -c conda-forge neutronics_material_maker

Now you should be ready to import neutronics_material_maker from your new Python
environment.

Install (pip)
-------------

This does not install OpenMC, which is needed to make the material cards of every
code. See the `OpenMC installation guide
<https://docs.openmc.org/en/latest/quickinstall.html>`_.

.. code-block:: bash

   pip install neutronics_material_maker

Install (Rust)
--------------

The Rust crate needs neither Python nor OpenMC. See :doc:`rust`.

.. code-block:: bash

   cargo add neutronics-material-maker
