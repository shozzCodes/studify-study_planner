"use strict";

/* The browser only displays what the server returns. Sorting, searching,
   ranking and undo all happen on the server. Task text is always inserted with
   textContent, never as HTML. */

const $ = (id) => document.getElementById(id);

class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

const state = {
  mode: "list",            // "list" | "search" | "due"
  query: "",
  start: "",
  end: "",
  sort: "",
  order: "asc",
  thenSort: "",
  thenOrder: "asc",
  subject: "",
  editingId: null,
  tab: "tasks",
};

/* ---------- small helpers ---------- */

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined && text !== null) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function button(label, handler, className) {
  const element = node("button", label, className);
  element.type = "button";
  element.addEventListener("click", handler);
  return element;
}

function showMessage(id, text) {
  const element = $(id);
  element.textContent = text;
  element.hidden = !text;
}

function clearMessages() {
  showMessage("error", "");
  showMessage("info", "");
}

function showError(text) {
  showMessage("info", "");
  showMessage("error", text);
}

function showInfo(text) {
  showMessage("error", "");
  showMessage("info", text);
}

function handleError(error) {
  if (error instanceof ApiError && error.status === 401) {
    showAuth("Your session has expired. Please log in again.");
  } else {
    showError(error instanceof Error ? error.message : String(error));
  }
}

/* ---------- API ---------- */

let pendingRequests = 0;
let wakingTimer = null;

function describe(data, status) {
  if (data && typeof data.detail === "string") return data.detail;
  if (data && Array.isArray(data.detail)) {
    return data.detail.map((item) => `${item.field}: ${item.message}`).join("; ");
  }
  return `Request failed (${status})`;
}

async function api(method, path, body) {
  pendingRequests += 1;
  if (pendingRequests === 1) {
    wakingTimer = setTimeout(() => { $("waking").hidden = false; }, 3000);
  }
  try {
    const options = { method, credentials: "same-origin", headers: {} };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    let response;
    try {
      response = await fetch(path, options);
    } catch (networkError) {
      throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
    }
    if (response.status === 204) return null;
    let data = null;
    try {
      data = await response.json();
    } catch (parseError) {
      data = null;
    }
    if (!response.ok) throw new ApiError(response.status, describe(data, response.status));
    return data;
  } finally {
    pendingRequests -= 1;
    if (pendingRequests === 0) {
      clearTimeout(wakingTimer);
      $("waking").hidden = true;
    }
  }
}

/* ---------- login and logout ---------- */

function showAuth(message) {
  state.mode = "list";
  state.query = "";
  state.start = "";
  state.end = "";
  state.sort = "";
  state.order = "asc";
  state.thenSort = "";
  state.thenOrder = "asc";
  state.subject = "";
  state.tab = "tasks";
  resetForm();
  $("app").hidden = true;
  $("auth").hidden = false;
  $("logout").hidden = true;
  $("who").textContent = "";
  clearMessages();
  if (message) showError(message);
}

async function showApp(user) {
  $("auth").hidden = true;
  $("app").hidden = false;
  $("logout").hidden = false;
  $("who").textContent = user.username;
  syncControls();
  selectTab("tasks");
  await refreshAll();
}

async function authenticate(register) {
  clearMessages();
  const credentials = {
    username: $("auth-username").value.trim(),
    password: $("auth-password").value,
  };
  try {
    if (register) await api("POST", "/api/auth/register", credentials);
    const user = await api("POST", "/api/auth/login", credentials);
    $("auth-password").value = "";
    await showApp(user);
  } catch (error) {
    showError(error.message);
  }
}

async function logout() {
  try {
    await api("POST", "/api/auth/logout");
  } catch (error) {
    // Even if the server cannot be reached, leave the screen.
  }
  showAuth("");
}

/* ---------- loading data ---------- */

function tasksPath() {
  if (state.mode === "search") {
    return "/api/tasks/search?q=" + encodeURIComponent(state.query);
  }
  if (state.mode === "due") {
    return "/api/tasks/due?start=" + encodeURIComponent(state.start) +
           "&end=" + encodeURIComponent(state.end);
  }
  const params = new URLSearchParams();
  if (state.sort) {
    params.set("sort", state.sort);
    params.set("order", state.order);
    if (state.thenSort) {
      params.set("then_sort", state.thenSort);
      params.set("then_order", state.thenOrder);
    }
  }
  if (state.subject.trim()) params.set("subject", state.subject.trim());
  const query = params.toString();
  return "/api/tasks" + (query ? "?" + query : "");
}

