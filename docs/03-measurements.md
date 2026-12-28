# The measurements

Everything here can be recomputed: the scores of every judge are in [`results/scores`](../results/scores), the numbers in [`results/summary.json`](../results/summary.json), and [`studies/`](../studies) holds the scripts.

## What was judged

2,758 answers whose right verdict was known before any judge saw them:

| Set | Answers | Where the truth comes from |
|---|---|---|
| Clearly wrong answers | 442 | 221 questions about GitLab's handbook, each with a right and a wrong answer written for this test |
| Planted lies | 541 | The 221 right answers with one detail changed by a rule |
| Real answers | 1,775 | [RAGTruth](https://github.com/ParticleMedia/RAGTruth): six language models answered questions and wrote summaries, and people marked every detail the source doesn't support |

For RAGTruth this is the test split, without the part about restaurant data. An answer counts as bad if people marked anything in it.

All judges are open models that ran on one Colab T4. The language models were compressed to 4 bits and answered with one word, without thinking first. Larger models, or models that think first, may do better.

## Which lies get caught

| Judge | limit | name | number | unit | opposite | extra | false alarms |
|---|---|---|---|---|---|---|---|
| Qwen 3.5, 4B | 79% | 73% | 94% | 94% | 94% | 94% | 1% |
| LettuceDetect, large | 8% | 21% | 48% | 38% | 38% | 100% | 2% |
| Granite Guardian 4.1, 8B | 87% | 79% | 95% | 96% | 94% | 91% | 1% |
| Gemma 4, E4B | 95% | 97% | 98% | 98% | 98% | 100% | 9% |
| Rule: numbers in the source | 0% | 0% | 98% | 0% | 1% | 30% | 0% |

"extra" is a claim from another page, added to a right answer. Each kind has between 38 and 221 lies, so these shares can be off by about 10 points, for "extra" by about 5.

## Against people

| Judge | catches clearly wrong answers | passes good ones (people) | catches bad ones (people) | balanced | kappa | balanced, threshold tuned |
|---|---|---|---|---|---|---|
| Qwen 3.5, 4B | 99% | 75% | 81% | 0.78 | 0.43 | 0.78 |
| LettuceDetect, large | 63% | 92% | 64% | 0.78 | 0.56 | 0.78 |
| Granite Guardian 4.1, 8B | 98% | 89% | 33% | 0.61 | 0.24 | 0.65 |
| Gemma 4, E4B | 100% | 24% | 97% | 0.60 | 0.10 | 0.74 |

The first column is the easy test: obviously wrong answers. Three of the four judges pass it with 98% or more, and it says little about the rest.

- **Gemma** catches almost every planted lie and nearly all real mistakes, because it objects to three good answers in four. Its probabilities are better than its verdicts: with another threshold it gets to 0.74.
- **Granite Guardian** is made for exactly this job and catches most planted lies, and still sees only a third of the mistakes that people found.
- **Qwen** is somewhat too strict.
- **LettuceDetect** misses small changes, but its verdicts are closest to people's.

So planted lies can show that a judge is bad, not that it is good. That takes labels.

"Balanced" is the average of catching bad and passing good answers: 0.5 is a coin flip, 1 is perfect. In the last column the threshold was chosen on half of the sources and tested on the other half.

LettuceDetect was trained on RAGTruth's training split, so this table and the next one are its home ground.

## The number in the report

People read all of these answers, about 300 per product, so the real share of good answers is known.

| Product | people say | Qwen 3.5, 4B | LettuceDetect, large | Granite Guardian 4.1, 8B | Gemma 4, E4B |
|---|---|---|---|---|---|
| GPT-4 | 98% | 82% | 97% | 93% | 27% |
| GPT-3.5 Turbo | 97% | 85% | 96% | 91% | 40% |
| Llama 2, 70B | 80% | 62% | 78% | 90% | 21% |
| Llama 2, 13B | 77% | 61% | 76% | 88% | 9% |
| Llama 2, 7B | 66% | 48% | 69% | 73% | 9% |
| Mistral, 7B | 59% | 42% | 65% | 70% | 11% |
| Pairs in the right order |  | 14 of 15 | 15 of 15 | 15 of 15 | 11 of 15 |

Now pretend that people had read only 50 answers per product. This was drawn 1,000 times for each product. The table shows how many points each method was off on average, and in brackets how often its 95% range held the truth.

| Judge | The judge alone | Correction formula, 50 labels | Correction formula, 50 labels from other products | 50 labels alone | 50 labels and the judge |
|---|---|---|---|---|---|
| Qwen 3.5, 4B | 16.2 (0%) | 9.2 (100%) | 13.0 (98%) | 3.6 (97%) | 3.2 (97%) |
| LettuceDetect, large | 2.5 (83%) | 6.2 (100%) | 8.7 (100%) | 3.6 (97%) | 3.1 (97%) |
| Granite Guardian 4.1, 8B | 8.2 (0%) | 14.0 (100%) | 20.5 (99%) | 3.6 (97%) | 3.6 (97%) |
| Gemma 4, E4B | 60.1 (0%) | 32.8 (99%) | 35.2 (94%) | 3.6 (97%) | 3.5 (97%) |

- **The labels do most of the work.** With them, the judge takes a little off the error. For Granite Guardian and Gemma it adds almost nothing, and does no harm either, even though Gemma alone is 60 points off. The help grows with the quality of the judge and the number of answers nobody read, and here there were only about 250 of those per product.
- **A judge alone is only as good as its luck with your data.** LettuceDetect beats 50 labels here, on its home ground. The others are far off, and nothing in their reports would tell you.
- **The correction formula loses to the plain labels.** It divides by the judge's skill, which 50 labels only show roughly. Its range is honest, but much wider.
- **Labels from another product don't carry over.** How strict a judge is depends on what it reads.

## Two of my own projects

**[grounded-rag](https://github.com/anshumann7773/grounded-rag)** answers questions from GitLab's handbook. The same 189 questions, three models:

| Change | right answers | difference | fixed, broken | p | p, corrected |
|---|---|---|---|---|---|
| qwen3.5-4b to qwen3.5-9b | 167 to 157 of 189 | -5 points (-10 to -1) | 4, 14 | 0.031 | 0.093 |
| qwen3.5-4b to qwen3.6-35b | 167 to 155 of 189 | -6 points (-12 to -1) | 8, 20 | 0.036 | 0.093 |
| qwen3.5-9b to qwen3.6-35b | 157 to 155 of 189 | -1 points (-7 to +5) | 15, 17 | 0.860 | 0.860 |

Taken alone, the first two would count as real. After correcting for three comparisons, none does.

**[Nightshift](https://github.com/anshumann7773/nightshift-agents)** lets a team of AI agents repair a payments system when it breaks. In 42 test runs the team solved 35, and so did a single agent: 4 fixed, 4 broken. With 42 runs only a change of 20 points or more would have shown up, so this doesn't prove that they are equally good.

How many questions it takes, if one in five flips between versions:

| Change to notice | 2 points | 5 points | 10 points | 15 points | 20 points |
|---|---|---|---|---|---|
| Questions needed | 3,923 | 626 | 155 | 68 | 37 |

## What to keep in mind

- People make mistakes too. Some of RAGTruth's labels are debatable, and a judge that disagrees with one may be right.
- The planted lies are made by rules. Real mistakes are more varied, so catching all of these is necessary and not sufficient.
- "expected" in the handbook example is a text pattern. 3 of the 221 wrong answers happen to match theirs.
- The handbook questions and their wrong answers were written with an AI's help.
