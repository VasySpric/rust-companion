import { calculator } from "./calculator.js";
import { setPickerItem } from "./lists.js";
import { apiRequest } from "./api.js";
import { t } from "./i18n.js";

const el = id => document.getElementById(id);
const dialog = el("details");
const history = [];
const supported = new Set(["box.wooden.large", "box.wooden", "chair", "table"]);
let current;
let firstId;

function node(tag, text) {
    const element = document.createElement(tag);
    element.textContent = text;
    return element;
}

function icon(container, item) {
    const fallback = item.display_name.slice(0, 2).toUpperCase();
    container.textContent = fallback;
    if (!item.icon_url?.startsWith("https://")) return;
    const image = new Image();
    image.alt = "";
    image.referrerPolicy = "no-referrer";
    image.onerror = () => {
        if (container.contains(image)) container.textContent = fallback;
    };
    image.src = item.icon_url;
    container.replaceChildren(image);
}

function action(label, handler) {
    const button = node("button", t(label));
    button.type = "button";
    button.className = "button button-secondary";
    button.addEventListener("click", handler);
    return button;
}

function problem(container, error, retry) {
    const key = ({
        404: "details.missing",
        429: "errors.rateLimit",
        503: "errors.unavailable",
    })[error.status] ?? (error.status ? "errors.unknown" : "errors.network");
    const text = node("p", t(key, { seconds: error.retryAfter ?? 60 }));
    text.setAttribute("role", "alert");
    container.append(text, action("catalog.retry", retry));
}

function relation(item) {
    const button = action("details.show", () => {
        history.push({ state: current, top: dialog.scrollTop, focus: button });
        visit(item);
    });
    button.className = "relation";
    const art = node("span", "");
    art.className = "relation-icon";
    art.setAttribute("aria-hidden", "true");
    icon(art, item);
    const count = node("span", "× " + item.quantity);
    count.className = "relation-count";
    button.replaceChildren(art, node("span", item.display_name), count);
    return button;
}

function renderRelated(state, kind) {
    const recipe = kind === "recipe";
    const section = el(recipe ? "ingredients" : "uses");
    const part = state[kind];
    section.replaceChildren();
    if (!part) {
        if (!recipe) section.append(action("details.show", () => loadRelated(state, kind)));
        return;
    }
    section.append(node("h3", t("details." + kind)));
    if (part.loading) {
        section.append(node("p", t("details.pending")));
    } else if (recipe && part.error?.status === 404) {
        section.append(node("p", t("details.unavailable")));
    } else if (part.error) {
        problem(section, part.error, () => loadRelated(state, kind));
    } else {
        const rows = recipe ? part.data.ingredients : part.data;
        if (recipe && part.data.output_quantity != null) {
            section.append(node("p", t("details.output") + " · " + part.data.output_quantity));
        }
        if (!rows.length) section.append(node("p", t(recipe ? "details.unavailable" : "details.empty")));
        for (const row of rows) section.append(relation(row));
        if (recipe && rows.length) {
            state.form ??= calculator([state.item], part.data, state);
            section.append(state.form);
        }
    }
}

async function loadRelated(state, kind) {
    state[kind] = { loading: true };
    renderRelated(state, kind);
    try {
        const data = await apiRequest("/items/" + state.item.id + "/" + kind, {
            signal: state.controller.signal,
        });
        if (!Array.isArray(kind === "recipe" ? data?.ingredients : data)) {
            throw new Error("Invalid item relations");
        }
        state[kind] = { data };
    } catch (error) {
        state[kind] = { error };
    }
    if (state === current) renderRelated(state, kind);
}

function render() {
    if (!current) return;
    const { item, error, loading } = current;
    el("detail-back").hidden = !history.length;
    el("item-title").textContent = item.display_name;
    el("detail-code").textContent = item.shortname;
    const key = "categories." + item.category;
    el("detail-category").textContent = item.category
        ? (t(key) === key ? item.category : t(key)) : "";
    el("detail-description").textContent = item.description ?? "";
    icon(el("detail-icon"), item);

    const status = el("detail-status");
    const facts = el("detail-facts");
    status.replaceChildren();
    facts.replaceChildren();
    el("ingredients").replaceChildren();
    el("uses").replaceChildren();
    if (loading) {
        status.textContent = t("details.loading");
        return;
    }
    if (error) {
        problem(status, error, () => visit(item));
        return;
    }

    function fact(label, value) {
        if (value == null || value === "") return;
        const group = node("div", "");
        group.append(node("dt", t("details." + label)), node("dd", value));
        facts.append(group);
    }

    fact("stack", item.stack_size);
    fact("bench", item.workbench_tier === 0 ? t("details.none") : item.workbench_tier);
    fact("craft", t(item.is_craftable ? "details.yes" : "details.no"));
    fact("source", item.acquisition);
    renderRelated(current, "recipe");
    renderRelated(current, "uses");
}

async function visit(item) {
    current?.controller.abort();
    setPickerItem(null);
    const state = { item, controller: new AbortController(), loading: true };
    current = state;
    render();
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    el("item-title").focus({ preventScroll: true });
    try {
        const data = await apiRequest("/items/" + item.id, { signal: state.controller.signal });
        if (data?.id !== item.id) throw new Error("Unexpected item");
        state.item = data;
    } catch (error) {
        state.error = error;
    }
    if (current !== state) return;
    state.loading = false;
    if (!state.error) setPickerItem(state.item);
    render();
    if (!state.error && supported.has(state.item.shortname)) loadRelated(state, "recipe");
}

export function openDetails(item) {
    firstId = item.id;
    history.length = 0;
    visit(item);
}

export function closeDetails() {
    setPickerItem(null);
    current?.controller.abort();
    current = null;
    history.length = 0;
    if (dialog.open) {
        dialog.close();
        document.querySelector('#grid [data-id="' + firstId + '"] button')?.focus({ preventScroll: true });
    }
}

el("detail-close").addEventListener("click", closeDetails);
el("detail-back").addEventListener("click", () => {
    if (!history.length) return;
    current?.controller.abort();
    const previous = history.pop();
    current = previous.state;
    current.controller = new AbortController();
    setPickerItem(current.item);
    render();
    for (const kind of ["recipe", "uses"]) {
        if (current[kind]?.loading) loadRelated(current, kind);
    }
    dialog.scrollTop = previous.top;
    const target = previous.focus.isConnected ? previous.focus : el("item-title");
    target.focus({ preventScroll: true });
});
dialog.addEventListener("cancel", event => {
    event.preventDefault();
    closeDetails();
});
dialog.addEventListener("click", event => {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right ||
        event.clientY < rect.top || event.clientY > rect.bottom) closeDetails();
});
document.addEventListener("languageChanged", render);

document.addEventListener("treeitem", event => {
    if (!dialog.open) {
        openDetails(event.detail);
    } else if (current.item.id === event.detail.id) {
        dialog.scrollTop = 0;
        el("item-title").focus({ preventScroll: true });
    } else {
        history.push({ state: current, top: dialog.scrollTop, focus: document.activeElement });
        visit(event.detail);
    }
});
