
let state = { projects: [], tasks: [], members: [], stats: {} };
let modalMode = null;
let editingId = null;

const $ = (id) => document.getElementById(id);

const esc = (value = "") =>
  String(value).replace(/[&<>"']/g, c => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  }[c]));

const initials = name =>
  (name || "?").split(" ").map(x => x[0]).slice(0, 2).join("").toUpperCase();

const pct = p =>
  p.total_tasks ? Math.round((p.completed_tasks || 0) / p.total_tasks * 100) : 0;

const fmtDate = d =>
  d ? new Date(d + "T00:00:00").toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric"
  }) : "No deadline";

const statusClass = s => "status-" + s.replaceAll(" ", "-");


// API FUNCTION
async function api(url, options = {}) {
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content || "";

  const res = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": csrf,
      ...(options.headers || {})
    },
    ...options
  });

  const data = await res.json();

  if (!res.ok) {
    throw new Error(data.error || "Something went wrong.");
  }

  return data;
}


// LOAD DASHBOARD DATA
async function loadData() {
  try {
    state = await api("/api/overview");
    renderAll();
  } catch (err) {
    toast(err.message);
  }
}


// RENDER ALL SECTIONS
function renderAll() {
  $("stat-projects").textContent = state.stats.projects;
  $("stat-active").textContent = state.stats.active_projects;
  $("stat-tasks").textContent = state.stats.tasks;
  $("stat-completed").textContent = state.stats.completed;
  $("stat-progress").textContent = state.stats.progress + "%";
  $("stat-overdue").textContent = state.stats.overdue;

  $("donut-value").textContent = state.stats.progress + "%";

  const total = state.stats.tasks || 1;
  const done = state.tasks.filter(t => t.status === "Done").length;
  const doing = state.tasks.filter(t => t.status === "In Progress").length;
  const todo = state.tasks.filter(t => t.status === "To Do").length;

  $("donut").style.background =
    `conic-gradient(var(--purple) ${done / total * 360}deg, #efb45f ${done / total * 360}deg ${(done + doing) / total * 360}deg, #e9e9f1 ${(done + doing) / total * 360}deg 360deg)`;

  $("legend-todo").textContent = todo;
  $("legend-doing").textContent = doing;
  $("legend-done").textContent = done;

  renderDashboardProjects();
  renderRecentTasks();
  renderProjects();
  renderTasks();
  renderTeam();
  updateProjectFilter();
}


// DASHBOARD PROJECTS
function renderDashboardProjects() {
  const target = $("dashboard-projects");

  if (!state.projects.length) {
    target.innerHTML = '<div class="empty">No projects yet. Create your first project.</div>';
    return;
  }

  target.innerHTML = state.projects.slice(0, 4).map(p => `
    <div>
      <div class="project-row-top">
        <span class="project-name">${esc(p.name)}</span>
        <span class="project-meta">${pct(p)}% · ${p.completed_tasks || 0}/${p.total_tasks} tasks</span>
      </div>
      <div class="progress-track">
        <div class="progress-fill" style="width:${pct(p)}%"></div>
      </div>
    </div>
  `).join("");
}


// RECENT TASKS
function renderRecentTasks() {
  const rows = state.tasks.slice(0, 5);

  $("recent-tasks").innerHTML = rows.length
    ? rows.map(t => `
      <tr>
        <td>${esc(t.title)}</td>
        <td>${esc(t.project_name)}</td>
        <td>${esc(t.assignee_name || "Unassigned")}</td>
        <td><span class="priority priority-${esc(t.priority)}">${esc(t.priority)}</span></td>
        <td>${fmtDate(t.deadline)}</td>
        <td><span class="status ${statusClass(t.status)}">${esc(t.status)}</span></td>
      </tr>
    `).join("")
    : '<tr><td colspan="6" class="empty">No tasks created yet.</td></tr>';
}


