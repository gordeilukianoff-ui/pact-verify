# When four models read the same OCR transcript

**Collection in progress.** The target is 100,000 new model outputs, not 100,000 independent documents. See [the protocol](protocol.md). This experiment measures consensus on shared input. It does not benchmark the installable validator.

The initial exploratory analysis of the previous dataset is in [pilot](pilot). Its 400 shared OCR examples are excluded from the new run.

## Run locally

Use Python 3.11, Pillow 11.3.0, numpy 2.2.6, Tesseract 5.5.1 with English data and Courier New. Set STUDY_FONT to your local font file. OCR output can vary with fonts and engine builds. Install Ollama and pull the model tags in [run.json](run.json). The original run used the recorded model digests.

Run from this directory in a clean checkout.

```sh
python generate.py
python collect.py
python analyze.py
```

The first two commands can run concurrently in separate terminals. Run only one writer for each. SQLite stores completed calls. Repeating collect.py resumes the same run if metadata match. The scorer verifies each prompt and model key. It refuses incomplete data unless passed --partial. A partial analysis uses whole blocks of 100 documents with all four models and views. It is not a final result.

No production records. Generated research data and protocol under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Collection and generation adapt the [earlier study](https://doi.org/10.5281/zenodo.25765332) by Gordei Lukianoff with a new seed, model panel, storage format and view schedule. Those adaptations retain CC BY 4.0. Model weights and fonts are not distributed.

## Separate validator check

With pact-verify 0.1.0 installed and documents.jsonl in the working directory, run `python /path/to/research/check_library.py`. The first 1,000 generated statements have four clean text arrangements each. In a local run the validator accepted all 4,000 intended amounts and flagged all 4,000 previous-period substitutions. These are deterministic checks on a supported template family. No model or OCR output is used, and these checks are excluded from the 100,000 generations.

The destination for the final archive is [GitHub Releases](https://github.com/gordeilukianoff-ui/pact-verify/releases). Look for the tag `consensus-100k-v1` once collection and replay are complete.