async function loadTasks() {
  const tasks = await api("GET", tasksPath());
  renderTasks(tasks);
  updateViewLabel();
  updateSortHeaders();
}

async function loadStudyNext() {
  renderStudyNext(await api("GET", "/api/study-next?n=5"));
}

async function loadActivity() {
  renderActivity(await api("GET", "/api/activity"));
}

async function loadInspector() {
  renderInspector(await api("GET", "/api/inspector"));
}

async function refreshAll() {
  try {
    await loadStudyNext();
    await loadTasks();          // after study-next, so the Inspector shows this operation
    await loadActivity();
    if (state.tab === "inspector") await loadInspector();
  } catch (error) {
    handleError(error);
  }
}

async function showTasks() {
  try {
    await loadTasks();
    if (state.tab === "inspector") await loadInspector();
  } catch (error) {
    handleError(error);
  }
}

/* ---------- rendering ---------- */

function renderTasks(tasks) {
  const body = $("task-rows");
  body.replaceChildren();
  $("empty-tasks").hidden = tasks.length !== 0;
  for (const task of tasks) {
    const row = document.createElement("tr");
    if (task.status === "completed") row.classList.add("done");
    if (task.overdue) row.classList.add("overdue");

    const deadline = node("td", task.deadline, "deadline");
    if (task.overdue) deadline.appendChild(node("span", "overdue", "badge"));

    const actions = node("td", null, "actions");
    actions.appendChild(button("Edit", () => startEdit(task)));
    if (task.status !== "completed") {
      actions.appendChild(button("Complete", () => completeTask(task)));
    }
    actions.appendChild(button("Delete", () => deleteTask(task), "danger"));

    row.append(
      node("td", task.title),
      node("td", task.subject),
      deadline,
      node("td", String(task.priority)),
      node("td", String(task.est_hours)),
      node("td", task.status),
      actions,
    );
    body.appendChild(row);
  }
}

function renderStudyNext(tasks) {
  const list = $("next-list");
  list.replaceChildren();
  $("next-empty").hidden = tasks.length !== 0;
  for (const task of tasks) {
    const item = node("li");
    item.appendChild(node("strong", task.title));
    item.appendChild(node("span", ` (${task.subject}) due ${task.deadline}, priority ${task.priority}`, "muted"));
    if (task.overdue) item.appendChild(node("span", "overdue", "badge"));
    list.appendChild(item);
  }
}

function renderActivity(entries) {
  const list = $("activity-list");
  list.replaceChildren();
  $("activity-empty").hidden = entries.length !== 0;
  for (const entry of entries) {
    const when = new Date(entry.when);
    const time = Number.isNaN(when.getTime()) ? entry.when : when.toLocaleTimeString();
    list.appendChild(node("li", `${time}: ${entry.action}, ${entry.title}`));
  }
}

function fillKeyValues(target, rows) {
  target.replaceChildren();
  for (const [name, value] of rows) {
    const row = document.createElement("tr");
    row.append(node("th", name), node("td", String(value)));
    target.appendChild(row);
  }
}

function fillBuckets(target, buckets) {
  target.replaceChildren();
  let empty = 0;
  buckets.forEach((keys, index) => {
    if (keys.length === 0) {
      empty += 1;
    } else {
      target.appendChild(node("li", `bucket ${index}: ${keys.join(" \u2192 ")}`));
    }
  });
  target.appendChild(node("li", `${empty} empty buckets`, "muted"));
}

function fillStack(target, records) {
  target.replaceChildren();
  if (records.length === 0) {
    target.appendChild(node("li", "empty", "muted"));
    return;
  }
  for (const record of records) {
    target.appendChild(node("li", `${record.action}: task ${record.task_id}, ${record.title}`));
  }
}

function hashRows(stats) {
  return [
    ["Entries", stats.size],
    ["Buckets (capacity)", stats.capacity],
    ["Load factor", stats.load_factor.toFixed(2)],
    ["Resizes", stats.resize_count],
    ["Longest chain", stats.longest_chain],
    ["Empty buckets", stats.empty_buckets],
  ];
}

