# About this build

This documentation was built on **2026-12-23 13:16 UTC** from commit 56d9fa9 on branch master, for **graze 0.1.64** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.64) is behind the latest release on PyPI (0.1.65): `pip install graze` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 56d9fa9e1164f54938e1220b78f7b613ae7c8620 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/graze      |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/graze                                                              |
| Run          | 51341251892                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 56d9fa9e1164f54938e1220b78f7b613ae7c8620 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.26  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                           |
|---------------|---------------------------|
| theme         | auto (Sphinx theme furo)  |
| accent        | #006096                   |
| api_generator | autosummary               |
| ignore        | tests/, scrap/, examples/ |
| agent_outputs | true                      |
| aggregates    | md                        |
| ai_artifacts  | true                      |

## Package on PyPI

Latest release: 0.1.65, newer than the documented version (0.1.64).

## Reproduce

```bash
git clone https://github.com/thorwhalen/graze && cd graze
git checkout 56d9fa9e1164f54938e1220b78f7b613ae7c8620
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
