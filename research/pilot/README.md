# When all three models agree on the wrong payout

**Latest study** · [When Four Models Agree and All Four Are Wrong](https://doi.org/10.5281/zenodo.25819889) (100,000 responses, 5,000 synthetic statements).

Exploratory reanalysis of the 400 shared test statements in [When Both Columns Balance, Gordei Lukianoff (2026)](https://doi.org/10.5281/zenodo.25765332), CC BY 4.0. The included decisions.csv is unchanged. No new inference or independent test sample.

Run python3 consensus.py in this directory. Python 3.10 or newer, standard library only. Each statement is evaluated once per view. Single uses parsed amounts. Present also requires the amount in the source. A suffix of 2 or 3 is the minimum number of identical nonempty amounts from Llama, Gemma and Qwen. Missing responses never vote. Qwen-Cycle uses the original study's four transformations. Costs differ across rules.

On OCR input, 34 of 127 unanimous source-supported answers were wrong. In 31 of those 34 cases, the original numeric parser could not recover the gold amount anywhere in the OCR text. On clean input, all 230 unanimous source-supported answers were correct. The accepted sets differ. These descriptive counts do not predict production error rates.

For example, on statement 0212 the OCR net line reads $629.34 instead of 5629.34. All three models returned 629.34. In errors.csv, amounts are integer cents, and repeated IDs across rules are the same underlying statement.
