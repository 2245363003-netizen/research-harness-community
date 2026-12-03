# Example: public research topic
Use the quickstart to initialize a synthetic empty topic. A neutral example is the reproducibility of published forecasting methods across datasets. Example questions: What evaluation protocols are used? What evidence supports out-of-sample validity? What negative results constrain generalization? All conclusions remain unverified until original sources are checked. No fabricated papers or metrics are provided.

## Synthetic handoff exercise

- **Handoff** Generate a synthetic dashboard and vault using only a temporary directory inside this workspace. Inputs are the built-in demo and public source. Stop on a failed assertion. Keep research topics, app settings and external services outside the exercise.
- **Execution receipt** Run `python -X utf8 -B examples/review_demo.py` with a local interpreter. It prints exact argument vectors, interpreter path, exit codes and output excerpts. The checked-in [dashboard](synthetic-dashboard.html) is the expected public sample.
- **Status and reviewer receipt** The Windows Python 3.14.4 exercise observed packaged help 0, doctor 0 and demo 3. The dashboard matched its five section links and reported 0/1 covered questions. Four UTF-8 vault notes were readable and their links resolved. The script compares both zipapps byte-for-byte and publishes hashes in the local receipt. This automated review covers the synthetic artifact. Independent source review and GUI verification are pending.

The exercise generates no scientific evidence. It removes its temporary artifacts on exit.
