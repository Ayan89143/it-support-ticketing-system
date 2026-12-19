"use strict";
const $ = selector => document.querySelector(selector);
const modal = $("dialog");
let tickets, options, current, toastTimer;
let view = "All tickets", statusFilter = "Total tickets", page = 0;
const perPage = 7;
const paths = {
  plus: "M12 5v14M5 12h14", close: "M6 6l12 12M6 18L18 6",
  search: "M17 17l5 5M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0",
  left: "M15 6l-6 6 6 6", right: "M9 6l6 6-6 6",
  ticket: "M2 5h20v5a2 2 0 0 0 0 4v5H2v-5a2 2 0 0 0 0-4zM15 5v2m0 4v2m0 4v2",
  person: "M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-2a8 6 0 0 1 16 0v2",
  inbox: "M3 13l3-9h12l3 9v7H3zM3 13h5l2 3h4l2-3h5",
  urgent: "M12 3l10 17H2zM12 9v4m0 3v.4",
  Access: "M13 12a6 6 0 1 0-3-3L2 17v5h5v-3h3v-3zM16 7h.1",
  Hardware: "M3 4h18v13H3zM12 17v4m-4 0h8",
  Network: "M2 8q10-9 20 0M5 12q7-6 14 0m-11 4q4-3 8 0M12 20h.1",
  Software: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  Other: "M4 12h.1M12 12h.1M20 12h.1",
  clock: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2",
  done: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M7 12l3 3 7-7",
  p0: "M5 12l7-7 7 7M5 19l7-7 7 7", p1: "M5 15l7-7 7 7",
  p2: "M5 10h14M5 15h14", p3: "M5 9l7 7 7-7"
};
function icon(key) {
  return `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[key]}"/></svg>`;
}
document.querySelectorAll("[data-icon]").forEach(el => el.innerHTML = icon(el.dataset.icon));

// Escape free text before inserting it into HTML. Other labels come from fixed choices.
function escapeText(value) {
  const span = document.createElement("span");
  span.textContent = value;
  return span.innerHTML;
}
function age(seconds) {
  const minutes = Math.max(0, Math.floor(Date.now()/60000 - seconds/60));
  if (!minutes) return "Just now";
  if (minutes < 60) return minutes + "m ago";
  if (minutes < 1440) return Math.floor(minutes/60) + "h ago";
  return Math.floor(minutes/1440) + "d ago";
}
const ref = t => "#" + String(t.id).padStart(4, "0");
const stamp = seconds => new Date(seconds * 1000).toLocaleString("en-GB");
async function request(path, body) {
  const response = await fetch("/api/tickets" + path, body ? {
    method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)
  } : {});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}
