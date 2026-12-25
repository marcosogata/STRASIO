# STRASIO

STRASIO (STRuctural Analysis SuIte and Optimization) is a software to help structural engineers in their designs, offering an open-source option to verify and understand the calculations and procedures.

> **Status:** early development. The quick check of single timber members works from Python code. There is no graphical interface or installer yet, and no released version.

## Quick check of a beam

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

## Disclaimer

STRASIO supports engineering work and does not replace the judgement of a qualified engineer, who remains responsible for the design. It comes with no warranty, as stated in the license.

## License

[GNU General Public License v3.0](LICENSE).