function renderInspector(data) {
  fillKeyValues($("insp-array"), [
    ["Items", data.array.size],
    ["Capacity", data.array.capacity],
    ["Times doubled", data.array.resize_count],
  ]);
  if (data.last_operation) {
    fillKeyValues($("insp-op"), [
      ["Operation", data.last_operation.name],
      ["Comparisons", data.last_operation.comparisons],
      ["Results", data.last_operation.results],
      ["Tasks in total", data.last_operation.total_tasks],
    ]);
  } else {
    fillKeyValues($("insp-op"), [["Operation", "none yet"]]);
  }
  fillKeyValues($("insp-id-stats"), hashRows(data.id_index));
  fillBuckets($("insp-id-buckets"), data.id_index.buckets);
  fillKeyValues($("insp-subject-stats"), hashRows(data.subject_index));
  fillBuckets($("insp-subject-buckets"), data.subject_index.buckets);
  fillStack($("insp-undo"), data.undo_stack);
  fillStack($("insp-redo"), data.redo_stack);
}

function updateViewLabel() {
  let text = "All tasks";
  if (state.mode === "search") {
    text = `Search results for \u201c${state.query}\u201d`;
  } else if (state.mode === "due") {
    text = `Tasks due from ${state.start} to ${state.end}`;
  } else if (state.subject.trim()) {
    text = `Tasks in subject \u201c${state.subject.trim()}\u201d`;
  }
  $("view-label").textContent = text;
  $("show-all").hidden = state.mode === "list" && !state.subject.trim();
}

function updateSortHeaders() {
  for (const element of document.querySelectorAll(".sort-btn")) {
    const active = state.mode === "list" && state.sort === element.dataset.sort;
    const arrow = active ? (state.order === "asc" ? " \u25B2" : " \u25BC") : "";
    element.textContent = element.dataset.label + arrow;
    const direction = active ? (state.order === "asc" ? "ascending" : "descending") : "none";
    element.closest("th").setAttribute("aria-sort", direction);
  }
}

function syncControls() {
  $("sort-by").value = state.sort;
  $("sort-order").value = state.order;
  $("then-by").value = state.thenSort;
  $("then-order").value = state.thenOrder;
  $("subject-filter").value = state.subject;
  $("then-by").disabled = !state.sort;
  $("then-order").disabled = !state.sort;
}

/* ---------- tabs ---------- */

function selectTab(name) {
  state.tab = name;
  for (const tab of ["tasks", "inspector"]) {
    $("tab-" + tab).setAttribute("aria-selected", String(tab === name));
    $("panel-" + tab).hidden = tab !== name;
  }
  if (name === "inspector") loadInspector().catch(handleError);
}

/* ---------- task form ---------- */

function resetForm() {
  state.editingId = null;
  $("task-form").reset();
  $("form-title").textContent = "Add a task";
  $("save-btn").textContent = "Add task";
  $("status-field").hidden = true;
  $("cancel-btn").hidden = true;
}

function startEdit(task) {
  clearMessages();
  state.editingId = task.id;
  $("f-title").value = task.title;
  $("f-subject").value = task.subject;
  $("f-deadline").value = task.deadline;
  $("f-priority").value = String(task.priority);
  $("f-hours").value = String(task.est_hours);
  $("f-status").value = task.status;
  $("form-title").textContent = "Edit task";
  $("save-btn").textContent = "Save changes";
  $("status-field").hidden = false;
  $("cancel-btn").hidden = false;
  $("task-form").scrollIntoView({ behavior: "smooth", block: "center" });
  $("f-title").focus();
}

async function saveTask(event) {
  event.preventDefault();
  clearMessages();
  const payload = {
    title: $("f-title").value,
    subject: $("f-subject").value,
    deadline: $("f-deadline").value,
    priority: Number($("f-priority").value),
    est_hours: parseFloat($("f-hours").value),
  };
  if (Number.isNaN(payload.est_hours)) payload.est_hours = null;
  try {
    if (state.editingId === null) {
      await api("POST", "/api/tasks", payload);
      showInfo("Task added.");
    } else {
      payload.status = $("f-status").value;
      await api("PUT", "/api/tasks/" + state.editingId, payload);
      showInfo("Task updated.");
    }
    resetForm();
    await refreshAll();
  } catch (error) {
    handleError(error);
  }
}

