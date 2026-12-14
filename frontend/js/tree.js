import { t } from "./i18n.js";

const pitch = 144;
const height = 136;
const gap = 40;

function element(tag, className, text = "") {
    const node = document.createElement(tag);
    node.className = className;
    node.textContent = text;
    return node;
}

function card(item, batchCount) {
    const box = element("div", "tree-card");
    const open = element("button", "tree-open");
    open.type = "button";
    const name = item.display_name;
    const art = element("span", "tree-icon", name.slice(0, 2).toUpperCase());
    const fallback = element("span", "", art.textContent);
    art.replaceChildren(fallback);
    art.setAttribute("aria-hidden", "true");
    if (item.icon_url?.startsWith("https://")) {
        const image = new Image();
        image.alt = "";
        image.referrerPolicy = "no-referrer";
        image.onerror = () => image.remove();
        image.src = item.icon_url;
        art.append(image);
    }
    const title = element("span", "tree-name", name);
    title.title = name;
    const count = element("strong", "tree-count");
    if (batchCount != null) {
        box.className += " tree-recipe";
        const unit = element("span", "", t("calc.batches"));
        unit.dataset.i18n = "calc.batches";
        count.append(unit, " × " + batchCount);
    } else {
        count.textContent = "× " + item.quantity;
    }
    open.append(art, title, count);
    box.append(open);
    return box;
}

export function recipeTree(data, view) {
    const frame = element("figure", "tree-frame");
    const caption = element("figcaption", "", t("calc.tree"));
    caption.dataset.i18n = "calc.tree";
    const viewport = element("div", "tree-scroll");
    viewport.tabIndex = 0;
    const canvas = element("div", "tree-canvas");
    viewport.append(canvas);
    const panel = element("dialog", "tree-panel");
    panel.open = true;
    const tools = element("div", "tree-tools");
    panel.append(tools, viewport);
    frame.append(caption, panel);

    function button(text, key, handler) {
        const control = element("button", "tree-control", text);
        control.type = "button";
        control.dataset.i18nAria = "calc." + key;
        control.setAttribute("aria-label", t(control.dataset.i18nAria));
        control.onclick = handler;
        return control;
    }

    function zoom(value) {
        view.zoom = Math.max(50, Math.min(200, value));
        canvas.style.zoom = view.zoom + "%";
        reset.textContent = view.zoom + "%";
        less.disabled = view.zoom === 50;
        more.disabled = view.zoom === 200;
    }

    const less = button("−", "zoomOut", () => zoom(view.zoom - 25));
    const reset = button("", "resetZoom", () => zoom(100));
    const more = button("+", "zoomIn", () => zoom(view.zoom + 25));
    const full = button("", "full", () => toggleFull(!panel.matches(":modal")));
    function toggleFull(expand) {
        panel.close();
        if (expand) panel.showModal();
        else panel.open = true;
        const key = expand ? "calc.exit" : "calc.full";
        full.dataset.i18n = full.dataset.i18nAria = key;
        full.textContent = t(key);
        full.setAttribute("aria-label", t(key));
        full.focus({ preventScroll: true });
    }
    panel.oncancel = event => {
        event.preventDefault();
        toggleFull(false);
    };
    full.dataset.i18n = "calc.full";
    full.textContent = t("calc.full");
    tools.append(less, reset, more, full);
    zoom(view.zoom);
    draw();
    return frame;

    function draw() {
        canvas.replaceChildren();
        const visible = new Set(data.roots);

        const batches = new Map(data.batches.map(row => [row.item_id, row.batches]));
        const nodes = new Map();
        for (const row of data.nodes) nodes.set(row.item_id, { item: row, level: 0 });


        // The API returns parents before children. Shared ingredients appear once.
        const links = [];
        for (const recipe of data.nodes) {
            if (!visible.has(recipe.item_id) || view.closed.has(recipe.item_id)) continue;
            const from = nodes.get(recipe.item_id);
            for (const ingredient of recipe.ingredients) {
                // Each terminal edge has its own quantity. Recipes stay pooled.
                const key = batches.has(ingredient.id)
                    ? ingredient.id : recipe.item_id + "/" + ingredient.id;
                if (!nodes.has(key)) nodes.set(key, { item: ingredient, level: 0 });
                visible.add(key);
                const to = nodes.get(key);
                to.level = Math.max(to.level, from.level + 1);
                links.push({ from, to });
            }
        }
        const levels = [];
        function place(point) {
            (levels[point.level] ??= []).push(point);
        }
        for (const id of nodes.keys()) if (!visible.has(id)) nodes.delete(id);
        nodes.forEach(place);
        // Reserve a lane for links that skip a level.
        for (const link of links) {
            link.via = [];
            for (let level = link.from.level + 1; level < link.to.level; level++) {
                const point = { level };
                place(point);
                link.via.push(point);
            }
        }
        const width = Math.max(...levels.map(row => row.length)) * pitch;
        canvas.style.width = width + "px";
        canvas.style.height = (levels.length * (height + gap) - gap) + "px";
        levels.forEach((row, level) => row.forEach((point, index) => {
            point.x = width / 2 + (index - (row.length - 1) / 2) * pitch;
            point.y = level * (height + gap);
        }));

        const ns = "http://www.w3.org/2000/svg";
        const svg = document.createElementNS(ns, "svg");
        svg.setAttribute("aria-hidden", "true");
        canvas.append(svg);
        for (const { from, via, to } of links) {
            const path = document.createElementNS(ns, "path");
            let d = "M" + from.x + " " + (from.y + height);
            let x = from.x;
            for (const point of [...via, to]) {
                const mid = point.y - gap / 2;
                if (levels[point.level - 1].length === 1) {
                    d += " V" + mid + " H" + point.x + " V" + point.y;
                } else {
                    d += ` C${x} ${mid} ${point.x} ${mid} ${point.x} ${point.y}`;
                }
                x = point.x;
                if (point !== to) d += " v" + height;
            }
            path.setAttribute("d", d);
            svg.append(path);
        }
        for (const [id, point] of nodes) {
            const box = card(point.item, batches.get(id));
            box.style.left = point.x + "px";
            box.style.top = point.y + "px";
            box.style.height = height + "px";
            const open = box.querySelector(".tree-open");
            open.onclick = () => {
                if (panel.matches(":modal")) toggleFull(false);
                open.focus({ preventScroll: true });
                frame.dispatchEvent(new CustomEvent("treeitem", {
                    bubbles: true, detail: { ...point.item, id: point.item.id ?? id },
                }));
            };
            if (batches.has(id)) {
                const closed = view.closed.has(id);
                const toggle = button(closed ? "+" : "−", closed ? "expand" : "collapse", () => {
                    if (closed) view.closed.delete(id);
                    else view.closed.add(id);
                    draw();
                    canvas.querySelector('[data-branch="' + id + '"]').focus({ preventScroll: true });
                });
                toggle.dataset.branch = id;
                toggle.setAttribute("aria-expanded", String(!closed));
                box.append(toggle);
            }
            canvas.append(box);
        }
    }
}
