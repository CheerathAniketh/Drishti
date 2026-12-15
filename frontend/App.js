/* ---------- config: edit these when you ingest new documents ---------- */

const DOCS = [
  { name: "Attention Is All You Need", note: "Research paper" },
  { name: "DBMS notes", note: "Handwritten notes" },
  { name: "WEF Future of Jobs 2027", note: "Report, 345 pages" },
];

const EXAMPLES = [
  { tag: "Report", q: "What share of employers are mitigating the risk of skill erosion?" },
  { tag: "Report", q: "Which skills are expected to grow in importance by 2032?" },
  { tag: "Paper", q: "What is multi-head attention?" },
  { tag: "Handwritten notes", q: "What are the different types of SQL commands?" },
];

/* ---------- helpers ---------- */

const $ = (id) => document.getElementById(id);

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function svg(size, strokeWidth, paths) {
  return (
    `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" ` +
    `stroke-width="${strokeWidth}" stroke-linecap="round" stroke-linejoin="round">${paths}</svg>`
  );
}
const eyeIcon = (size = 22) =>
  svg(size, 1.8, '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>');
const sendIcon = () => svg(18, 2.4, '<path d="M12 19V5M5 12l7-7 7 7"/>');
const menuIcon = () => svg(20, 2, '<path d="M4 6h16M4 12h16M4 18h16"/>');

/* ---------- markdown + math ----------
   Math is pulled out before markdown runs (marked would eat the backslashes in \( \)),
   rendered with KaTeX, and put back after the markdown has been sanitized. */

function renderMarkdown(text) {
  const maths = [];
  const stash = (tex, display) => {
    maths.push({ tex, display });
    return "MATHTOKEN" + (maths.length - 1) + "X";
  };

  const prepared = text
    .replace(/\\\[([\s\S]+?)\\\]/g, (_, t) => stash(t, true))
    .replace(/\$\$([\s\S]+?)\$\$/g, (_, t) => stash(t, true))
    .replace(/\\\(([\s\S]+?)\\\)/g, (_, t) => stash(t, false));

  const html = DOMPurify.sanitize(marked.parse(prepared, { gfm: true, breaks: true }));

  return html.replace(/MATHTOKEN(\d+)X/g, (_, i) => {
    const m = maths[Number(i)];
    try {
      return katex.renderToString(m.tex.trim(), { displayMode: m.display, throwOnError: false });
    } catch (e) {
      return DOMPurify.sanitize(m.tex);
    }
  });
}

/* ---------- page elements ---------- */

const column = $("column");
const scrollBox = $("scroll");
const input = $("input");
const sendBtn = $("sendBtn");
const sidebar = $("sidebar");
let busy = false;

$("brandIcon").innerHTML = eyeIcon(22);
$("menuBtn").innerHTML = menuIcon();
sendBtn.innerHTML = sendIcon();

DOCS.forEach((d) => {
  const row = el("div", "doc", d.name);
  row.appendChild(el("small", "", d.note));
  $("docs").appendChild(row);
});

/* ---------- rendering ---------- */

function scrollToBottom() {
  scrollBox.scrollTo({ top: scrollBox.scrollHeight, behavior: "smooth" });
}

function showWelcome() {
  const box = el("div", "welcome");

  const logo = el("div", "logo");
  logo.innerHTML = eyeIcon(44);
  box.appendChild(logo);
  box.appendChild(el("h1", "", "Ask your documents"));
  box.appendChild(el("p", "", "Answers are grounded in the loaded documents and cite their pages."));

  const grid = el("div", "examples");
  EXAMPLES.forEach((e) => {
    const btn = el("button", "example");
    btn.appendChild(el("span", "", e.tag));
    btn.appendChild(document.createTextNode(e.q));
    btn.addEventListener("click", () => send(e.q));
    grid.appendChild(btn);
  });
  box.appendChild(grid);

  column.appendChild(box);
}

function avatar() {
  const a = el("div", "avatar");
  a.innerHTML = eyeIcon(16);
  return a;
}

function addUser(text) {
  const row = el("div", "row user");
  row.appendChild(el("div", "bubble", text));
  column.appendChild(row);
}

function addAssistant(data) {
  const row = el("div", "row");
  row.appendChild(avatar());

  const content = el("div", "content");

  const md = el("div", "md");
  md.innerHTML = renderMarkdown(data.answer);
  content.appendChild(md);

  if (data.sources && data.sources.length > 0) {
    const chips = el("div", "chips");
    chips.appendChild(el("span", "label", "Sources"));
    data.sources.forEach((p) => chips.appendChild(el("span", "chip", "p. " + p)));
    content.appendChild(chips);
  }

  const meta = el("div", "meta");
  meta.appendChild(
    el("span", "", `Retrieval ${data.retrieval_time}s · Generation ${data.generation_time}s`),
  );
  const copyBtn = el("button", "", "Copy");
  copyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(data.answer);
      copyBtn.textContent = "Copied";
      setTimeout(() => (copyBtn.textContent = "Copy"), 1500);
    } catch (e) {
      /* clipboard unavailable */
    }
  });
  meta.appendChild(copyBtn);
  content.appendChild(meta);

  row.appendChild(content);
  column.appendChild(row);
}

function addError(question, message) {
  const row = el("div", "row");
  row.appendChild(avatar());

  const content = el("div", "content");
  const box = el("div", "error", "Something went wrong: " + message);
  const retry = el("button", "", "Try again");
  retry.addEventListener("click", () => send(question));
  const wrap = el("div");
  wrap.appendChild(retry);
  box.appendChild(wrap);

  content.appendChild(box);
  row.appendChild(content);
  column.appendChild(row);
}

function showThinking() {
  const row = el("div", "row");
  row.id = "thinking";
  row.appendChild(avatar());
  const content = el("div", "content");
  const dots = el("div", "dots");
  dots.innerHTML = "<i></i><i></i><i></i>";
  content.appendChild(dots);
  row.appendChild(content);
  column.appendChild(row);
}

function hideThinking() {
  const row = $("thinking");
  if (row) row.remove();
}

/* ---------- sending ---------- */

async function askQuestion(question) {
  const res = await fetch("/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });

  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail || detail;
    } catch (e) {
      /* body was not JSON */
    }
    throw new Error(detail);
  }
  return res.json();
}

async function send(question) {
  if (busy) return;
  busy = true;
  updateSendState();

  const welcome = column.querySelector(".welcome");
  if (welcome) welcome.remove();

  addUser(question);
  showThinking();
  scrollToBottom();

  try {
    const data = await askQuestion(question);
    hideThinking();
    addAssistant(data);
  } catch (e) {
    hideThinking();
    addError(question, e.message);
  } finally {
    busy = false;
    updateSendState();
    scrollToBottom();
  }
}

/* ---------- composer ---------- */

function updateSendState() {
  sendBtn.disabled = busy || !input.value.trim();
}

function autosize() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 180) + "px";
}

function submit() {
  const q = input.value.trim();
  if (!q || busy) return;
  input.value = "";
  autosize();
  send(q);
}

input.addEventListener("input", () => {
  autosize();
  updateSendState();
});

input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    submit();
  }
});

sendBtn.addEventListener("click", submit);

/* ---------- sidebar ---------- */

$("newChat").addEventListener("click", () => {
  column.innerHTML = "";
  showWelcome();
  sidebar.classList.remove("open");
});

$("menuBtn").addEventListener("click", () => sidebar.classList.toggle("open"));

/* ---------- start ---------- */

showWelcome();
input.focus();