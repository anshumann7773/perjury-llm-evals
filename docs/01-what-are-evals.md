# What evals are, and why the judge needs a trial

## The problem

Normal software gives the same answer every time, so a test can say `assert add(2, 2) == 4`. An AI product writes a new sentence every time. "You have 31 days", "The limit is one month" and "31 days from the wedding" may all be right. So how do you know whether the change you made this morning made the product better or worse?

Most teams look at a few answers and go with their feeling. **Evals** are the alternative: a fixed list of questions, asked again after every change, and a way to say for each answer whether it is good.

## Three ways to say whether an answer is good

1. **Rules.** Does the answer contain "31 days"? Does every number in it also stand in the source? Rules are free, fast and never change their mind, but they only see what somebody thought of.
2. **People.** They are the best judges, and slow and expensive. Nobody reads 2,000 answers after every change.
3. **Another AI.** A model reads the source and the answer and says yes or no. This is called an **LLM judge**. It scales, and it is what most teams use.

## The catch

The judge is an AI too, and it makes mistakes too. If it waves through three wrong answers in four, a report that says "95% good" may mean 80%. The number looks exact and is wrong, which is worse than having no number.

That is why this project is called Perjury: before a witness counts, somebody has to check that witness. There are two ways to do it, and Perjury has both.

- **Labels.** A person reads 50 answers, picked at random. Comparing those with the judge shows how often it errs, and in which direction. `perjury label` and `perjury trial` do this.
- **Planted lies.** Take answers that are known to be right, break one detail in each, and count how many lies the judge catches. `perjury lies` does this, and it needs no person at all.

## The second catch: luck

Version A passes 88 of 100 questions, version B passes 83. Is B worse? Maybe. If only a few questions flipped, chance does that too. `perjury compare` looks at the questions one by one, says "worse", "better" or "can't tell", and tells you how big a change your list of questions could notice at all. The formulas are in [the maths](02-the-maths.md).

## Words you will meet

| Word | Meaning |
|---|---|
| Case | One question, usually with the source its answer should rest on |
| Suite | A list of cases with the checks that belong to them |
| Judge | A model that rates another model's answers |
| Label | What a person said about an answer: good or bad |
| Grounded | Everything in the answer is backed by the source |
| Hallucination | A detail that isn't |
| Regression | A change that made things worse |
