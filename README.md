# STRASIO

STRASIO (STRuctural Analysis SuIte and Optimization) is a software to help structural engineers in their designs, offering an open-source option to verify and understand the calculations and procedures.

> **Status:** requirements stage. There is nothing to install yet. The first usable version, v0.1, will check single timber members.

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
