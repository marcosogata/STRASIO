<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/marca/svg/strasio-horizontal-negativo.svg">
    <img src="docs/marca/svg/strasio-horizontal.svg" alt="STRASIO" width="420">
  </picture>
</h1>

STRASIO (STRuctural Analysis SuIte and Optimization) is a software to help structural engineers in their designs, offering an open-source option to verify and understand the calculations and procedures.

> **Status:** version 0.1. The quick check of single sawn or round timber members works from Python code. The graphical interface and the PDF report come in version 0.2.

## Installation

Requires Python 3.12 or newer and Git.

```
python -m pip install git+https://github.com/marcosogata/STRASIO
```

## Window

The window, in Portuguese, is under development for version 0.2. It already checks beams. To try it, install the program with its window library and open it:

```
python -m pip install "strasio[app] @ git+https://github.com/marcosogata/STRASIO"
python -m strasio.app
```

## Quick check of a beam from Python

Does a 150 × 400 mm C24 pine beam, 5 m long, carry a permanent load of 500 kg/m in moisture class 2?

```python
from strasio.codes.nbr7190 import structural_class
from strasio.codes.nbr8681 import PermanentAction, PermanentType
from strasio.core import Member, RectangularSection
from strasio.quick_check import check_beam

beam = Member(
    section=RectangularSection(b=150, h=400),  # mm
    material=structural_class("C24"),
    length=5000,  # mm
)
dead = PermanentAction("dead load", PermanentType.GENERAL_CONSTRUCTION)

report = check_beam(beam, {dead: 4.905}, moisture=2)  # kN/m

print(report.passes, report.governing.name)
for check in report.checks:
    print(f"{check.name}: {check.ratio:.0%}")
print("Not checked:", *report.not_checked, sep="\n- ")
```

Each check also holds its calculation, formula by formula, in `check.steps`:

```python
for step in report["bending"].steps:
    print(step.result.symbol, "=", step.formula, "=", step.result.value, step.result.unit)
```

The beam can also be a cantilever, fixed at both ends, or fixed at one end and simply supported at the other: pass `supports=Supports.CANTILEVER`, `FIXED_FIXED` or `FIXED_PINNED`, from `strasio.core`. For a cantilever, also pass `free_end_braced=True` if the free end cannot rotate about the beam axis. Otherwise lateral stability is not checked, and `report.not_checked` says so: read it together with `report.passes`.

Other members, such as columns and truss bars, are checked from the forces that each action causes in one section. STRASIO builds the combinations:

```python
from strasio.codes.nbr8681 import VariableAction, VariableType
from strasio.core import LoadDuration
from strasio.quick_check import Forces, check_actions

column = Member(
    section=RectangularSection(b=150, h=150),
    material=structural_class("C24"),
    length=3000,
)
live = VariableAction("live load", VariableType.RESIDENTIAL, LoadDuration.LONG)
wind = VariableAction("wind", VariableType.WIND, LoadDuration.INSTANTANEOUS)

report = check_actions(
    column,
    {
        dead: Forces(N=-30e3),  # N, compression is negative
        live: Forces(N=-25e3),
        wind: Forces(Mx=1.5e6, Vy=2e3),  # N mm and N
    },
    moisture=1,
)
print(report.governing.name, f"{report.governing.ratio:.0%}", report.governing.combination)
```

## What it will do

- **Quick check:** verify one member in seconds, from its loads or its internal forces, without building a model.
- **Full model:** analyse 3D frames and trusses and verify every member.
- **Transparent results:** a calculation report shows every step and the clause of the standard behind it.

The first design module covers timber structures according to ABNT NBR 7190-1:2022. Steel, reinforced and prestressed concrete, and cold-formed steel come later.

## Development

Requires Python 3.12 or newer and pip 25.1 or newer.

```
python -m pip install -e . --group dev
pytest
```

- [Como colaborar](CONTRIBUTING.md) (project rules, in Portuguese)
- [Interpretações da NBR 7190-1](docs/nbr7190/interpretacoes.md)
- [Exemplos de validação da v0.1](docs/validacao/v0.1.md)
- [Identidade visual](docs/marca/README.md)

## Disclaimer

STRASIO supports engineering work and does not replace the judgement of a qualified engineer, who remains responsible for the design. It comes with no warranty, as stated in the license.

## License

The code and the technical documents are licensed under the [GNU General Public License v3.0](LICENSE).

The STRASIO name and logo, including the files in [docs/marca](docs/marca/README.md), are not covered by that license. You may use them, unaltered, to refer to the project, for example in papers, classes and links. A modified version of STRASIO must be distributed under a different name and logo.
