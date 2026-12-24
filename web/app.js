const $ = (s) => document.querySelector(s);
const colors = {
  Housing: "#29786a",
  Food: "#ffab61",
  Travel: "#9e91ec",
  Study: "#7ec9db",
  Leisure: "#ef859a",
    Health: "#dc5264",
  Other: "#b1d865",
};
const money = (n) =>
  (n / 100).toLocaleString("en-GB", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }) + " zł";
const today = new Date().toLocaleDateString("sv-SE");
const month = $("#month"),
  edit = $("#edit"),
  dialog = $("dialog");
let data,
  editing,
  sequence = 0,
  timer;
month.value = today.slice(0, 7);
for (const c of Object.keys(colors)) {
  $("#filter").add(new Option(c, c));
  edit.elements.category.add(new Option(c, c));
}
function message(text) {
  const box = $("#error");
  (dialog.open ? dialog : document.body).append(box);
  box.hidden = false;
  box.textContent = text;
  clearTimeout(timer);
  timer = setTimeout(() => (box.hidden = true), 4500);
}
function signedIn(ok) {
  $("#board").hidden = $("#logout").hidden = !ok;
  $("#auth").hidden = ok;
  if (!ok) {
    dialog.close();
    $("#who").textContent = "";
    $("#find").value = $("#filter").value = "";
    data = null;
  }
}
async function api(path, method = "GET", body) {
  const r = await fetch("/api/" + path, {
    method,
    headers: { "Content-Type": "application/json", "X-Plan": "1" },
    body: JSON.stringify(body),
  });
  if (r.status === 204) return;
  const result = await r.json();
  if (!r.ok) {
    if (r.status === 401) signedIn(false);
    throw Error(
      r.status === 422
        ? "Check the date, amount and required fields."
        : result.detail,
    );
  }
  return result;
}
function node(parent, tag, text = "") {
  const element = document.createElement(tag);
  element.textContent = text;
  parent.append(element);
  return element;
}
async function refresh(first = false) {
  const ticket = ++sequence;
  if (!month.value) month.value = today.slice(0, 7);
  const selected = month.value;
  try {
    const next = await api("month/" + selected);
    if (ticket !== sequence) return;
    data = { ...next, month: selected };
    signedIn(true);
    $("#who").textContent = data.username;
    const spent = Object.values(data.totals).reduce((a, b) => a + b, 0);
    const left = data.budget - spent;
    $("#balance").textContent = money(data.budget ? Math.abs(left) : spent);
    $("#caption").textContent = !data.budget
      ? "Spent this month"
      : left < 0
        ? "Over budget"
        : "Available to spend";
    $("#limit").textContent = data.budget ? "Edit budget" : "Set budget";
    $("progress").value = data.budget ? (100 * spent) / data.budget : 0;
    $("#used").textContent = money(spent) + " spent";
    $("#budget").textContent = data.budget
      ? money(data.budget) + " limit"
      : "No limit set";
    $("#chart").replaceChildren();
    $("#legend").replaceChildren();
    for (const [category, value] of Object.entries(data.totals)) {
      const bar = node($("#chart"), "div");
      bar.style.flex = value;
      bar.style.background = colors[category];
      const key = node($("#legend"), "div");
      node(key, "em").style.background = colors[category];
      node(key, "span", category);
      node(key, "b", money(value));
    }
    if (!spent)
      $("#legend").textContent = "Add your first expense to see the breakdown.";
    render();
  } catch (e) {
    if (ticket !== sequence) return;
    if (data) month.value = data.month;
    else signedIn(false);
    if (!first || e.message !== "Please sign in again") message(e.message);
  }
}
function render() {
  const list = $("#items");
  list.replaceChildren();
  const matches = data.expenses.filter(
    (x) =>
      (!$("#filter").value || x.category === $("#filter").value) &&
      x.title.toLowerCase().includes($("#find").value.trim().toLowerCase()),
  );
  for (const x of matches) {
    const row = node(list, "div");
    row.className = "row";
    node(row, "em").style.background = colors[x.category];
    const info = node(row, "div");
    node(info, "b", x.title);
    node(
      info,
      "span",
      x.category +
        " · " +
        new Date(x.day + "T12:00").toLocaleDateString("en-GB", {
          day: "numeric",
          month: "short",
        }),
    );
    node(row, "b", money(x.cents));
    node(row, "button", "Edit").onclick = () => openForm(x);
    node(row, "button", "Delete").onclick = async () => {
      if (!confirm("Delete " + x.title + "?")) return;
      await api("expenses/" + x.id, "DELETE");
      await refresh();
    };
  }
  $("#count").textContent = matches.length
    ? matches.length +
      " shown · " +
      money(matches.reduce((a, x) => a + x.cents, 0))
    : "No matching expenses";
}
function openForm(x) {
  editing = x;
  edit.reset();
  const budget = x === "budget";
  $("fieldset").disabled = budget;
  $("#heading").textContent = budget
    ? "Monthly budget"
    : x
      ? "Edit expense"
      : "Add expense";
  const fields = edit.elements;
  fields.title.value = x?.title || "";
  fields.category.value = x?.category || "Food";
  fields.day.value =
    x?.day || (today.startsWith(data.month) ? today : data.month + "-01");
  fields.amount.value = (budget ? data.budget : x?.cents) / 100 || "";
  dialog.showModal();
}
edit.onsubmit = async (e) => {
  e.preventDefault();
  const values = Object.fromEntries(new FormData(edit));
  values.cents = Math.round(Number(values.amount) * 100);
  delete values.amount;
  const save = edit.querySelector("button");
  save.disabled = true;
  try {
    if (editing === "budget") await api("budgets/" + data.month, "PUT", values);
    else {
      await api(
        editing ? "expenses/" + editing.id : "expenses",
        editing ? "PUT" : "POST",
        values,
      );
      month.value = values.day.slice(0, 7);
      $("#find").value = $("#filter").value = "";
    }
    dialog.close();
    await refresh();
  } finally {
    save.disabled = false;
  }
};
$("#auth").onsubmit = async (e) => {
  e.preventDefault();
  await api(
    e.submitter.value,
    "POST",
    Object.fromEntries(new FormData(e.target)),
  );
  e.target.reset();
  await refresh();
};
$("#logout").onclick = async () => {
  await api("logout", "POST");
  sequence++;
  signedIn(false);
};
$("#cancel").onclick = () => dialog.close();
$("#limit").onclick = () => openForm("budget");
$("#add").onclick = () => openForm(null);
$("#find").oninput = $("#filter").onchange = render;
month.onchange = () => refresh();
window.onunhandledrejection = (e) => message(e.reason.message);
refresh(true);
