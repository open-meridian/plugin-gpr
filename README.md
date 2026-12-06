# Geopolitical Risk Index plugin

An [Open Meridian](https://github.com/open-meridian) data plugin that records
the Caldara-Iacoviello Geopolitical Risk Index (GPR) into a deployment's
lake, read from its publishers' file at
[matteoiacoviello.com](https://www.matteoiacoviello.com/gpr.htm).

- **One dataset, `gpr_monthly`:** the global index's level for each month
  from January 1985, recorded as its publishers' figure against the
  deployment's record for the index, `symbol: GPR@gpr`.
- **Revisions as versions:** when the publishers revise a month, only that
  month is recorded again, as its row's next version.
- **Polite:** one request a day, asking only for a changed file. No key.
- **Traceable:** every row names the file it was read from, kept in the
  plugin's storage.

It shows no level on its own pages, which show its connection and its
dataset. What it may publish and read comes from the role `pyproject.toml`
declares, `data`, once a deployment admin approves it.

## Use it

    meridian plugin upload
    meridian plugin launch gpr 0.1.0 --instance gpr

Then, in the dashboard: make sure the deployment holds the index's record;
license `gpr:gpr_monthly` on **Data sources**; and entitle the plugins that
read it. [docs/setup.md](docs/setup.md) walks through each step.

## Develop it

    pip install -e '.[dev]'
    python -m pytest
    meridian plugin check --verified --run-tests

The tests run offline against fictitious files committed under
`src/gpr/responses/` and written by `tools/sample.py`; nothing in the tests
or CI calls the publishers' site. With the **Sample data** setting on, a
development deployment runs on the same files. `make ci-local` runs lint,
the tests, the plugin check and the image in containers.

| Module | What it does |
|---|---|
| `api.py` | the one request for the publishers' file, and the committed stand-in |
| `dta.py` | Stata's `.dta` releases 118 and 119, read with the standard library |
| `feed.py` | turns the file into monthly levels, revisions and readers' wants |
| `raw.py` | each file as received, what each month was last recorded as, and their window |
| `settings.py`, `declared.py` | the settings and the dataset's declaration |
| `page.py`, `records.py`, `templates/` | the Connection and Datasets pages, and their tools |

`AGENTS.md` is for coding agents working on the plugin.

## Licence

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). The index is its
publishers', open access under a Creative Commons BY licence; cite Caldara,
Dario and Matteo Iacoviello (2022), "Measuring Geopolitical Risk," American
Economic Review, 112(4), pp. 1194-1225. Not affiliated with or endorsed by
the authors or the Federal Reserve Board.
