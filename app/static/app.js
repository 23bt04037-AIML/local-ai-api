"use strict";
const $ = (query) => document.querySelector(query);
const pageSize = 12;
let page = "notes", offset = 0, generation = 0;
let editId, pending, timer, searchTimer, answerId;

function element(tag, text, style) {
  const node = document.createElement(tag);
  if (style) node.className = style;
  if (text !== undefined) node.textContent = text;
  return node;
}

function icon(name) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  const use = document.createElementNS(ns, "use");
  use.setAttribute("href", "#" + name);
  svg.setAttribute("aria-hidden", "true");
  svg.append(use);
  return svg;
}

function message(node, text = "") {
  node.hidden = !text;
  node.textContent = text;
}

function notice(text) {
  clearTimeout(timer);
  message($("#notice"), text);
  timer = setTimeout(() => message($("#notice")), 2600);
}

async function api(path, method = "GET", data) {
  let response;
  try {
    const options = {method, cache: "no-store"};
    if (data) {
      options.headers = {"Content-Type": "application/json"};
      options.body = JSON.stringify(data);
    }
    response = await fetch(path, options);
  } catch {
    throw Error("Cannot reach the local API. Check the service and try again.");
  }
  if (response.status === 204) return;
  const body = await response.json();
  if (!response.ok) {
    const detail = body.detail;
    throw Error(Array.isArray(detail) ? detail[0].msg : detail || "Request failed.");
  }
  return body;
}

async function checkStatus() {
  const badge = $("#check");
  try {
    const data = await api("/ai/status");
    const online = data.status === "ready";
    badge.classList.toggle("online", online);
    $("#check span").textContent = online ? "Llama ready" : "Check Ollama";
    $("#model").textContent = data.model;
    message($("#modelwarn"), online ? "" : data.detail + " Then click Check Ollama.");
  } catch (error) {
    badge.classList.remove("online");
    $("#check span").textContent = "API offline";
    message($("#modelwarn"), error.message);
  }
}

function removeButton(row, kind) {
  const button = element("button", undefined, "icon");
  button.append(icon("bin"));
  button.setAttribute("aria-label", "Delete " + (row.title || row.question));
  button.onclick = () => {
    pending = {kind, id: row.id};
    $("#confirm-title").textContent = kind === "notes" ? "Delete this note?" : "Delete this answer?";
    message($("#confirm .warning"));
    $("#confirm").showModal();
  };
  return button;
}

function dateLabel(date) {
  return new Date(date).toLocaleString(undefined, {
    day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit"
  });
}

function noteCard(row) {
  const card = element("article", undefined, "card note");
  const mark = icon("note");
  mark.classList.add("symbol");
  const title = element("h3");
  const open = element("button", row.title);
  open.onclick = () => edit(row);
  title.append(open);
  const bottom = element("div", undefined, "card-bottom");
  bottom.append(element("span", dateLabel(row.updated_at), "meta"), removeButton(row, "notes"));
  card.append(mark, title, element("p", row.content), bottom);
  return card;
}

function answerCard(row) {
  const card = element("article", undefined, "card entry");
  const bottom = element("div", undefined, "actions");
  const meta = element("span", row.model + " · " + dateLabel(row.created_at), "meta");
  const save = element("button", "Save as note", "save-copy");
  save.prepend(icon("note"));
  save.onclick = () => edit({title: row.question.slice(0, 200), content: row.answer});
  bottom.append(meta, save, removeButton(row, "history"));
  card.append(element("h3", row.question), element("p", row.answer), bottom);
  return card;
}

function emptyState() {
  const empty = element("div", undefined, "empty");
  const book = element("img");
  book.src = "/static/book.svg";
  book.alt = "";
  const searching = Boolean($("#filter").value.trim());
  const notes = page === "notes";
  const heading = searching ? "No matches" : notes ? "A fresh notebook" : "Your history is empty";
  const text = searching ? "Try another search term." : notes ?
    "Write your first note or ask Llama a question and save the answer here." :
    "Once Llama answers a question, you’ll find it here.";
  const action = element("button", searching ? "Clear search" : notes ? "Write a note" : "Ask Llama");
  action.append(icon("arrow"));
  action.onclick = () => {
    if (searching) { $("#filter").value = ""; load(); }
    else if (notes) edit();
    else location.hash = "ask";
  };
  empty.append(book, element("h2", heading), element("p", text), action);
  return empty;
}

