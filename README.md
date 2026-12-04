# tcat-spec

tcat-spec: register a model specification (a mechanism, an architecture, a term library) as an artifact whose id hashes everything but its prose.

A **tool spoke**: one CLI, `tcat-spec`, implementing the declared tool `tcat-spec` in [`tcat-tool-standard`](https://github.com/TransientCatalysis/tcat-tool-standard). Its identity is `tcat-spec@<version>+<digest8>` -- the contract version plus a digest of this package's source and its declared libraries -- and `tcat-spec --version` prints it, which is what a campaign record pins.

## Install

```bash
pip install "git+https://github.com/TransientCatalysis/tcat-data-standard.git@main"
pip install "git+https://github.com/TransientCatalysis/tcat-tool-standard.git@main"
pip install "git+https://github.com/TransientCatalysis/tcat-kinetics.git@main"
pip install "git+https://github.com/jkitchin/discopt-mkm@9e0af16189c4e1c7dfb90dc626062ddc31906e3f"
pip install -e ".[dev]"
```

`discopt-mkm` is a runtime requirement, not an option: before minting an id, `tcat-spec`
checks a microkinetic mechanism's element and site balance with it. It is published on
GitHub only, so it cannot be a package dependency; without it the tool refuses by name and
prints the install line above.

```bash
tcat-spec --version
tcat-conform tcat-spec --as tcat-spec   # the gate
```

## What enters the id

The id is a content hash of the specification minus its top-level prose: `name`,
`description`, `notes`, `derivation`, `derived_from`, `reaction_system`, `access_status`,
`license`, `schema_version` and `$comment`. Everything else is hashed, including:

- `extensions`, minus the `artifact_id` this tool stamps into the committed copy. Downstream
  tools read science there (a band hypothesis's bands, a reduced specification's parameter
  lineage), so two specifications differing only in their extensions are two computations.
  Re-registering a committed copy returns the id it already carries.
- prose NESTED inside a science block (a step's `notes`, a bound's `derivation`). This is by
  design: telling prose from science inside a block would need a per-block reading of the
  schema, and a wrong guess there is two mechanisms under one id, where hashing a sentence
  costs only a re-hash.

`tcat-spec` takes no `--param`: both hashed values are read from the `--spec` document, and a
parameter could only contradict the file being registered, so any `--param` is refused.

## Where it came from

Extracted on 2026-09-09, with its history (`git filter-repo`, so `git log --follow` reaches
the commits that wrote each module under `tcat_coox/`), from the CO-oxidation campaign
repository it was developed in. That campaign is private; the measurements that shaped this
code stay with it.

## Contract

`tcat-tool-standard/CONTRACT.md` is normative. Versioning: the `version` in `pyproject.toml` and
`src/tcat_spec/__init__.py` is the **contract** version -- bump it only when the invocable
surface changes; a code change re-hashes on its own through the digest. Re-run
`tcat-spoke fingerprint` in any commit touching `src/`.

MIT. Copyright (c) 2026 A. J. Medford and the TransientCatalysis collaboration.
