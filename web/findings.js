const percent = x => `${Math.round(x * 100)}%`;
const points = x => `${x > 0 ? "+" : ""}${Math.round(x * 100)}`;

const KINDS = {
  extra: ["Unrelated claim added", "a true sentence about something else"],
  opposite: ["Meaning reversed", "must becomes need not"],
  number: ["Number changed", "24 hours becomes 26 hours"],
  unit: ["Unit changed", "days become weeks"],
  name: ["Name swapped", "one tool for another from the same page"],
  limit: ["Limit reversed", "before becomes after"],
};
const SYSTEMS = {
  "gpt-4-0613": "GPT-4",
  "gpt-3.5-turbo-0613": "GPT-3.5 Turbo",
  "llama-2-70b-chat": "Llama 2, 70B",
  "llama-2-13b-chat": "Llama 2, 13B",
  "llama-2-7b-chat": "Llama 2, 7B",
  "mistral-7B-instruct": "Mistral, 7B",
};

export function make(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

/** Which lies get past which judge. The redder the cell, the more got through. */
export function liesTable({ judges, summary }, names) {
  const head = make("tr", {}, make("th"));
  for (const judge of judges) head.append(make("th", { scope: "col" }, names[judge]));
  head.append(make("th", { scope: "col" }, "Rule: numbers must be in the source"));
  const body = make("tbody");
  const missed = (kind, caught) => 1 - caught[kind][0];
  const mean = kind => judges.reduce((sum, j) => sum + missed(kind, summary.judges[j].lies), 0) / judges.length;
  for (const kind of Object.keys(KINDS).sort((a, b) => mean(b) - mean(a))) {
    const [title, example] = KINDS[kind];
    const row = make("tr", {}, make("th", { scope: "row" }, title, make("small", {}, example)));
    for (const judge of judges) row.append(cell(missed(kind, summary.judges[judge].lies)));
    row.append(cell(missed(kind, summary.numberCheck.caught)));
    body.append(row);
  }
  const alarms = make("tr", { className: "alarms" },
    make("th", { scope: "row" }, "True answers rejected", make("small", {}, "false alarms")));
  for (const judge of judges) alarms.append(cell(1 - summary.judges[judge].twins.passesGood[0]));
  alarms.append(cell(summary.numberCheck.falseAlarms[0]));
  body.append(alarms);
  return make("div", {},
    make("div", { className: "scroll" }, make("table", {}, make("thead", {}, head), body)),
    make("p", { className: "key" }, "Share of lies that got past each judge. The last row is the opposite mistake."));
}

function cell(share) {
  const node = make("td", {}, percent(share));
  node.style.background = `color-mix(in oklab, #c4202b ${Math.round(Math.sqrt(share) * 100)}%, #f1f6f2)`;
  if (share > 0.35) node.style.color = "#fff";
  return node;
}

/** Six products whose true pass rate is known, and what a judge says about them. */
export function productChart({ judges, summary }, names, first) {
  const pick = make("select", { ariaLabel: "Judge" }, ...judges.map(j => make("option", { value: j }, names[j])));
  pick.value = first;
  const legend = make("div", { className: "legend" },
    make("span", {}, make("span", { className: "dot" }), "What people say"),
    make("span", {}, make("span", { className: "dot judge" }), "What this judge says: ", pick));
  const rows = make("div", { className: "bars" });
  const at = x => `${x * 100}%`;
  const draw = () => {
    const { systems } = summary.judges[pick.value].products;
    rows.replaceChildren(...Object.entries(systems).sort((a, b) => b[1].people - a[1].people).map(([id, s]) => {
      const line = make("i"), people = make("b"), judge = make("b", { className: "judge" });
      line.style.left = at(Math.min(s.people, s.judge));
      line.style.width = at(Math.abs(s.people - s.judge));
      people.style.left = at(s.people);
      judge.style.left = at(s.judge);
      const numbers = make("small", {}, `people ${percent(s.people)}, judge ${percent(s.judge)}`);
      return make("div", { className: "row" },
        make("div", { className: "label" }, SYSTEMS[id], numbers),
        make("div", { className: "track" }, line, people, judge));
    }));
  };
  pick.onchange = draw;
  draw();
  const key = make("p", { className: "key" }, "Share of answers without a single unsupported detail, from 0% on the left to 100% on the right.");
  return make("div", {}, legend, rows, key);
}

/** How far each way of measuring lands from the truth, on average. */
export function wayChart(ways) {
  const widest = Math.max(...ways.map(w => w.miss)), best = Math.min(...ways.map(w => w.miss));
  return make("div", { className: "bars" }, ...ways.map(({ label, note, miss }) => {
    const bar = make("i"), text = make("em", {}, `${(miss * 100).toFixed(1)} points off`);
    bar.style.width = text.style.left = `${(miss / widest) * 72}%`;
    return make("div", { className: "row" },
      make("div", { className: "label" }, label, make("small", {}, note)),
      make("div", { className: `track fill${miss === best ? " best" : ""}` }, bar, text));
  }));
}

/** Differences between versions, with the range they may really have. */
export function changeChart(rows) {
  const reach = 0.16, at = x => `${((x + reach) / (2 * reach)) * 100}%`;
  return make("div", { className: "bars" }, ...rows.map(({ label, note, change: [value, low, high] }) => {
    const range = make("i"), dot = make("b"), zero = make("span", { className: "zero" });
    const text = make("em", {}, `${points(value)} points`);
    range.style.left = at(low);
    range.style.width = `${((high - low) / (2 * reach)) * 100}%`;
    dot.style.left = text.style.left = at(value);
    zero.style.left = at(0);
    return make("div", { className: "row" },
      make("div", { className: "label" }, label, make("small", {}, note)),
      make("div", { className: "track" }, zero, range, dot, text));
  }));
}

export function finding(title, texts, chart) {
  return make("article", { className: "finding" },
    make("div", {}, make("h3", {}, title), ...texts.map(text => make("p", {}, text))),
    make("div", {}, chart));
}

export function drawFindings(data, names) {
  const { summary } = data;
  const of = id => ({ name: names[id], ...summary.judges[id] });
  const qwen = of("qwen3.5-4b"), gemma = of("gemma-4-e4b"), granite = of("granite-guardian-4.1-8b"), lettuce = of("lettucedetect-large");
  const { ways } = qwen.products, gpt4 = gemma.products.systems["gpt-4-0613"];
  const models = { "qwen3.5-4b": "4B", "qwen3.5-9b": "9B", "qwen3.6-35b": "35B" };
  const answers = Object.values(summary.sizes).reduce((a, b) => a + b);
  const docs = make("a", { href: "https://github.com/anshumann7773/perjury-llm-evals/blob/main/docs/03-measurements.md" }, "How this was measured");
  document.getElementById("findings").append(
    make("h2", { className: "lead" }, "The best lie catcher was the worst judge"),
    make("p", { className: "sum" }, `Many companies let one AI check the answers of another. We gave four such judges ${answers.toLocaleString("en")} answers where the truth is known, and compared.`),
    finding("Which lies get through", [
      `Every lie here is a right answer with one detail changed. ${gemma.name} misses almost nothing. ${lettuce.name} lets ${percent(1 - lettuce.lies.name[0])} of the swapped names pass.`,
      "A plain rule, without any AI, finds nearly every changed number and none of the swapped names. Rules and judges belong together.",
    ], liesTable(data, names)),
    finding("On real answers, the picture turns around", [
      `People read answers from six AI products and marked every unsupported detail. They found ${percent(gpt4.people)} of GPT-4's answers good. ${gemma.name} says ${percent(gpt4.judge)}. It catches nearly every lie because it objects to almost everything.`,
      `${granite.name} is built for this job and has the opposite problem: it catches only ${percent(granite.ragtruth.catchesBad[0])} of the real mistakes. ${lettuce.name} comes closest, and it was trained on verdicts like these.`,
    ], productChart(data, names, "gemma-4-e4b")),
    finding("Fifty answers read by a person fix it", [
      `${qwen.name} is far off by itself. A person who reads only 50 answers gets much closer to the truth. Both together come closest, though only by a little.`,
      make("span", {}, "The usual correction formula did worse than the 50 answers alone. ", docs),
    ], wayChart([
      { label: `${qwen.name} alone`, note: "reads all answers", miss: ways.judge.miss },
      { label: "Correction formula", note: "judge, adjusted with 50 labels", miss: ways.corrected.miss },
      { label: "A person alone", note: "reads 50 answers", miss: ways.labels.miss },
      { label: "Person and judge", note: "what Perjury does", miss: ways.both.miss },
    ])),
    finding("Many improvements are only luck", [
      "A document assistant answered the same 189 questions with three AI models. The larger ones look worse, and two of the differences pass the usual test. But three comparisons give luck three chances, and after allowing for that, none is certain.",
      `To notice a change of 5 points you need about ${summary.casesNeeded["5%"]} questions.`,
    ], make("div", {}, changeChart(summary.rag.map(({ before, after, fixed, broken, change }) =>
      ({ label: `Qwen ${models[before]} to ${models[after]}`, note: `${fixed} fixed, ${broken} broken`, change }))),
    make("p", { className: "key" }, "The dot is the measured change, the bar shows where the real one probably lies. The dashed line means no change."))),
  );
}
