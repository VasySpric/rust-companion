import { calculator } from "./calculator.js";
import { apiRequest } from "./api.js";
import { t } from "./i18n.js";

const el = id => document.getElementById(id);
const page = el("lists-page");
const picker = el("list-picker");
const destination = el("destination");
const inlineName = el("inline-name");
const menu = el("list-menu");
const body = el("list-body");
const status = el("list-message");
const feedback = el("add-message");

let lists = [];
let selected = null;
let activeItem = null;
let preferredId = null;
const pending = new Map();

function text(tag, value) {
    const element = document.createElement(tag);
    element.textContent = value;
    return element;
}

function button(label, handler, style = "button-secondary") {
    const element = text("button", t(label));
    element.dataset.i18n = label;
    element.className = "button " + style;
    element.type = handler ? "button" : "submit";
    if (handler) element.addEventListener("click", handler);
    return element;
}

function message(target, key = "", kind = "", params = {}) {
    target.dataset.kind = kind;
    target.dataset.key = key;
    target.dataset.params = JSON.stringify(params);
    target.textContent = key ? t(key, params) : "";
}

function lock(area, value) {
    area.querySelectorAll("input, button, select").forEach(control => {
        control.disabled = value;
    });
}

function cancel(area) {
    pending.get(area)?.abort();
    pending.delete(area);
    lock(area, false);
}

async function run(area, task) {
    if (pending.has(area)) return;
    const controller = new AbortController();
    const target = area === page ? status : feedback;
    pending.set(area, controller);
    lock(area, true);
    message(target, "lists.loading");

    async function send(path, method = "GET", data = null) {
        const result = await apiRequest(path, {
            method, body: data, signal: controller.signal,
        });
        controller.signal.throwIfAborted();
        return result;
    }

    try {
        await task(send);
        if (target.dataset.key === "lists.loading") message(target);
    } catch (error) {
        if (controller.signal.aborted || error.status === 401) return;
        const key = ({
            404: "lists.missing",
            409: "lists.duplicate",
            422: "lists.invalid",
            429: "errors.rateLimit",
            503: "errors.unavailable",
        })[error.status] ?? (error.status ? "errors.unknown" : "errors.network");
        message(target, key, "error", { seconds: error.retryAfter ?? 60 });
    } finally {
        if (pending.get(area) === controller) {
            pending.delete(area);
            lock(area, false);
        }
    }
}

export function updateTitle() {
    document.title = t(page.hidden ? "navigation.items" : "navigation.lists");
}

function switchTab(showLists) {
    page.hidden = !showLists;
    el("catalog-page").hidden = showLists;
    el("tab-items").setAttribute("aria-current", showLists ? "false" : "page");
    el("tab-lists").setAttribute("aria-current", showLists ? "page" : "false");
    updateTitle();
}

export function activateItems() {
    el("tabs").hidden = false;
    switchTab(false);
}

export function resetLists() {
    cancel(page);
    setPickerItem(null);
    el("tabs").hidden = true;
    page.hidden = true;
    selected = preferredId = null;
    lists = [];
    el("new-name").value = "";
    el("list-count").textContent = "";
    menu.replaceChildren();
    body.replaceChildren();
    message(status);
}

function drawMenu() {
    menu.replaceChildren();
    el("list-count").textContent = lists.length;
    for (const list of lists) {
        const tab = text("button", list.name);
        tab.type = "button";
        tab.setAttribute("aria-current", String(selected?.id === list.id));
        tab.addEventListener("click", () => run(page, send => selectList(send, list.id)));
        menu.append(tab);
    }
}

async function selectList(send, id) {
    selected = id ? await send("/lists/" + id) : null;
    preferredId = selected?.id ?? null;
    drawMenu();
    drawList();
}

async function loadLists(send) {
    lists = await send("/lists");
    const match = lists.find(list => list.id === preferredId);
    drawMenu();
    await selectList(send, match?.id ?? lists[0]?.id);
}

function nameForm(list) {
    const form = document.createElement("form");
    form.className = "list-form";
    const input = document.createElement("input");
    input.className = "input";
    input.value = list.name;
    input.required = true;
    input.maxLength = 150;
    input.dataset.i18nAria = "lists.title";
    input.setAttribute("aria-label", t("lists.title"));
    form.append(input, button("lists.save", null, "button-primary"),
        button("lists.cancel", drawList));
    form.onsubmit = event => {
        event.preventDefault();
        const name = input.value.trim();
        if (!name) return message(status, "lists.invalid", "error");
        run(page, async send => {
            const updated = await send("/lists/" + list.id, "PATCH", { name });
            list.name = updated.name;
            lists.find(row => row.id === list.id).name = updated.name;
            drawMenu();
            drawList();
            message(status, "lists.saved", "success");
        });
    };
    return form;
}

