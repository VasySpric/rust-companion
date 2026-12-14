import { recipeTree } from "./tree.js";
import { apiRequest } from "./api.js";
import { t } from "./i18n.js";

function node(tag, value = "") {
    const element = document.createElement(tag);
    element.textContent = value;
    return element;
}

function label(tag, key) {
    const element = node(tag, t(key));
    element.dataset.i18n = key;
    return element;
}

function results(data) {
    const table = node("table");
    const header = node("tr");
    header.append(label("th", "calc.material"), label("th", "lists.quantity"));
    table.append(header);
    for (const material of data.totals) {
        const row = node("tr");
        row.append(node("td", material.display_name), node("td", material.quantity));
        table.append(row);
    }
    return table;
}

export function calculator(items, recipe = null, owner) {
    const form = node("form");
    form.className = "calculator";
    const controls = node("div");
    controls.className = "list-form";
    const unit = node("select");
    unit.className = "select";
    unit.dataset.i18nAria = "calc.unit";
    unit.setAttribute("aria-label", t("calc.unit"));
    const quantity = node("input");
    if (recipe) {
        Object.assign(quantity, {
            className: "input qty", type: "number", required: true,
            min: "1", max: "100000", value: "1",
        });
        quantity.setAttribute("aria-label", t("lists.quantity"));
        controls.append(quantity);
    }
    for (const value of ["items", "batches"]) {
        if (recipe && !recipe.output_quantity && value === "items") continue;
        const option = label("option", "calc." + value);
        option.value = value;
        unit.append(option);
    }
    const submit = label("button", "calc.submit");
    submit.type = "submit";
    submit.className = "button button-primary";
    const mode = node("select");
    mode.className = "select";
    mode.dataset.i18nAria = "calc.mode";
    mode.setAttribute("aria-label", t("calc.mode"));
    for (const value of ["basic", "recursive"]) {
        const option = label("option", "calc." + value);
        option.value = value;
        mode.append(option);
    }
    controls.append(unit, mode, submit);
    const output = node("div");
    output.setAttribute("aria-live", "polite");
    form.append(label("h3", "calc.title"), controls);
    if (!recipe) form.append(label("small", "calc.list"));
    if (recipe && !recipe.output_quantity) form.append(label("small", "calc.unknown"));
    form.append(output);

    const view = { zoom: 100, closed: new Set() };
    let timer;
    let active;
    let request = 0;
    form.oninput = () => {
        clearTimeout(timer);
        active?.abort();
        request++;
        submit.disabled = false;
        output.replaceChildren();
        timer = setTimeout(() => {
            if (form.isConnected && form.checkValidity()) form.requestSubmit();
        }, 450);
    };
    form.onsubmit = async event => {
        event.preventDefault();
        clearTimeout(timer);
        if (submit.disabled) return;
        active = new AbortController();
        const signal = owner
            ? AbortSignal.any([owner.controller.signal, active.signal])
            : active.signal;
        const id = ++request;
        const rows = items.map(item => ({
            item_id: recipe ? item.id : item.item_id,
            quantity: recipe ? quantity.valueAsNumber : item.quantity,
        }));
        submit.disabled = true;
        output.replaceChildren(label("p", "details.pending"));
        try {
            const data = await apiRequest("/crafting/calculate", {
                method: "POST", signal,
                body: { mode: mode.value, unit: unit.value, items: rows },
            });
            if (id !== request) return;
            if (mode.value !== "recursive") output.replaceChildren(results(data));
            if (mode.value === "recursive") {
                const missing = new Set(data.unresolved ?? []);
                output.replaceChildren(recipeTree(data, view));
                if (data.estimated?.length) {
                    const warning = label("p", "calc.estimate");
                    warning.setAttribute("role", "alert");
                    output.append(warning, node("strong", data.estimated.join(", ")));
                }
                const base = data.totals.filter(row => !missing.has(row.id));
                output.append(label("h3", missing.size ? "calc.partial" : "calc.base"),
                              results({ totals: base }));
                if (missing.size) {
                    output.append(label("p", "calc.unresolved"),
                        results({ totals: data.totals.filter(row => missing.has(row.id)) }));
                }
            }
            for (const row of data.batches) {
                if (row.surplus === null) continue;
                const line = node("p", row.display_name + " · ");
                line.append(label("span", "calc.batches"), node("span", " × " + row.batches + " · "),
                    label("span", "calc.surplus"), node("span", " × " + row.surplus));
                output.append(line);
            }
        } catch (error) {
            if (id !== request) return;
            if (signal.aborted) {
                output.replaceChildren();
                return;
            }
            const code = error.detail?.code;
            const key = ["unsupported", "missing", "yield", "depth", "cycle", "childYield", "overflow"].includes(code)
                ? "calc." + code
                : ({ 422: "calc.invalid", 503: "errors.unavailable" })[error.status]
                    ?? (error.status ? "errors.unknown" : "errors.network");
            const index = rows.findIndex(row => row.item_id === error.detail?.item_id);
            const name = items[index]?.display_name ?? error.detail?.name;
            const msg = node("p", name ? name + " · " : "");
            msg.setAttribute("role", "alert");
            msg.append(error.status === 429
                ? node("span", t("errors.rateLimit", { seconds: error.retryAfter ?? 60 }))
                : label("span", key));
            output.replaceChildren(msg);
        } finally {
            if (id === request) submit.disabled = false;
        }
    };
    return form;
}
