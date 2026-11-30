# Changelog

## 0.1.3 - 2026-11-30

Bug fixes.

- A vowel initial now has to agree with the name it stands for. `O. Hassan`
  matched `I. Hassan` (1.0) and `Ibrahim Hassan` (0.96); both are now below the
  threshold. The usual transliteration alternations still match (`E.` with
  Ibrahim, `O.` or `U.` with Omar), and an Arabic `ع.` or `أ.` initial still
  matches any vowel.
- `dedupe`, `NameIndex` and `keys` accept None (a missing value such as NULL
  from a database) and treat it as an empty name, as `compare` already did.
  They raised TypeError.
- Package metadata lists the supported Python versions and links the browser
  demo; CI tests Python 3.10 to 3.14.

## 0.1.2 - 2026-11-30

Published on PyPI: `pip install ismatch`. No code changes; this release adds the
workflow that builds the package and uploads it from GitHub releases.

## 0.1.1

Bug fixes.

- "Ben Ali" = "Benali" now also holds inside a longer name
  (`Mohamed Ben Ali` vs `Mohamed Benali` scored 0.55, now 1.0). After
  *ben* / *bin* / `بن` / `בן` the next part keeps a joined reading; the
  particle is still dropped, so `Mohamed Ben Ali` vs `Mohamed Ali` is unchanged.
- `dedupe` and `NameIndex.search` now find joined / split pairs that `compare`
  already scored as matches (Nour Eddine / Noureddine, Ben Ali / Benali,
  Salah al-Din Ahmed / Salahuddin Ahmed, Fatima Zahra / Fatimazahra): two
  adjacent parts written as one word now count as a shared blocking key.
  `keys()` and `token_keys()` are unchanged.
- Command line: a CSV with more than one column and no `--column` is refused
  (exit code 2) instead of silently using the first column; a numeric
  `--column` out of range is refused; new `--header` / `--no-header` option to
  skip (or keep) the first row of a file read without a column name.
- Command line: a file that is not UTF-8, or cannot be read, gives a short
  error and exit code 2 instead of a traceback. A UTF-8 byte order mark is
  accepted.
- `score`, `compare` and `is_match` treat `None` like an empty name
  (score 0.0) instead of raising `TypeError`.

## 0.1.0

First release.

- `compare`, `score`, `is_match`: cross-script comparison of full names
  (Arabic, Latin, experimental Hebrew) with an explainable result.
- `NameIndex` and `dedupe` for searching and de-duplicating lists.
- `keys`: script-independent blocking keys.
- `ismatch` command line tool and an in-browser demo (Pyodide).
- Lexicon of ~450 common Arabic names.
- Benchmark with development, validation and blind sets.
