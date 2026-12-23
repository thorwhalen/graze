# About this build

This documentation was built on **2026-12-23 13:10 UTC** from commit a11f164 on branch master, for **graze 0.1.63** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | a11f164c7acb5711cd559305de5ce76f422ac307 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/graze      |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/graze                                                              |
| Run          | 51339999362                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | a11f164c7acb5711cd559305de5ce76f422ac307 (in the history of the built commit) |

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

Latest release: 0.1.63, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/thorwhalen/graze && cd graze
git checkout a11f164c7acb5711cd559305de5ce76f422ac307
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