// PROJECTS
function renderProjects() {
  const query = ($("project-search")?.value || "").toLowerCase();
  const filter = $("project-filter")?.value || "All";

  const items = state.projects.filter(p =>
    (p.name + " " + p.description).toLowerCase().includes(query) &&
    (filter === "All" || p.status === filter)
  );

  $("all-projects").innerHTML = items.length
    ? items.map(p => `
      <article class="project-card">
        <div class="project-card-top">
          <div class="project-symbol">▣</div>
          <span class="status ${p.status === "Active" ? "status-In-Progress" : "status-Done"}">${esc(p.status)}</span>
        </div>

        <h3>${esc(p.name)}</h3>
        <p>${esc(p.description || "No description provided.")}</p>

        <div class="project-row-top">
          <span class="project-meta">Progress</span>
          <b class="project-meta">${pct(p)}%</b>
        </div>

        <div class="progress-track">
          <div class="progress-fill" style="width:${pct(p)}%"></div>
        </div>

        <div class="card-bottom">
          <span>☷ ${p.completed_tasks || 0}/${p.total_tasks} tasks</span>
          <span>◷ ${fmtDate(p.deadline)}</span>
        </div>

        <div class="card-actions">
          <button class="mini-btn" onclick="openProjectModal(${p.id})">Edit</button>
          <button class="mini-btn" onclick="removeProject(${p.id})">Delete</button>
        </div>
      </article>
    `).join("")
    : '<div class="empty">No matching projects found.</div>';
}


// TASKS
function renderTasks() {
  const q = ($("task-search")?.value || "").toLowerCase();
  const pf = $("task-project-filter")?.value || "All";
  const sf = $("task-status-filter")?.value || "All";

  const tasks = state.tasks.filter(t =>
    (t.title + " " + t.project_name).toLowerCase().includes(q) &&
    (pf === "All" || String(t.project_id) === pf) &&
    (sf === "All" || t.status === sf)
  );

  const columns = ["To Do", "In Progress", "Done"];

  $("kanban").innerHTML = columns.map(status => {
    const group = tasks.filter(t => t.status === status);

    const color = status === "To Do"
      ? "#b7b8c6"
      : status === "In Progress"
        ? "#efb45f"
        : "#6c5ce7";

    return `
      <section class="kanban-column">
        <div class="kanban-head">
          <span style="color:${color}">●</span>
          ${status}
          <span class="count">${group.length}</span>
        </div>

        <div class="kanban-cards">
          ${group.map(t => `
            <article class="task-card">
              <h4>${esc(t.title)}</h4>
              <p>${esc(t.project_name)}</p>

              <div class="task-card-bottom">
                <span class="priority priority-${esc(t.priority)}">${esc(t.priority)}</span>
                <small>◷ ${fmtDate(t.deadline)}</small>
              </div>

              <div class="task-card-bottom" style="margin-top:9px">
                <small>Assigned: ${esc(t.assignee_name || "Unassigned")}</small>
              </div>

              <div class="task-controls">
                <select aria-label="Update task status" onchange="changeTaskStatus(${t.id},this.value)">
                  <option ${status === "To Do" ? "selected" : ""}>To Do</option>
                  <option ${status === "In Progress" ? "selected" : ""}>In Progress</option>
                  <option ${status === "Done" ? "selected" : ""}>Done</option>
                </select>

                <button class="mini-btn" onclick="openTaskModal(${t.id})">Edit</button>
                <button class="mini-btn" onclick="removeTask(${t.id})">×</button>
              </div>
            </article>
          `).join("")}

          ${group.length ? "" : '<div class="empty">No tasks here</div>'}
        </div>
      </section>
    `;
  }).join("");
}