function choices(list, selected) {
  return list.map(item => `<option ${item === selected ? "selected" : ""}>${item}</option>`).join("");
}
function inView(t, name) {
  if (name === "All tickets") return true;
  if (name === "My tickets") return t.agent === options.agent[1];
  if (name === "Unassigned") return t.agent === name;
  if (name === "Urgent") return t.priority === name && t.status !== "Resolved";
  return t.category === name;
}
function navigation() {
  const names = ["All tickets", "My tickets", "Unassigned", "Urgent"];
  const icons = ["ticket","person","inbox","urgent"];
  function link(name, symbol, count="") {
    return `<button data-view="${name}" aria-pressed="${view===name}">${icon(symbol)}${name}<b>${count}</b></button>`;
  }
  $("#views").innerHTML = names.map((name,i) =>
    link(name,icons[i],tickets.filter(t => inView(t,name)).length)).join("");
  $("#categories").innerHTML = options.category.map(name => link(name,name)).join("");
  $("#title").textContent = view;
}
function ticketRow(t) {
  const priority = options.priority.indexOf(t.priority);
  const status = options.status.indexOf(t.status)+1;
  const agent = options.agent.indexOf(t.agent);
  const avatar = agent ? t.agent.split(" ").map(n => n[0]).join("") : icon("person");
  return `<tr data-id="${t.id}">
    <td><button class="subject">${escapeText(t.subject)}</button>
    <small>${ref(t)} · ${escapeText(t.requester)} · ${t.category}</small></td>
    <td><span class="priority"><span class="u${priority}">${icon("p"+priority)}</span>${t.priority}</span></td>
    <td><span class="badge s${status}">${t.status}</span></td>
    <td><span class="assigned"><span class="avatar a${agent}">${avatar}</span>${t.agent}</span></td>
    <td title="${stamp(t.updated)}">${age(t.updated)}</td></tr>`;
}
function render() {
  const pool = tickets.filter(t => inView(t,view));
  const statuses = ["Total tickets", ...options.status];
  $("#stats").innerHTML = statuses.map((name,i) => {
    const count = i ? pool.filter(t => t.status===name).length : pool.length;
    return `<button data-status="${name}" aria-pressed="${name===statusFilter}">
      <span>${name}<strong>${count}</strong></span>
      <span class="tile s${i}">${icon(["ticket","inbox","clock","done"][i])}</span></button>`;
  }).join("");
  const term = $("#query").value.toLowerCase().trim();
  const level = $("#priority").value;
  const matches = pool.filter(t =>
    (statusFilter===statuses[0] || t.status===statusFilter) &&
    (level==="All priorities" || t.priority===level) &&
    [ref(t), "#"+t.id, t.subject,t.description,t.requester,t.agent,t.category]
      .some(value => value.toLowerCase().includes(term)));
  if ($("#sort").selectedIndex===1) matches.reverse();
  if ($("#sort").selectedIndex===2)
    matches.sort((a,b) => options.priority.indexOf(a.priority)-options.priority.indexOf(b.priority));
  const start = page*perPage;
  const shown = matches.slice(start,start+perPage);
  $("#rows").innerHTML = shown.map(ticketRow).join("");
  $("#empty").hidden = Boolean(matches.length);
  $("#total").textContent = matches.length ? `${start+1}–${start+shown.length} of ${matches.length} tickets` : "0 tickets";
  $("#prev").disabled = page===0;
  $("#next").disabled = start+perPage >= matches.length;
}
function reset(nextView) {
  view = nextView;
  statusFilter = "Total tickets";
  $("#query").value = "";
  $("#priority").selectedIndex = $("#sort").selectedIndex = page = 0;
  navigation();
  render();
}
function select(label,key,value) {
  return `<label>${label}<select name="${key}">${choices(options[key],value)}</select></label>`;
}
async function openForm(ticket) {
  current = ticket;
  $("#error").textContent = $("#log").textContent = "";
  $("#dialog-title").textContent = ticket ? "Ticket " + ref(ticket) : "New ticket";
  $("#save").textContent = ticket ? "Save changes" : "Create ticket";
  const assign = select("Assigned to","agent",ticket?.agent);
  const priority = select("Priority","priority",ticket?.priority || "Medium");
  if (!ticket) {
    $("#fields").innerHTML = `<p>Demo workspace · Use fictional information only.</p>
      <label>Subject<input name="subject" required maxlength="100" placeholder="e.g. Laptop won't charge"></label>
      <label>Requested by<input name="requester" required maxlength="60" placeholder="Name"></label>
      <div class="pair">${select("Category","category","Hardware")}${priority}</div>
      ${assign}<label>Description<textarea name="description" required maxlength="2000" rows="4" placeholder="What happened? Who is affected?"></textarea></label>`;
  } else {
    $("#fields").innerHTML = `<h3>${escapeText(ticket.subject)}</h3>
      <p>${escapeText(ticket.requester)} · ${ticket.category}</p><p>${escapeText(ticket.description)}</p>
      <div class="pair">${select("Status","status",ticket.status)}${priority}</div>
      ${assign}<label>Work note<textarea name="note" rows="3" maxlength="1500" placeholder="Record troubleshooting steps or a fix"></textarea></label>`;
  }
  modal.showModal();
  modal.scrollTop = 0;
  $("#fields input, #fields select").focus();
  if (ticket) {
    try {
      const events = await request("/"+ticket.id+"/history");
      if (ticket === current) $("#log").innerHTML = "<h3>Activity</h3>" + events.map(e =>
        `<div class="history"><time>${stamp(e.at)}</time>${escapeText(e.action)}<p>${escapeText(e.note)}</p></div>`).join("");
    } catch { $("#log").textContent = "Could not load activity."; }
  }
}
async function load() {
  const result = await request("");
  tickets = result.tickets;
  options = result.options;
  $("#priority").innerHTML = choices(["All priorities", ...options.priority]);
  $("#new").disabled = false;
  reset("All tickets");
}
$("form").onsubmit = async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  const editing = current;
  if (editing) data.version = editing.version;
  $("#save").disabled = true;
  try {
    const result = await request(editing ? "/"+editing.id : "",data);
    modal.close();
    const label = editing ? ref(editing)+" updated" : ref(result)+" created";
    $("#toast").textContent = "Ticket "+label;
    $("#toast").hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => $("#toast").hidden = true, 3000);
    await load().catch(() => $("#problem").textContent = "Saved. Refresh to see changes.");
  } catch (error) { $("#error").textContent = error.message; }
  finally { $("#save").disabled = false; }
};
document.querySelectorAll(".dismiss").forEach(b => b.onclick = () => modal.close());
$("#new").onclick = () => openForm(null);
$("#rows").onclick = e => {
  const row = e.target.closest("tr");
  if (row) openForm(tickets.find(t => t.id === Number(row.dataset.id)));
};
$("nav").onclick = e => {
  const button = e.target.closest("button");
  if (button) reset(button.dataset.view);
};
$("#stats").onclick = e => {
  const button = e.target.closest("button");
  if (button) {statusFilter = button.dataset.status; page = 0; render();}
};
$("#query").oninput = $("#priority").onchange = $("#sort").onchange = () => {
  if (tickets) {page = 0; render();}
};
$("#clear").onclick = () => reset("All tickets");
$("#prev").onclick = () => {page--; render();};
$("#next").onclick = () => {page++; render();};
$("#prev").disabled = $("#next").disabled = true;
load().catch(() => $("#problem").textContent = "Couldn't load tickets. Check that app.py is running and refresh.");