async function completeTask(task) {
  clearMessages();
  try {
    await api("POST", `/api/tasks/${task.id}/complete`);
    if (state.editingId === task.id) resetForm();
    showInfo("Task completed.");
    await refreshAll();
  } catch (error) {
    handleError(error);
  }
}

async function deleteTask(task) {
  if (!window.confirm(`Delete \u201c${task.title}\u201d?`)) return;
  clearMessages();
  try {
    await api("DELETE", "/api/tasks/" + task.id);
    if (state.editingId === task.id) resetForm();
    showInfo("Task deleted. You can undo this.");
    await refreshAll();
  } catch (error) {
    handleError(error);
  }
}

async function undoRedo(kind) {
  clearMessages();
  try {
    const result = await api("POST", "/api/" + kind);
    resetForm();
    showInfo(`${kind === "undo" ? "Undid" : "Redid"}: ${result.action}`);
    await refreshAll();
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      showInfo(`Nothing to ${kind}.`);
    } else {
      handleError(error);
    }
  }
}

async function addSamples() {
  clearMessages();
  try {
    const result = await api("POST", "/api/sample-data?count=20");
    showInfo(`Added ${result.added} sample tasks. Undo history was cleared.`);
    await refreshAll();
  } catch (error) {
    handleError(error);
  }
}

/* ---------- filters, search, sorting ---------- */

function applySortForm(event) {
  if (event) event.preventDefault();
  clearMessages();
  state.mode = "list";
  state.sort = $("sort-by").value;
  state.order = $("sort-order").value;
  state.thenSort = state.sort ? $("then-by").value : "";
  state.thenOrder = $("then-order").value;
  state.subject = $("subject-filter").value;
  syncControls();
  showTasks();
}

function sortByHeader(key) {
  clearMessages();
  if (state.mode === "list" && state.sort === key) {
    state.order = state.order === "asc" ? "desc" : "asc";
  } else {
    state.sort = key;
    state.order = "asc";
  }
  state.mode = "list";
  syncControls();
  showTasks();
}

function runSearch(event) {
  event.preventDefault();
  clearMessages();
  const text = $("search-q").value.trim();
  if (!text) {
    showError("Enter some text to search for.");
    return;
  }
  state.mode = "search";
  state.query = text;
  showTasks();
}

function runRange(event) {
  event.preventDefault();
  clearMessages();
  const start = $("range-start").value;
  const end = $("range-end").value;
  if (!start || !end) {
    showError("Choose both dates.");
    return;
  }
  state.mode = "due";
  state.start = start;
  state.end = end;
  showTasks();
}

function showAll() {
  clearMessages();
  state.mode = "list";
  state.subject = "";
  syncControls();
  showTasks();
}

/* ---------- start-up ---------- */

function wireEvents() {
  $("auth-form").addEventListener("submit", (event) => {
    event.preventDefault();
    authenticate(false);
  });
  $("register-btn").addEventListener("click", () => authenticate(true));
  $("logout").addEventListener("click", logout);

  $("tab-tasks").addEventListener("click", () => selectTab("tasks"));
  $("tab-inspector").addEventListener("click", () => selectTab("inspector"));
  $("inspector-refresh").addEventListener("click", () => loadInspector().catch(handleError));

  $("undo-btn").addEventListener("click", () => undoRedo("undo"));
  $("redo-btn").addEventListener("click", () => undoRedo("redo"));
  $("seed-btn").addEventListener("click", addSamples);

  $("sort-form").addEventListener("submit", applySortForm);
  for (const id of ["sort-by", "sort-order", "then-by", "then-order"]) {
    $(id).addEventListener("change", () => applySortForm());
  }
  for (const element of document.querySelectorAll(".sort-btn")) {
    element.addEventListener("click", () => sortByHeader(element.dataset.sort));
  }
  $("search-form").addEventListener("submit", runSearch);
  $("range-form").addEventListener("submit", runRange);
  $("show-all").addEventListener("click", showAll);

  $("task-form").addEventListener("submit", saveTask);
  $("cancel-btn").addEventListener("click", () => { clearMessages(); resetForm(); });
}

async function init() {
  wireEvents();
  try {
    const user = await api("GET", "/api/auth/me");
    await showApp(user);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      showAuth("");
    } else {
      showAuth("");
      showError(error.message);
    }
  }
}

init();