// TEAM
function renderTeam() {
  $("team-grid").innerHTML = state.members.length
    ? state.members.map((m, i) => {
      const assigned = state.tasks.filter(t => t.assignee_id === m.id).length;
      const colors = ["#eeebff", "#e7f5ff", "#fff0e8", "#e8f7ef"];

      return `
        <article class="member-card">
          <div class="member-avatar" style="background:${colors[i % 4]}">
            ${esc(initials(m.name))}
          </div>

          <h3>${esc(m.name)}</h3>
          <p>${esc(m.role)}</p>

          <div class="member-stats">
            <b>${assigned}</b> assigned tasks · ${esc(m.email || "No email")}
          </div>

          <div class="card-actions" style="justify-content:center">
            <button class="mini-btn" onclick="removeMember(${m.id})">Remove member</button>
          </div>
        </article>
      `;
    }).join("")
    : '<div class="empty">No team members yet.</div>';
}


// UPDATE PROJECT FILTER
function updateProjectFilter() {
  const select = $("task-project-filter");
  const current = select.value;

  select.innerHTML =
    '<option value="All">All projects</option>' +
    state.projects.map(p =>
      `<option value="${p.id}">${esc(p.name)}</option>`
    ).join("");

  select.value = [...select.options].some(o => o.value === current)
    ? current
    : "All";
}


// SWITCH BETWEEN PAGES
// FIXED: Uses the actual logged-in user's name instead of hardcoded Alex.
function switchView(name) {
  document.querySelectorAll(".view").forEach(v =>
    v.classList.toggle("active", v.id === name + "-view")
  );

  document.querySelectorAll(".nav-item").forEach(b =>
    b.classList.toggle("active", b.dataset.view === name)
  );

  const userName =
    $("page-title").dataset.userName || "Team Member";

  const labels = {
    dashboard: [
      "Overview",
      `Good morning, ${userName}`,
      "Here's what's happening with your projects today."
    ],

    projects: [
      "Projects",
      "Your projects",
      "Manage every project in one place."
    ],

    tasks: [
      "Tasks",
      "Task board",
      "Track tasks, owners and deadlines."
    ],

    team: [
      "Team",
      "Your team",
      "Manage the people behind your projects."
    ]
  };

  $("crumb").textContent = labels[name][0];
  $("page-title").textContent = labels[name][1];
  $("page-subtitle").textContent = labels[name][2];
}


// TOAST MESSAGE
function toast(message) {
  const t = $("toast");
  t.textContent = message;
  t.classList.add("show");

  setTimeout(() => t.classList.remove("show"), 2500);
}


// MODAL
function openModal(title, fields, mode, id = null) {
  modalMode = mode;
  editingId = id;

  $("modal-title").textContent = title;
  $("modal-fields").innerHTML = fields;
  $("form-error").textContent = "";

  $("modal-backdrop").classList.add("open");
}

function closeModal() {
  $("modal-backdrop").classList.remove("open");
  $("modal-form").onsubmit = null;
}


// FORM FIELD
function field(label, name, value = "", type = "text", required = false, placeholder = "") {
  return `
    <div class="field">
      <label for="${name}">${label}${required ? " *" : ""}</label>
      <input
        id="${name}"
        name="${name}"
        type="${type}"
        value="${esc(value)}"
        placeholder="${placeholder}"
        ${required ? "required" : ""}
      >
    </div>
  `;
}


// SELECT FIELD
function selectField(label, name, options, selected) {
  return `
    <div class="field">
      <label for="${name}">${label}</label>
      <select id="${name}" name="${name}">
        ${options.map(o => `
          <option value="${esc(o.value)}" ${String(o.value) === String(selected) ? "selected" : ""}>
            ${esc(o.label)}
          </option>
        `).join("")}
      </select>
    </div>
  `;
}


// PROJECT FORM
function projectFields(p = {}) {
  return field("Project name", "name", p.name || "", "text", true, "e.g. Website redesign") +

    `<div class="field">
      <label for="description">Description</label>
      <textarea id="description" name="description" placeholder="What is this project about?">${esc(p.description || "")}</textarea>
    </div>` +

    `<div class="field-row">
      ${field("Deadline", "deadline", p.deadline || "", "date")}
      ${selectField(
        "Status",
        "status",
        ["Active", "On Hold", "Completed"].map(x => ({ value: x, label: x })),
        p.status || "Active"
      )}
    </div>`;
}


