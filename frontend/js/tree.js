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
    box.append(art, title, count);
    return box;
}

export function recipeTree(data) {
    const frame = element("figure", "tree-frame");
    const caption = element("figcaption", "", t("calc.tree"));
    caption.dataset.i18n = "calc.tree";
    const viewport = element("div", "tree-scroll");
    viewport.tabIndex = 0;
    const canvas = element("div", "tree-canvas");
    viewport.append(canvas);
    frame.append(caption, viewport);

    const batches = new Map(data.batches.map(row => [row.item_id, row.batches]));
    const nodes = new Map();
    for (const row of data.nodes) nodes.set(row.item_id, { item: row, level: 0 });
    for (const row of data.totals) nodes.set(row.id, { item: row, level: 0 });

    // The API returns parents before children. Shared ingredients appear once.
    const links = [];
    for (const recipe of data.nodes) {
        const from = nodes.get(recipe.item_id);
        for (const ingredient of recipe.ingredients) {
            const to = nodes.get(ingredient.id);
            to.level = Math.max(to.level, from.level + 1);
            links.push({ from, to });
        }
    }
    const levels = [];
    function place(point) {
        (levels[point.level] ??= []).push(point);
    }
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
        canvas.append(box);
    }
    return frame;
}
