# The maths

Every formula is in [`perjury/stats.py`](../perjury/stats.py), about 200 lines without a library. This page says what each one is for.

## How sure is a pass rate?

20 of 20 answers passed. Is the product perfect? No: a product that is right 90% of the time does this once in eight tries. `share` gives the range the true rate lies in, 95 times in 100 (the Wilson interval). For 20 of 20 it is 84% to 100%.

If each question is asked three times, that is still one question, not three. The three results are averaged first, so repeating questions can't make a small test look like a large one.

## Is version B worse than version A?

Both versions answer the same questions, so most of the difference between easy and hard questions cancels out. What counts is only the questions whose result **changed**.

Say 4 got fixed and 14 broke. If the versions were equally good, each of those 18 changes could just as well have gone the other way, like 18 coin flips. The chance that they split at least this unevenly is the p-value: here 0.03. With one answer per question this is McNemar's exact test. With several it is a sign-flip test, computed exactly as well.

**Asking several questions at once.** Twenty checks that all compare nothing will still produce one "significant" result by luck. Holm's method raises each p-value by the number of comparisons that are still open.

**The range of the difference** comes from Agresti and Min (2005): two imaginary cases are added, so that "nothing changed in 20 questions" doesn't turn into "I'm certain nothing changed".

**What this test can see.** `compare` also prints the smallest change it would notice four times out of five. When one question in five flips between versions, finding a drop of 10 points takes 155 questions, and a drop of 5 points takes 626.

## Two error rates, not one

"The judge agrees with people 90% of the time" says little. If 90% of the answers are good, a judge that always says "good" gets there too. So a trial shows two numbers: how many good answers it passes, and how many bad ones it catches. Their average is the balanced accuracy (0.5 is a coin flip). Kappa is another way to take out lucky agreement.

## What would people have said?

The judge read all 2,000 answers, a person read 50. There are two ways to combine them.

**Correction** (`corrected_share`). If the judge passes 95% of good answers and catches 60% of bad ones, a judged rate can be turned back into a real one: `(judged + 0.60 - 1) / (0.95 + 0.60 - 1)`. This is Rogan and Gladen's formula from 1978, made for medical tests, with the interval from [Lee et al. (2025)](https://arxiv.org/abs/2511.21140). It works only if the judge errs as often here as it did in the trial. With 50 labels and only ten bad answers among them, "catches 60%" is itself a rough guess, and dividing by it makes the result jump around.

**Help** (`helped_share`, what `perjury trial` uses). Start from the 50 human labels, then use the judge only to notice whether those 50 were a lucky or unlucky draw. The judge gets a weight that depends on how well it follows the people. A useless judge gets a weight near zero, and what remains is the human labels alone. This is prediction-powered inference ([Angelopoulos et al. 2023](https://arxiv.org/abs/2301.09633), with the [tuned weight](https://arxiv.org/abs/2311.01453)).

[The measurements](03-measurements.md) show which of the two came closer on products whose true rate is known.

**One rule for both:** the labelled answers must be a random sample. Labelling only the interesting ones breaks everything above, so `perjury label` picks them itself.