function entry(list, item) {
    const row = document.createElement("div");
    row.className = "entry";
    if (item.icon_url?.startsWith("https://")) {
        const img = new Image();
        img.alt = "";
        img.loading = "lazy";
        img.referrerPolicy = "no-referrer";
        img.onerror = () => img.remove();
        img.src = item.icon_url;
        row.append(img);
    }
    row.append(text("strong", item.display_name));
    const path = "/lists/" + list.id + "/items/" + item.item_id;
    const form = document.createElement("form");
    form.className = "list-form";
    const input = el("add-qty").cloneNode();
    input.removeAttribute("id");
    input.disabled = false;
    input.value = item.quantity;

    form.onsubmit = event => {
        event.preventDefault();
        const quantity = input.valueAsNumber;
        run(page, async send => {
            const updated = await send(path, "PATCH", { quantity });
            item.quantity = updated.quantity;
            drawList();
            input.value = item.quantity;
            message(status, "lists.saved", "success");
        });
    };

    function remove() {
        if (!window.confirm(t("lists.confirmRemove", { name: item.display_name }))) return;
        run(page, async send => {
            await send(path, "DELETE");
            list.items = list.items.filter(other => other.item_id !== item.item_id);
            drawList();
            message(status, "lists.removed", "success");
        });
    }
    form.append(input, button("lists.save"), button("lists.remove", remove, "danger"));
    row.append(form);
    return row;
}

function drawList() {
    body.replaceChildren();
    const list = selected;
    if (!list) {
        const hint = text("p", t("lists.empty"));
        hint.dataset.i18n = "lists.empty";
        body.append(hint);
        return;
    }
    const top = document.createElement("div");
    top.className = "list-top";
    function rename() {
        const form = nameForm(list);
        top.replaceChildren(form);
        form.querySelector("input").focus();
    }
    function remove() {
        if (!window.confirm(t("lists.confirmDelete", { name: list.name }))) return;
        run(page, async send => {
            await send("/lists/" + list.id, "DELETE");
            lists = lists.filter(other => other.id !== list.id);
            selected = null;
            drawMenu();
            body.replaceChildren();
            await selectList(send, lists[0]?.id);
            message(status, "lists.deleted", "success");
        });
    }
    top.append(text("h2", list.name), button("lists.rename", rename),
        button("lists.delete", remove, "danger"));
    body.append(top);
    if (!list.items.length) {
        const empty = text("p", t("lists.blank"));
        empty.dataset.i18n = "lists.blank";
        empty.className = "list-empty";
        body.append(empty);
    }
    for (const item of list.items) body.append(entry(list, item));
    body.append(button("lists.browse", activateItems));
    if (list.items.length) body.append(calculator(list.items));
}

el("create-list").onsubmit = event => {
    event.preventDefault();
    const name = el("new-name").value.trim();
    if (!name) return message(status, "lists.invalid", "error");
    run(page, async send => {
        const created = await send("/lists", "POST", { name });
        el("new-name").value = "";
        lists.unshift(created);
        preferredId = created.id;
        selected = { ...created, items: [] };
        drawMenu();
        drawList();
        message(status, "lists.saved", "success");
    });
};

el("tab-items").addEventListener("click", () => {
    if (!pending.has(page)) activateItems();
});
el("tab-lists").addEventListener("click", () => {
    if (pending.has(page)) return;
    switchTab(true);
    selected = null;
    body.replaceChildren();
    menu.replaceChildren();
    run(page, loadLists);
});

export function setPickerItem(item) {
    cancel(picker);
    activeItem = item;
    picker.hidden = !item;
    el("start-add").hidden = false;
    el("add-item").hidden = true;
    destination.replaceChildren();
    inlineName.value = "";
    el("add-qty").value = 1;
    message(feedback);
}

function syncDestination() {
    inlineName.hidden = Boolean(destination.value);
    inlineName.required = !inlineName.hidden;
}

destination.addEventListener("change", syncDestination);

el("start-add").addEventListener("click", () => run(picker, async send => {
    const options = await send("/lists");
    destination.replaceChildren();
    for (const list of options) destination.add(new Option(list.name, list.id));
    const create = new Option(t("lists.new"), "");
    create.dataset.i18n = "lists.new";
    destination.add(create);
    if (options.some(list => list.id === preferredId)) destination.value = preferredId;
    syncDestination();
    el("start-add").hidden = true;
    el("add-item").hidden = false;
}));

el("add-item").onsubmit = event => {
    event.preventDefault();
    if (!activeItem) return;
    const item_id = activeItem.id;
    const quantity = el("add-qty").valueAsNumber;
    const name = inlineName.value.trim();
    if (!destination.value && !name) return message(feedback, "lists.invalid", "error");
    run(picker, async send => {
        if (!destination.value) {
            const created = await send("/lists", "POST", { name });
            destination.add(new Option(created.name, created.id), 0);
            destination.value = created.id;
            inlineName.value = "";
            syncDestination();
        }
        const id = Number(destination.value);
        preferredId = id;
        await send("/lists/" + id + "/items", "POST", { item_id, quantity });
        message(feedback, "lists.added", "success", {
            name: destination.selectedOptions[0].textContent,
        });
        el("add-item").hidden = true;
        el("start-add").hidden = false;
    });
};

document.addEventListener("languageChanged", () => {
    for (const target of [status, feedback]) {
        if (target.dataset.key) {
            message(target, target.dataset.key, target.dataset.kind,
                JSON.parse(target.dataset.params));
        }
    }
});