async function load(append = false) {
  if (page === "ask") return;
  const request = ++generation;
  const notes = page === "notes";
  const container = $("#items");
  const more = $("#more");
  more.hidden = true;
  message($("#error"));
  if (!append) {
    offset = 0;
    container.replaceChildren();
  }
  const params = new URLSearchParams({q: $("#filter").value.trim(), offset, limit: pageSize + 1});
  try {
    const rows = await api((notes ? "/notes?" : "/ai/history?") + params);
    if (request !== generation) return;
    const visible = rows.slice(0, pageSize);
    visible.forEach(row => container.append(notes ? noteCard(row) : answerCard(row)));
    offset += visible.length;
    if (!offset) container.append(emptyState());
    more.hidden = rows.length <= pageSize;
  } catch (error) {
    if (request === generation) {
      message($("#error"), error.message);
      more.hidden = !append;
    }
  }
}

function navigate() {
  ++generation;
  clearTimeout(searchTimer);
  page = ["notes", "ask", "history"].includes(location.hash.slice(1)) ? location.hash.slice(1) : "notes";
  document.querySelectorAll("nav a").forEach(a => {
    if (a.hash === "#" + page) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  message($("#error"));
  $("#collection").hidden = page === "ask";
  $("#ask").hidden = page !== "ask";
  $("#filter").value = "";
  $("#filter").placeholder = page === "notes" ? "Search notes" : "Search history";
  $("#heading").textContent = page === "notes" ? "My notes" : "Q&A history";
  $("#items").classList.toggle("list", page === "history");
  $("#new").hidden = page !== "notes";
  checkStatus();
  load();
}

function edit(row = {}) {
  editId = row.id;
  $("#editor-title").textContent = editId ? "Edit note" : "New note";
  $("#title").value = row.title || "";
  $("#content").value = row.content || "";
  message($("#editor .warning"));
  $("#editor").showModal();
}

$("#edit-form").onsubmit = async event => {
  event.preventDefault();
  const title = $("#title").value.trim(), content = $("#content").value.trim();
  const warning = $("#editor .warning");
  if (!title || !content) return message(warning, "Enter both a title and some content.");
  if (content.length > 20000) return message(warning, "Shorten the note to 20,000 characters.");
  $("#save").disabled = true;
  try {
    await api(editId ? "/notes/" + editId : "/notes", editId ? "PUT" : "POST", {title, content});
    $("#editor").close();
    notice(editId ? "Note updated" : "Note saved");
    if (page === "notes") { $("#filter").value = ""; load(); }
  } catch (error) {
    message(warning, error.message);
  } finally { $("#save").disabled = false; }
};

$("#remove").onclick = async () => {
  $("#remove").disabled = true;
  const {kind, id} = pending;
  try {
    await api((kind === "notes" ? "/notes/" : "/ai/history/") + id, "DELETE");
    $("#confirm").close();
    if (kind === "history" && id === answerId) {
      $("#answer").replaceChildren();
      $("#ideas").hidden = false;
    }
    notice(kind === "notes" ? "Note deleted" : "Answer deleted");
    load();
  } catch (error) {
    message($("#confirm .warning"), error.message);
  } finally { $("#remove").disabled = false; }
};

$("#prompt").onsubmit = async event => {
  event.preventDefault();
  const question = $("#question").value.trim();
  if (!question || $("#send").disabled) return $("#question").focus();
  $("#question").disabled = $("#send").disabled = true;
  $("#ideas").hidden = true;
  message($("#error"));
  $("#answer").replaceChildren(element("p", "Llama is thinking… The first answer may take a minute."));
  try {
    const row = await api("/ai/ask", "POST", {question});
    answerId = row.id;
    $("#answer").replaceChildren(answerCard(row));
    $("#question").value = "";
    if (page === "history") load();
    if (page !== "ask") notice("Answer saved in History");
  } catch (error) {
    $("#answer").replaceChildren(element("p", error.message, "warning"));
    $("#ideas").hidden = false;
  } finally {
    $("#question").disabled = $("#send").disabled = false;
    checkStatus();
  }
};

document.querySelectorAll("[data-close]").forEach(button => {
  button.onclick = () => button.closest("dialog").close();
});
document.querySelectorAll("#ideas button").forEach(button => {
  button.onclick = () => {
    $("#question").value = button.textContent;
    $("#question").focus();
  };
});
$("#question").onkeydown = event => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") $("#prompt").requestSubmit();
};
$("#new").onclick = () => edit();
$("#more").onclick = () => load(true);
$("#check").onclick = checkStatus;
$("#filter").oninput = () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => load(), 200);
};
window.addEventListener("hashchange", navigate);
navigate();
