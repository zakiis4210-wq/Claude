// タスク管理ツールのフロントエンドロジック

const form = document.getElementById("task-form");
const listEl = document.getElementById("task-list");
const emptyEl = document.getElementById("empty");
const countEl = document.getElementById("count");
const filterButtons = document.querySelectorAll(".filter");

let tasks = [];
let currentFilter = "all";

const PRIORITY_LABEL = { high: "優先度: 高", medium: "優先度: 中", low: "優先度: 低" };

// --- API 呼び出し ---------------------------------------------------------
async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok && res.status !== 204) {
    throw new Error(`API error: ${res.status}`);
  }
  return res.status === 204 ? null : res.json();
}

async function loadTasks() {
  tasks = await api("/api/tasks");
  render();
}

// --- 描画 -----------------------------------------------------------------
function isOverdue(task) {
  if (!task.due_date || task.done) return false;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return new Date(task.due_date) < today;
}

function formatDue(dateStr) {
  const d = new Date(dateStr);
  return `${d.getMonth() + 1}/${d.getDate()}`;
}

function visibleTasks() {
  if (currentFilter === "active") return tasks.filter((t) => !t.done);
  if (currentFilter === "done") return tasks.filter((t) => t.done);
  return tasks;
}

function render() {
  listEl.innerHTML = "";
  const shown = visibleTasks();

  emptyEl.classList.toggle("hidden", shown.length > 0);

  const remaining = tasks.filter((t) => !t.done).length;
  countEl.textContent = `未完了 ${remaining} 件 / 全 ${tasks.length} 件`;

  for (const task of shown) {
    listEl.appendChild(renderTask(task));
  }
}

function renderTask(task) {
  const li = document.createElement("li");
  li.className = `task priority-${task.priority}${task.done ? " done" : ""}`;

  // チェックボックス
  const checkbox = document.createElement("input");
  checkbox.type = "checkbox";
  checkbox.checked = task.done;
  checkbox.addEventListener("change", () => toggleDone(task));

  // 本文
  const body = document.createElement("div");
  body.className = "task-body";

  const title = document.createElement("div");
  title.className = "task-title";
  title.textContent = task.title;
  body.appendChild(title);

  const meta = document.createElement("div");
  meta.className = "task-meta";

  const prio = document.createElement("span");
  prio.className = `badge prio-${task.priority}`;
  prio.textContent = PRIORITY_LABEL[task.priority];
  meta.appendChild(prio);

  if (task.due_date) {
    const due = document.createElement("span");
    due.className = `badge due${isOverdue(task) ? " overdue" : ""}`;
    due.textContent = `📅 ${formatDue(task.due_date)}${isOverdue(task) ? " (期限切れ)" : ""}`;
    meta.appendChild(due);
  }

  for (const tag of task.tags) {
    const tagEl = document.createElement("span");
    tagEl.className = "badge";
    tagEl.textContent = `#${tag}`;
    meta.appendChild(tagEl);
  }

  body.appendChild(meta);

  // 削除ボタン
  const del = document.createElement("button");
  del.className = "delete";
  del.textContent = "✕";
  del.title = "削除";
  del.addEventListener("click", () => removeTask(task));

  li.append(checkbox, body, del);
  return li;
}

// --- 操作 -----------------------------------------------------------------
async function toggleDone(task) {
  await api(`/api/tasks/${task.id}`, {
    method: "PATCH",
    body: JSON.stringify({ done: !task.done }),
  });
  await loadTasks();
}

async function removeTask(task) {
  await api(`/api/tasks/${task.id}`, { method: "DELETE" });
  await loadTasks();
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    title: document.getElementById("title").value,
    priority: document.getElementById("priority").value,
    due_date: document.getElementById("due_date").value,
    tags: document.getElementById("tags").value,
  };
  if (!payload.title.trim()) return;

  await api("/api/tasks", { method: "POST", body: JSON.stringify(payload) });
  form.reset();
  document.getElementById("title").focus();
  await loadTasks();
});

filterButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    filterButtons.forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    currentFilter = btn.dataset.filter;
    render();
  });
});

// 初回ロード
loadTasks().catch((err) => {
  console.error(err);
  alert("タスクの読み込みに失敗しました");
});
