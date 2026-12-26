# Perjury

**Tests for AI products that put the AI judge on trial first.**

[![tests](https://github.com/anshumann7773/perjury-llm-evals/actions/workflows/tests.yml/badge.svg)](https://github.com/anshumann7773/perjury-llm-evals/actions/workflows/tests.yml)

### [Play the game: can you spot the lie better than the AI judges?](https://anshumann7773.github.io/perjury-llm-evals/)

[![A source text, an AI's answer with one word changed, and a lie detector chart with one pen per AI judge](docs/images/game.png)](https://anshumann7773.github.io/perjury-llm-evals/)

## What this is, in plain words

An AI product writes a different sentence every time, so normal software tests don't work on it. Teams use **evals** instead: a fixed list of questions, asked again after every change, and something that decides whether each answer is good. That something is often a second AI, called the judge.

But the judge is an AI too. If it waves lies through, the report still says "95% good". Perjury does the usual job of an eval tool, and it also answers the question before that: **can you believe your judge?**

New to the topic? [What evals are](docs/01-what-are-evals.md) starts from zero.

## What I found

I gave four AI judges 2,758 answers whose truth is known: planted lies, and real answers that people had checked.

| Judge | Planted lies caught (names swapped) | Share of good answers it reports for GPT-4 (people: 98%) | Off by, on average |
|---|---|---|---|
| Gemma 4, E4B | 97% | 27% | 60 points |
| Qwen 3.5, 4B | 73% | 82% | 16 points |
| Granite Guardian 4.1, 8B | 79% | 93% | 8 points |
| LettuceDetect, large (trained on such verdicts) | 21% | 97% | 2.5 points |

- **The best lie catcher was the worst judge.** Gemma catches nearly every lie because it objects to almost everything. No single test shows that, so Perjury has two: planted lies and human labels.
- **50 answers read by a person beat three of the four judges** that read all of them: 3.6 points off. Both combined are never worse here and at best a little better (3.1).
- **The textbook correction loses to plain counting.** Adjusting the judge's number with 50 labels was further off than using the 50 labels alone, for every judge.
- **Two "real" differences in my own project weren't.** [grounded-rag](https://github.com/anshumann7773/grounded-rag) looked worse with larger models (p = 0.03). After allowing for three comparisons, that is no longer certain.

![Which lies get past which judge, and how far a judge's percentages are from what people say](docs/images/findings.png)

The full tables, how they were measured and what they can't show are in [the measurements](docs/03-measurements.md).

## Try it in two minutes

No GPU, no API key. The example has 189 questions about GitLab's handbook, with the recorded answers of three language models from my project [grounded-rag](https://github.com/anshumann7773/grounded-rag).

```bash
git clone https://github.com/anshumann7773/perjury-llm-evals
cd perjury-llm-evals
pip install -e .          # Python 3.11 or newer; installs httpx and pyyaml, nothing else
cd examples/handbook

perjury run 4b --answers answers/qwen3.5-4b.jsonl
perjury run 9b --answers answers/qwen3.5-9b.jsonl
perjury compare 4b 9b
```

```
                            4b          9b   change (95% sure)          verdict
expected                   88%         83%   -5% (-10% to -1%)          can't tell, p = 0.093
numbers_in_source          98%         98%   +0% (-3% to +3%)           can't tell, p = 1
max_words                 100%        100%   +0% (-1% to +1%)           can't tell, p = 1
```

Then see which lies these checks would let through:

```bash
perjury lies
```

```
lies caught      planted           expected  numbers_in_source          max_words
number                63                79%                98%                 0%
name                  67                42%                 0%                 0%
limit                 38                 8%                 0%                 0%
extra                221                 0%                30%                 0%
opposite             100                10%                 1%                 0%
unit                  52                44%                 0%                 0%
false alarms                             0%                 0%                 0%
36% of the lies were caught by at least one check
  nobody noticed (limit): All active team members hired on or after October 13, 2025 were eligible.
```

`perjury report 9b --against 4b` writes the same as a page to click through:

![The report page: every check with its range, and the answers that changed](docs/images/report.png)

## Test your own AI

Write a `perjury.yaml` next to your questions:

```yaml
cases: questions.jsonl         # one {"id", "question", "source", "expect"} per line
system:
  url: http://localhost:8000/ask   # gets the question as JSON, returns {"answer": "..."}
checks:
  - expected                   # the answer matches the case's "expect" pattern
  - numbers_in_source          # no number the source doesn't contain
  - quotes_in_source           # every quote is really in the source
judge:
  model: qwen3.5:4b            # with Ollama on this computer; "url" takes any OpenAI-style address
  options: { reasoning_effort: none }   # one word is enough, so no thinking first
```

| Command | What it does |
|---|---|
| `perjury run NAME` | Asks every question and checks the answers. The judge's verdicts are kept, so it only reads answers that changed. |
| `perjury compare OLD NEW` | Says worse, better or can't tell. Exits with 1 if something got worse, so it can stop a pull request. |
| `perjury label NAME` | Opens a page where you read 50 random answers and press good or bad. |
| `perjury trial NAME` | Compares the judge with your labels, and estimates the real share of good answers. |
| `perjury lies` | Plants lies in answers known to be right and counts which get through. |
| `perjury report NAME` | Writes one page with every answer and verdict. |

A trial looks like this. The judge says 62%, 50 labels show that it is far too strict:

```
The judge against 50 human labels
  passes good answers   65% (50% to 78%)
  catches bad answers   100% (65% to 100%)
  kappa                 0.34  (0 is guessing, 1 is full agreement)
Share of good answers in llama-70b
  the judge says        62% (56% to 67%)
  your labels alone     86% (74% to 93%)
  both together         88% (79% to 96%)
```

People had read all 299 of these answers: 80% were good. Inside the range, and 18 points away from the judge.

![The labelling page](docs/images/label.png)

As a gate in GitHub Actions, after keeping a run of the main branch:

```yaml
- run: perjury run change
- run: perjury compare main change
- run: perjury lies --least 0.9
```

## How it works

```mermaid
flowchart LR
  Q[Questions] --> S[Your AI] --> A[Answers]
  A --> R[Rules] --> V[Verdicts]
  A --> J[AI judge] --> V
  V --> C[compare]
  P[A person reads 50] --> T[trial]
  J --> T
  K[Right answers] --> L[Plant one lie each] --> J
  L --> R
```

- **The verdict is a probability.** The judge answers with one word, and Perjury reads how likely "yes" and "no" were. That is one cheap token per answer, and it shows how sure the judge was.
- **Lies are planted by rules, not by another AI**, so every run plants the same ones. Six kinds: numbers, units, names, limits, reversed meaning, unrelated claims.
- **The statistics need no library.** Exact paired tests, corrected for many checks, and prediction-powered inference to combine labels with the judge. [The maths, explained](docs/02-the-maths.md).

| File | What is in it |
|---|---|
| [`stats.py`](perjury/stats.py) | Ranges, paired tests, combining people with the judge |
| [`judge.py`](perjury/judge.py) | The question a judge gets, and how its answer is read |
| [`lies.py`](perjury/lies.py) | How to break one detail of a right answer |
| [`checks.py`](perjury/checks.py) | The plain rules |
| [`trial.py`](perjury/trial.py), [`compare.py`](perjury/compare.py) | The two verdicts that matter |
| [`suite.py`](perjury/suite.py), [`run.py`](perjury/run.py), [`models.py`](perjury/models.py) | Reading the suite, asking in parallel, remembering replies |
| [`studies/`](studies) | Everything behind the numbers above, from the data to the website |

```bash
pip install -e ".[dev]" && pytest      # 82 tests, a few seconds, no model needed
python studies/analyse.py              # needs data/items.jsonl from studies/items.py
bash studies/colab.sh                  # runs the judges again on a free Colab GPU
```

## Related work

[promptfoo](https://github.com/promptfoo/promptfoo), [DeepEval](https://github.com/confident-ai/deepeval) and [Inspect](https://github.com/UKGovernmentBEIS/inspect_ai) are the big eval tools, with far more features. Planting faults to test an eval isn't new either: [muteval](https://pypi.org/project/muteval/) and others do it. What I missed was one small tool that plants lies, checks the judge against people and says "can't tell" when the numbers don't carry more, together with measurements of how much each of these is worth.

## Sources and licence

The code is MIT. The example questions quote [GitLab's handbook](https://gitlab.com/gitlab-com/content-sites/handbook) (MIT). The human verdicts are from [RAGTruth](https://github.com/ParticleMedia/RAGTruth) (MIT, [paper](https://arxiv.org/abs/2401.00396)). The website uses the typeface Archivo (OFL).

I built this project with the help of an AI coding assistant.
