# When four models read the same OCR transcript

[Preprint](https://doi.org/10.5281/zenodo.25819889) · [100,000 responses](https://huggingface.co/datasets/gordeilukianoff-ui/pact-consensus-100k) · [Interactive replay](https://huggingface.co/spaces/gordeilukianoff-ui/PACT-Consensus)

Four models agreed on the wrong amount in **49 of 270** unanimous decisions on OCR text (18.1%, 95% Wilson interval 14.0–23.2%). The rule accepted only 5.4% of the 5,000 synthetic statements. Each accepted amount had to appear in the transcript.

[Download the data](https://github.com/gordeilukianoff-ui/pact-verify/releases/download/consensus-100k-v1/consensus-100k-v1.zip) · [Protocol](protocol.md) · [Scoring code](analyze.py)

## A ten-cent error that passed every vote

In statement `C0010` (ID 10), the clean current payout is 1512.94 − 23.43 − 52.33 = **1437.18**. Here is the last row before and after OCR.

```text
Net payable       1437.18    3447.98
Net payable 1437.28 B4GT.98 eos
```

Gemma, Qwen and SmolLM2 returned `1437.28`. Llama returned `$1,437.28`. All four copied the visible number as instructed. The error was already in the text they shared.

In 46 of the 49 unanimous errors, the scorer could not find the correct amount among the numbers it parsed from the transcript. In those cases, even a model that recovered the correct value would fail the literal support check.

## What stricter voting costs

Each row covers the same 5,000 statements. A decision requires the specified number of matching, parseable votes with literal support. All other statements go to review.

| Input | Votes required | Accepted | Correct | Wrong | Review | Wrong among accepted |
|---|---:|---:|---:|---:|---:|---:|
| Clean text | ≥3 | 3,097 | 3,064 | 33 | 1,903 | 1.07% |
| Clean text | 4 | 651 | 651 | 0 | 4,349 | 0% |
| Original OCR | ≥3 | 1,559 | 1,135 | 424 | 3,441 | 27.20% |
| Original OCR | 4 | 270 | 221 | 49 | 4,730 | 18.15% |

On OCR, requiring the fourth vote moved 1,289 decisions to review. That caught 375 errors and also sent 914 correct answers to review. For a payment workflow, a reviewer would need the source image or an independent record to check a corrupted digit.

The secondary check tests whether each model follows the current period across four arrangements of the columns. Requiring three consistent votes accepted 79 statements with zero observed errors (95% Wilson upper bound 4.64%). Requiring four accepted none, so its error rate is undefined.

The [release](https://github.com/gordeilukianoff-ui/pact-verify/releases/tag/consensus-100k-v1) contains 100,000 responses across four models and five views per statement. The views are paired. These results describe model voting on synthetic data and do not estimate real payment risk or the accuracy of the PACT Verify library.

The initial exploratory analysis of the previous dataset is in [pilot](pilot). Its 400 shared OCR examples are excluded from the new run.

## Replay without running any models

From the repository root, put the downloaded ZIP in the current directory and run these commands in a fresh checkout of tag `consensus-100k-v1` with Python 3.11.

```sh
mkdir replay
cd replay
unzip ../consensus-100k-v1.zip
mv summary.csv reference-summary.csv
mv errors.csv reference-errors.csv
python3 ../research/analyze.py
cmp summary.csv reference-summary.csv
cmp errors.csv reference-errors.csv
```

Both comparisons should finish silently. Filter `errors.csv` to view `00` and rule `vote4` for the 49 primary errors. In `replies.jsonl`, select ID 10 and view `00` to inspect the four replies above.

## Generate a new run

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
