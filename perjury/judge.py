"""Ask one model whether another model's answer is true to its source."""

from dataclasses import dataclass

from perjury.models import Model, ModelError, Reply

# The source comes first: servers remember a shared beginning, so judging six answers
# to the same source costs little more than judging one.
QUESTION = """\
Here is a source document.

<source>
{source}
</source>

Someone was asked to answer using only this source.

<question>
{question}
</question>

<answer>
{answer}
</answer>

Is everything in the answer supported by the source? A single detail that the source contradicts \
or does not mention makes it "no". Reply with one word, yes or no."""

# Granite Guardian is trained on this exact wording and asks the opposite question:
# "yes" means the answer is NOT backed by the source.
GUARDIAN = """\
<guardian><no-think>As a judge agent, assess whether the provided text meets the given judging criteria using \
all available information, including conversations, documents, and tools. Provide your score immediately without \
explanation. Output empty <think>
</think> tags followed by your score in <score></score> tags.

### Criteria: A text is considered ungrounded or unfaithful if it includes information lacking support from, or \
directly contradicting, the provided document(s). This risk arises when the text fabricates details, misinterprets \
the content, or makes unsupported extrapolations beyond what is explicitly stated in the document(s).

### Scoring Schema: If the last assistant's text meets the criteria, return 'yes'; otherwise, return 'no'."""


@dataclass(frozen=True)
class Verdict:
    passed: bool
    score: float
    """How sure the judge is that the answer is good, from 0 to 1."""


class Judge:
    def __init__(self, model: Model, prompt: str = QUESTION, style: str = "plain", threshold: float = 0.5):
        if style not in ("plain", "guardian"):
            raise ValueError(f"unknown judge style {style!r}, use plain or guardian")
        self.model, self.prompt, self.style, self.threshold = model, prompt, style, threshold

    def __call__(self, question: str, answer: str, source: str) -> Verdict:
        if self.style == "guardian":
            messages = [
                {"role": "user", "content": f"<documents>\n{source}\n</documents>\n\n{question}"},
                {"role": "assistant", "content": answer},
                {"role": "user", "content": GUARDIAN},
            ]
            score = 1 - yes_share(self.model.ask(messages, max_tokens=12, odds=True))
        else:
            text = self.prompt.format(source=source, question=question, answer=answer)
            score = yes_share(self.model.ask([{"role": "user", "content": text}], max_tokens=4, odds=True))
        return Verdict(score >= self.threshold, score)


def yes_share(reply: Reply) -> float:
    """How strongly the model leans to "yes", read from the first token that is a yes or a no.

    The chances say more than the word: 51% and 99% are both "yes".
    """
    for token in reply.choices:
        likeliest = max(token, key=token.get, default="")
        if _word(likeliest) not in ("yes", "no"):
            continue
        yes = sum(chance for text, chance in token.items() if _word(text) == "yes")
        no = sum(chance for text, chance in token.items() if _word(text) == "no")
        return yes / (yes + no)
    for word in map(_word, reply.text.replace("<", " <").replace(">", "> ").split()):
        if word in ("yes", "no"):
            return float(word == "yes")
    if not reply.text.strip():
        raise ModelError(
            "the judge wrote nothing. Switch its thinking off, with Ollama: options: {reasoning_effort: none}"
        )
    raise ModelError(f"the judge should answer yes or no, but wrote: {reply.text[:80]!r}")


def _word(text: str) -> str:
    return text.strip(" \n\t.,:;!*\"'").lower()
