# Data and Code Licenses

## Project source code

The project code in this repository is distributed under the MIT License in the root `LICENSE` file, unless a file or directory states otherwise.

## Third-party datasets

The three UCI datasets are not relicensed under MIT. Their official UCI dataset pages identify them as Creative Commons Attribution 4.0 International (CC BY 4.0).

| Dataset | UCI ID | License | Required attribution |
|---|---:|---|---|
| Online Retail II | 502 | CC BY 4.0 | Chen (2012), DOI 10.24432/C5CG6D |
| Bank Marketing | 222 | CC BY 4.0 | Moro, Rita & Cortez (2014), DOI 10.24432/C5K306 |
| Adult | 2 | CC BY 4.0 | Becker & Kohavi (1996), DOI 10.24432/C5XW20 |

Keep the source citations in [`SOURCE_ATTRIBUTION.md`](SOURCE_ATTRIBUTION.md) when sharing the package or publishing dataset-derived material. Review the UCI dataset pages and CC BY 4.0 terms before redistribution outside this project's current use.

## Project-created synthetic fixtures

The five CSV fixtures in `data/synthetic/` were created for software testing. They are fictional and are distributed with the project code under the repository's MIT license.

## Important boundary

The root `LICENSE` applies to project code, not automatically to UCI source files. Including a UCI dataset in this repository does not convert it into MIT-licensed data.
