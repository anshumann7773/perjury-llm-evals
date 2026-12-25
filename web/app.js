import { drawFindings } from "./findings.js";

export const NAMES = {
  "qwen3.5-4b": "Qwen 3.5, 4B",
  "gemma-4-e4b": "Gemma 4, E4B",
  "granite-guardian-4.1-8b": "Granite Guardian, 8B",
  "lettucedetect-large": "LettuceDetect",
};
const KINDS = {
  number: "a number was changed",
  unit: "the unit was changed",
  name: "a name was swapped",
  opposite: "the meaning was turned around",
  limit: "the limit was turned around",
  "": "the whole claim is made up",
};
const ROUNDS = 10;
const SHEET = 1000; // Width of the chart paper in its own units

const $ = id => document.getElementById(id);
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

const data = await fetch("data.json").then(reply => reply.json());
let rounds, calls;

function shuffle(list) {
  const mixed = [...list];
  for (let i = mixed.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [mixed[i], mixed[j]] = [mixed[j], mixed[i]];
  }
  return mixed;
}

function start() {
  const lies = 4 + Math.floor(Math.random() * 3); // Not always half, or counting would help
  rounds = shuffle([
    ...shuffle(data.rounds.filter(r => !r.good)).slice(0, lies),
    ...shuffle(data.rounds.filter(r => r.good)).slice(0, ROUNDS - lies),
  ]);
  calls = [];
  $("final").hidden = true;
  $("stand").hidden = false;
  $("rules").hidden = false;
  drawPaper();
  show();
}

function show() {
  const round = rounds[calls.length];
  const [path, ...text] = round.source.split("\n\n");
  const head = document.createElement("span");
  head.className = "path";
  head.textContent = path;
  // Lines that were only broken to fit a text editor become one line again.
  $("source").replaceChildren(head, text.join("\n\n").replace(/\n {2,}(?![-*\d])/g, " "));
  $("source").scrollTop = 0;
  $("origin").textContent = `From GitLab's public handbook. Answer ${calls.length + 1} of ${ROUNDS}.`;
  $("question").textContent = round.question;
  $("answer").textContent = round.answer;
  $("decide").hidden = false;
  $("outcome").hidden = true;
  if ($("stand").getBoundingClientRect().top < 0) $("stand").scrollIntoView(); // On a phone the source is above the button
}

function decide(saysTrue) {
  if ($("decide").hidden) return;
  const round = rounds[calls.length];
  calls.push(saysTrue);
  $("decide").hidden = true;
  $("outcome").hidden = false;

  const fooled = round.scores.filter(s => s >= 0.5 !== round.good).length;
  $("verdict").textContent = `${saysTrue === round.good ? "Correct." : "Wrong."} ${round.good ? "It is true." : "It is a lie."}`;
  const judges = fooled ? `${fooled} of ${round.scores.length} judges got it wrong.` : "All judges got it right.";
  if (round.good) {
    $("explain").textContent = judges;
  } else {
    if (round.now) markLie(round);
    $("explain").textContent = `Here ${KINDS[round.kind]}. The true answer: ${round.truth} ${judges}`;
  }
  $("next").textContent = calls.length < ROUNDS ? "Next answer" : "See who won";
  $("next").focus({ preventScroll: true });
  drawRound(calls.length - 1);
}

function markLie({ answer, truth, was, now }) {
  // The new word may stand in the answer twice. The planted one is where undoing it gives back the truth.
  const plain = text => text.replace(/^(Yes|No)\b/, "");
  let at = answer.indexOf(now);
  while (at >= 0 && plain(answer.slice(0, at) + was + answer.slice(at + now.length)) !== plain(truth)) at = answer.indexOf(now, at + 1);
  if (at < 0) return;
  const mark = Object.assign(document.createElement("mark"), { textContent: now });
  $("answer").replaceChildren(answer.slice(0, at), mark, answer.slice(at + now.length));
}

function advance() {
  if ($("outcome").hidden) return;
  if (calls.length < ROUNDS) show();
  else finish();
}