// OPEN PROJECT MODAL
function openProjectModal(id = null) {
  const p = state.projects.find(x => x.id === id) || {};

  openModal(
    id ? "Edit project" : "Create project",
    projectFields(p),
    "project",
    id
  );

  $("modal-form").onsubmit = async e => {
    e.preventDefault();

    const data = Object.fromEntries(new FormData(e.target).entries());

    try {
      await api(id ? `/api/projects/${id}` : "/api/projects", {
        method: id ? "PUT" : "POST",
        body: JSON.stringify(data)
      });

      closeModal();
      await loadData();
      toast(id ? "Project updated" : "Project created");

    } catch (err) {
      $("form-error").textContent = err.message;
    }
  };
}


// TASK FORM
function taskFields(t = {}) {
  const projects = state.projects.map(p => ({
    value: p.id,
    label: p.name
  }));

  const members = [
    { value: "", label: "Unassigned" },
    ...state.members.map(m => ({
      value: m.id,
      label: m.name
    }))
  ];

  return field("Task title", "title", t.title || "", "text", true, "e.g. Build login page") +

    `<div class="field">
      <label for="description">Description</label>
      <textarea id="description" name="description">${esc(t.description || "")}</textarea>
    </div>` +

    selectField("Project", "project_id", projects, t.project_id || state.projects[0]?.id) +

    `<div class="field-row">
      ${selectField("Assign to", "assignee_id", members, t.assignee_id || "")}
      ${selectField(
        "Priority",
        "priority",
        ["Low", "Medium", "High"].map(x => ({ value: x, label: x })),
        t.priority || "Medium"
      )}
    </div>` +

    `<div class="field-row">
      ${selectField(
        "Status",
        "status",
        ["To Do", "In Progress", "Done"].map(x => ({ value: x, label: x })),
        t.status || "To Do"
      )}
      ${field("Deadline", "deadline", t.deadline || "", "date")}
    </div>`;
}


// OPEN TASK MODAL
function openTaskModal(id = null) {
  if (!state.projects.length) {
    toast("Create a project before adding tasks.");
    return;
  }

  const t = state.tasks.find(x => x.id === id) || {};

  openModal(
    id ? "Edit task" : "Add task",
    taskFields(t),
    "task",
    id
  );

  $("modal-form").onsubmit = async e => {
    e.preventDefault();

    const data = Object.fromEntries(new FormData(e.target).entries());

    data.project_id = Number(data.project_id);
    data.assignee_id = data.assignee_id ? Number(data.assignee_id) : null;

    try {
      await api(id ? `/api/tasks/${id}` : "/api/tasks", {
        method: id ? "PUT" : "POST",
        body: JSON.stringify(data)
      });

      closeModal();
      await loadData();
      toast(id ? "Task updated" : "Task created");

    } catch (err) {
      $("form-error").textContent = err.message;
    }
  };
}


// ADD TEAM MEMBER
function openMemberModal() {
  openModal(
    "Add team member",
    field("Full name", "name", "", "text", true, "e.g. Casey Smith") +
    field("Role", "role", "Team Member", "text", false, "e.g. Developer") +
    field("Email", "email", "", "email", false, "name@example.com"),
    "member"
  );

  $("modal-form").onsubmit = async e => {
    e.preventDefault();

    const data = Object.fromEntries(new FormData(e.target).entries());

    try {
      await api("/api/members", {
        method: "POST",
        body: JSON.stringify(data)
      });

      closeModal();
      await loadData();
      toast("Team member added");

    } catch (err) {
      $("form-error").textContent = err.message;
    }
  };
}


// DELETE PROJECT
async function removeProject(id) {
  if (!confirm("Delete this project and all its tasks?")) return;

  try {
    await api(`/api/projects/${id}`, { method: "DELETE" });
    await loadData();
    toast("Project deleted");
  } catch (e) {
    toast(e.message);
  }
}


