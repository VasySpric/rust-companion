import { openDetails, closeDetails } from "./details.js";
import { apiRequest } from "./api.js";
import { t } from "./i18n.js";

const byId = id => document.getElementById(id);
const form = byId("filters");
const search = byId("search");
const category = byId("category");
const craftable = byId("craftable");
const grid = byId("grid");
const notice = byId("notice");
const paging = byId("pagination");
const retry = byId("retry");

let categories = [];
let page = 1;
let timer;
let request;
let result;
let message;
let variables;

function categoryName(slug) {
    const key = "categories." + slug;
    const label = t(key);
    return label === key
        ? categories.find(entry => entry.slug === slug)?.name ?? slug
        : label;
}

function renderCategories() {
    const selected = category.value;
    category.replaceChildren(new Option(t("catalog.all"), ""));
    for (const { slug } of categories) {
        category.add(new Option(categoryName(slug), slug));
    }
    category.value = selected;
}

function itemCard(item) {
    const card = document.createElement("li");
    card.className = "panel item-card";
    card.dataset.id = item.id;

    const art = document.createElement("div");
    art.className = "item-art";
    art.setAttribute("aria-hidden", "true");
    const initials = item.display_name.slice(0, 2).toUpperCase();
    art.textContent = initials;

    if (item.icon_url?.startsWith("https://")) {
        const img = new Image();
        img.alt = "";
        img.loading = "lazy";
        img.referrerPolicy = "no-referrer";
        img.onerror = () => { art.textContent = initials; };
        img.src = item.icon_url;
        art.replaceChildren(img);
    }

    const name = document.createElement("strong");
    name.textContent = item.display_name;
    const tag = document.createElement("small");
    tag.textContent = categoryName(item.category);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "item-open";
    button.setAttribute("aria-label", item.display_name);
    button.setAttribute("aria-haspopup", "dialog");
    button.addEventListener("click", () => openDetails(item));
    card.append(art, name, tag, button);
    return card;
}

function render() {
    byId("total").textContent = result?.total ?? "";
    grid.replaceChildren(...(result?.results ?? []).map(itemCard));
    paging.hidden = !result || result.pages <= 1;
    if (result) {
        byId("position").textContent = result.page + " / " + result.pages;
        byId("prev").disabled = result.page <= 1;
        byId("next").disabled = result.page >= result.pages;
    }
    notice.textContent = message ? t(message, variables) : "";
    retry.hidden = !message?.startsWith("errors.");
    notice.classList.toggle("text-error", !retry.hidden);
}

function cancel() {
    clearTimeout(timer);
    request?.abort();
}

async function loadPage() {
    cancel();
    const controller = new AbortController();
    request = controller;
    result = null;
    message = "catalog.loading";
    variables = {};
    render();

    try {
        const data = await apiRequest("/items", {
            params: {
                page,
                limit: 48,
                q: search.value.trim(),
                category: category.value,
                is_craftable: craftable.checked ? true : null,
            },
            signal: controller.signal,
        });
        if (controller.signal.aborted) return;
        if (!Array.isArray(data?.results)) throw new Error("Invalid catalog");
        result = data;
        message = data.results.length ? null : "catalog.empty";
    } catch (error) {
        if (controller.signal.aborted || error.status === 401) return;
        message = ({
            429: "errors.rateLimit",
            503: "errors.unavailable",
        })[error.status] ?? (error.status ? "errors.unknown" : "errors.network");
        variables = { seconds: error.retryAfter ?? 60 };
    }
    render();
}

function firstPage() {
    page = 1;
    loadPage();
}

function move(direction) {
    if (!result || page + direction < 1 || page + direction > result.pages) return;
    page += direction;
    loadPage();
    window.scrollTo(0, 0);
}

export function openCatalog(entries) {
    categories = entries;
    renderCategories();
    firstPage();
}

export function closeCatalog() {
    closeDetails();
    cancel();
    categories = [];
    category.replaceChildren();
    search.value = "";
    craftable.checked = false;
    message = null;
    result = null;
    render();
}

search.addEventListener("input", () => {
    cancel();
    timer = setTimeout(firstPage, 350);
});
category.addEventListener("change", firstPage);
craftable.addEventListener("change", firstPage);
form.addEventListener("submit", event => {
    event.preventDefault();
    firstPage();
});
form.addEventListener("reset", event => {
    event.preventDefault();
    search.value = "";
    category.value = "";
    craftable.checked = false;
    firstPage();
});
retry.addEventListener("click", loadPage);
byId("prev").addEventListener("click", () => move(-1));
byId("next").addEventListener("click", () => move(1));
document.addEventListener("languageChanged", () => {
    renderCategories();
    render();
});