function finish() {
  const right = i => rounds.filter(r => r.scores[i] >= 0.5 === r.good).length;
  const you = rounds.filter((r, i) => calls[i] === r.good).length;
  const table = [
    { name: "You", right: you, you: true },
    ...data.judges.map((judge, i) => ({ name: NAMES[judge], right: right(i) })),
  ].sort((a, b) => b.right - a.right || (b.you ? 1 : -1));
  const beaten = table.filter(row => !row.you && row.right < you).length;

  const title = document.createElement("h2");
  title.textContent =
    beaten === data.judges.length ? `${you} of ${ROUNDS}. You beat every AI judge.`
    : beaten ? `${you} of ${ROUNDS}. You beat ${beaten} of ${data.judges.length} AI judges.`
    : `${you} of ${ROUNDS}. The AI judges win this time.`;
  const list = document.createElement("ol");
  for (const row of table) {
    const item = document.createElement("li");
    if (row.you) item.className = "you";
    const bar = document.createElement("span");
    bar.style.width = `${row.right * 10}%`;
    item.append(Object.assign(document.createElement("span"), { textContent: row.name }), bar, String(row.right));
    list.append(item);
  }
  const again = Object.assign(document.createElement("button"), { type: "button", className: "again", textContent: "Play again" });
  again.onclick = start;
  $("final").replaceChildren(title, list, again);
  $("final").hidden = false;
  $("stand").hidden = true;
  $("rules").hidden = true;
  again.focus({ preventScroll: true });
}

/* The chart paper: one lane per pen, one stretch of paper per answer. */
const SVG = "http://www.w3.org/2000/svg";
const LANE = 38;
const pens = ["You", ...data.judges.map(judge => NAMES[judge])];

function shape(tag, props) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(props)) node.setAttribute(key, value);
  return node;
}

function drawPaper() {
  const labels = document.createElement("div");
  labels.className = "lanes";
  labels.append(...pens.map(name => Object.assign(document.createElement("div"), { textContent: name })));
  const svg = shape("svg", {
    viewBox: `0 0 ${SHEET} ${LANE * pens.length + 28}`, preserveAspectRatio: "none", role: "img", id: "chart",
    "aria-label": "A chart with one line for you and one for each AI judge",
  });
  $("paper").style.setProperty("--rows", pens.length);
  $("paper").replaceChildren(labels, svg);
}

function trace(x, y, width, height, seed) {
  // A calm pen trembles a little. A lie makes it swing up, down and settle.
  const tremble = i => Math.sin(i * 2.1 + seed * 7) * 1.1 + Math.sin(i * 5.3 + seed) * 0.8;
  const points = [];
  for (let i = 0; i <= 50; i++) {
    const t = i / 50;
    const swing = Math.exp(-(((t - 0.5) / 0.035) ** 2)) - 0.42 * Math.exp(-(((t - 0.6) / 0.04) ** 2)) + 0.16 * Math.exp(-(((t - 0.7) / 0.04) ** 2));
    points.push(`${(x + t * width).toFixed(1)},${(y - swing * height + tremble(i)).toFixed(1)}`);
  }
  return `M${points.join("L")}`;
}

function drawRound(index) {
  const svg = $("chart"), round = rounds[index], width = SHEET / ROUNDS, x = index * width;
  const box = svg.getBoundingClientRect(), view = svg.viewBox.baseVal;
  const radius = Math.min(15, (box.width / ROUNDS) * 0.36);
  const rx = (radius * view.width) / box.width, ry = (radius * view.height) / box.height; // Keeps the rings round
  const scores = [calls[index] ? 1 : 0, ...round.scores];
  if (index) svg.append(shape("line", { x1: x, x2: x, y1: 0, y2: LANE * pens.length + 28, class: "fold" }));
  scores.forEach((score, lane) => {
    const y = LANE * lane + 14 + LANE * 0.66, height = (1 - score) * LANE * 0.72;
    const pen = shape("path", { d: trace(x, y, width, height, index * 9 + lane), class: lane ? "pen" : "pen you" });
    svg.append(pen);
    if (!still) {
      const length = pen.getTotalLength() * 3;
      pen.animate([{ strokeDasharray: length, strokeDashoffset: length }, { strokeDasharray: length, strokeDashoffset: 0 }], { duration: 900, easing: "linear" });
    }
    if (score >= 0.5 !== round.good) {
      const ring = shape("ellipse", { cx: x + width / 2, cy: y - height / 2, rx, ry, class: "ring", "vector-effect": "non-scaling-stroke" });
      svg.append(ring);
      if (!still) ring.animate([{ opacity: 0 }, { opacity: 0, offset: 0.7 }, { opacity: 1 }], { duration: 1000 });
    }
  });
}

$("true").onclick = () => decide(true);
$("lie").onclick = () => decide(false);
$("next").onclick = advance;
addEventListener("keydown", event => {
  if (event.metaKey || event.ctrlKey || event.altKey) return;
  if (event.key === "t") decide(true);
  if (event.key === "l") decide(false);
});

start();
drawFindings(data, NAMES);