// DELETE TASK
async function removeTask(id) {
  if (!confirm("Delete this task?")) return;

  try {
    await api(`/api/tasks/${id}`, { method: "DELETE" });
    await loadData();
    toast("Task deleted");
  } catch (e) {
    toast(e.message);
  }
}


// DELETE TEAM MEMBER
async function removeMember(id) {
  if (!confirm("Remove this member? Their tasks will become unassigned.")) return;

  try {
    await api(`/api/members/${id}`, { method: "DELETE" });
    await loadData();
    toast("Member removed");
  } catch (e) {
    toast(e.message);
  }
}


// CHANGE TASK STATUS
async function changeTaskStatus(id, status) {
  try {
    await api(`/api/tasks/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status })
    });

    await loadData();
    toast("Task status updated");

  } catch (e) {
    toast(e.message);
  }
}


// NAVIGATION EVENTS
document.querySelectorAll(".nav-item").forEach(b =>
  b.addEventListener("click", () => switchView(b.dataset.view))
);

document.querySelectorAll("[data-go]").forEach(b =>
  b.addEventListener("click", () => switchView(b.dataset.go))
);


// BUTTON EVENTS
$("quick-add").addEventListener("click", () => openProjectModal());
$("add-project").addEventListener("click", () => openProjectModal());
$("add-task").addEventListener("click", () => openTaskModal());
$("add-member").addEventListener("click", openMemberModal);

$("modal-close").addEventListener("click", closeModal);
$("cancel-modal").addEventListener("click", closeModal);

$("modal-backdrop").addEventListener("click", e => {
  if (e.target === $("modal-backdrop")) closeModal();
});


// SEARCH AND FILTER EVENTS
$("project-search").addEventListener("input", renderProjects);
$("project-filter").addEventListener("change", renderProjects);

$("task-search").addEventListener("input", renderTasks);
$("task-project-filter").addEventListener("change", renderTasks);
$("task-status-filter").addEventListener("change", renderTasks);


// DATE
$("today").textContent = new Date().toLocaleDateString(undefined, {
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric"
});


// INITIAL LOAD
loadData();


// LOGOUT
const logoutButton = $("logout-btn");

if (logoutButton) {
  logoutButton.addEventListener("click", async () => {
    try {
      await api("/auth/logout", { method: "POST" });
      window.location.href = "/login";
    } catch (err) {
      toast(err.message);
    }
  });
}
function exportTasksToCSV() {

    const tasks = document.querySelectorAll(
        "[data-task-row]"
    );

    if (tasks.length === 0) {
        alert("No tasks available to export!");
        return;
    }

    let csv = "Task Name,Status,Priority,Due Date\n";

    tasks.forEach(task => {

        const title = task.querySelector(
            "[data-task-title]"
        )?.textContent.trim() || "";

        const status = task.querySelector(
            "[data-task-status]"
        )?.textContent.trim() || "";

        const priority = task.querySelector(
            "[data-task-priority]"
        )?.textContent.trim() || "";

        const dueDate = task.querySelector(
            "[data-task-due]"
        )?.textContent.trim() || "";

        // Escape commas, quotes and newlines
        const values = [title, status, priority, dueDate];

        const row = values.map(value =>
            '"' + value.replace(/"/g, '""') + '"'
        ).join(",");

        csv += row + "\n";
    });

    // Create downloadable CSV file
    const blob = new Blob([csv], {
        type: "text/csv;charset=utf-8;"
    });

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");
    link.href = url;
    link.download = "projectflow_tasks.csv";

    document.body.appendChild(link);
    link.click();

    document.body.removeChild(link);
    URL.revokeObjectURL(url);

    alert("Tasks exported successfully!");
}

// Connect button to JavaScript function
document.addEventListener("DOMContentLoaded", function() {

    const exportButton = document.getElementById(
        "exportTasksBtn"
    );

    if (exportButton) {
        exportButton.addEventListener(
            "click",
            exportTasksToCSV
        );
    }

});
