import { t } from "./i18n.js";

const cardWidth = 128;
const height = 136;
const gap = 48;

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

    let size;
    let animation;
    let previous = new Map();
    const batches = new Map(data.batches.map(row => [row.item_id, row.batches]));
    const recipes = new Map(data.nodes.map(row => [row.item_id, row]));
    const uses = new Map();
    for (const id of data.roots) uses.set(id, 1);
    for (const row of data.nodes) {
        for (const edge of row.ingredients) uses.set(edge.id, (uses.get(edge.id) || 0) + 1);
    }

    function zoom(value, fitting = false) {
        view.fit = fitting;
        view.zoom = Math.max(fitting ? 1 : 25, Math.min(200, value));
        canvas.style.zoom = view.zoom + "%";
        reset.textContent = view.zoom + "%";
        less.disabled = view.zoom <= 25;
        more.disabled = view.zoom >= 200;
        fit.setAttribute("aria-pressed", String(fitting));
        viewport.scrollLeft = (viewport.scrollWidth - viewport.clientWidth) / 2;
    }

    function fitTree() {
        if (!frame.isConnected || !size || !viewport.clientWidth) return;
        const available = panel.matches(":modal")
            ? viewport.clientHeight : window.innerHeight * 0.6;
        const scale = Math.min(1, (viewport.clientWidth - 4) / size.width,
                              (available - 38) / size.height);
        zoom(Math.floor(scale * 100), true);
        viewport.scrollTop = 0;
    }

    const fit = button(t("calc.fit"), "fit", fitTree);
    fit.dataset.i18n = "calc.fit";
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
        if (view.fit) fitTree();
        full.focus({ preventScroll: true });
    }
    panel.oncancel = event => {
        event.preventDefault();
        toggleFull(false);
    };
    full.dataset.i18n = "calc.full";
    full.textContent = t("calc.full");
    tools.append(less, reset, more, fit, full);
    zoom(view.zoom, Boolean(view.fit));
    draw();
    const observer = new ResizeObserver(() => {
        if (view.fit && !animation) fitTree();
    });
    observer.observe(viewport);
    requestAnimationFrame(() => {
        if (!view.fit) viewport.scrollLeft = (viewport.scrollWidth - viewport.clientWidth) / 2;
    });
    return frame;

    // Pack the left and right contours at each depth, not entire rows.
    function layout(id, key, edge, depth) {
        const recipe = recipes.get(id);
        const node = { id, key, item: recipe ?? edge, depth, children: [],
                       left: [0], right: [0], offset: 0 };
        if (!recipe || view.closed.has(key)) return node;

        const left = [], right = [];
        for (const part of recipe.ingredients) {
            const child = layout(part.id, key + "/" + part.id, part, depth + 1);
            let shift = 0;
            for (let i = 0; i < Math.min(right.length, child.left.length); i++) {
                const space = i === 0 ? 16 : 32;
                shift = Math.max(shift, right[i] + cardWidth + space - child.left[i]);
            }
            child.offset = shift;
            node.children.push(child);
            child.left.forEach((x, i) => {
                left[i] ??= x + shift;
                right[i] = child.right[i] + shift;
            });
        }
        if (node.children.length) {
            // Balance both sides of the middle child (or middle pair).
            const count = node.children.length;
            if (count >= 3) {
                const middle = (count - 1) / 2;
                const a = node.children[Math.floor(middle)].offset;
                const b = node.children[Math.ceil(middle)].offset;
                const delta = a + b - node.children.at(-1).offset;
                if (delta > 0) node.children.at(-1).offset += delta;
                if (delta < 0) node.children[0].offset += delta;
                left.length = right.length = 0;
                for (const child of node.children) {
                    child.left.forEach((x, i) => {
                        left[i] ??= x + child.offset;
                        right[i] = child.right[i] + child.offset;
                    });
                }
            }
            const center = (node.children[0].offset + node.children.at(-1).offset) / 2;
            for (const child of node.children) child.offset -= center;
            node.left.push(...left.map(x => x - center));
            node.right.push(...right.map(x => x - center));
        }
        return node;
    }

    function draw(focusKey) {
        cancelAnimationFrame(animation);
        const oldSize = size;
        const nodes = new Map();
        let width = 0, levels = 0;
        function place(node, x, parent) {
            node.x = x;
            node.y = node.depth * (height + gap);
            node.parent = parent;
            nodes.set(node.key, node);
            for (const child of node.children) place(child, x + child.offset, node);
        }
        for (const id of data.roots) {
            const root = layout(id, String(id), null, 0);
            const radius = Math.max(...root.right, ...root.left.map(x => -x)) + cardWidth / 2;
            place(root, width + radius + 8);
            width += 2 * radius + 32;
            levels = Math.max(levels, root.left.length);
        }
        const target = { width: width - 16, height: levels * (height + gap) - gap };
        const animate = focusKey && !matchMedia("(prefers-reduced-motion: reduce)").matches;
        const ns = "http://www.w3.org/2000/svg";
        const svg = document.createElementNS(ns, "svg");
        svg.setAttribute("aria-hidden", "true");
        const fragment = document.createDocumentFragment();
        fragment.append(svg);

        for (const node of nodes.values()) {
            const { id, key, item } = node;
            const old = previous.get(key);
            node.start = old?.pos ?? previous.get(focusKey)?.pos ?? node.x;
            node.added = !old;
            const box = old?.box ?? card(item, batches.get(id));
            node.box = box;
            box.style.top = node.y + "px";
            box.style.height = height + "px";
            box.querySelector(".tree-open").onclick = event => {
                if (panel.matches(":modal")) toggleFull(false);
                event.currentTarget.focus({ preventScroll: true });
                frame.dispatchEvent(new CustomEvent("treeitem", {
                    bubbles: true, detail: { ...item, id },
                }));
            };
            if (recipes.has(id)) {
                if (!old && uses.get(id) > 1) {
                    const label = box.querySelector(".tree-count span");
                    label.dataset.i18n = "calc.shared";
                    label.textContent = t("calc.shared");
                }
                const closed = view.closed.has(key);
                box.querySelector(".tree-control")?.remove();
                const toggle = button(closed ? "+" : "−", closed ? "expand" : "collapse", () => {
                    if (closed) view.closed.delete(key);
                    else view.closed.add(key);
                    draw(key);
                });
                toggle.dataset.branch = id;
                toggle.setAttribute("aria-expanded", String(!closed));
                box.append(toggle);
            }
            fragment.append(box);
            if (node.parent) {
                node.path = document.createElementNS(ns, "path");
                svg.append(node.path);
            }
        }
        const leaving = [];
        if (animate) {
            for (const [key, old] of previous) {
                if (nodes.has(key)) continue;
                // Keep the starting coordinates before the canvas starts shrinking.
                old.start = old.pos;
                old.box.inert = true;
                fragment.append(old.box);
                if (old.path) svg.append(old.path);
                leaving.push(old);
            }
        }
        canvas.replaceChildren(fragment);
        previous = nodes;
        const start = performance.now();
        function paint(now) {
            const progress = animate ? Math.min(1, Math.max(0, (now - start) / 180)) : 1;
            const t = 1 - (1 - progress) ** 3;
            const mix = (a, b) => a + (b - a) * t;
            size = { width: mix(oldSize?.width ?? target.width, target.width),
                     height: mix(oldSize?.height ?? target.height, target.height) };
            canvas.style.width = size.width + "px";
            canvas.style.height = size.height + "px";
            if (view.fit) fitTree();
            for (const node of nodes.values()) {
                node.pos = mix(node.start, node.x);
                node.box.style.left = node.pos + "px";
                node.box.style.opacity = node.added ? t : 1;
                if (node.path) {
                    node.path.style.opacity = node.added ? t : 1;
                    node.path.setAttribute("d", connector(node.parent.pos, node.pos, node.y));
                }
            }
            // Mirror expansion. Both the branch origin and the canvas can move.
            for (const old of leaving) {
                old.pos = mix(old.start, nodes.get(focusKey).x);
                old.box.style.left = old.pos + "px";
                old.box.style.opacity = 1 - t;
                if (old.path) {
                    const parent = nodes.get(old.parent.key) ?? old.parent;
                    old.path.setAttribute("d", connector(parent.pos, old.pos, old.y));
                    old.path.style.opacity = 1 - t;
                }
                if (progress === 1) {
                    old.box.remove();
                    old.path?.remove();
                }
            }
            animation = progress < 1 ? requestAnimationFrame(paint) : null;
        }
        paint(start);
        if (focusKey) nodes.get(focusKey).box.querySelector(".tree-control").focus({preventScroll:true});
    }
}

function connector(from, to, bottom) {
    const top = bottom - gap;
    const mid = bottom - gap / 2;
    const r = Math.min(8, Math.abs(to - from) / 2);
    const dx = Math.sign(to - from) * r;
    if (!r) return `M${from} ${top} V${bottom}`;
    return `M${from} ${top} V${mid-r} Q${from} ${mid} ${from+dx} ${mid} H${to-dx} Q${to} ${mid} ${to} ${mid+r} V${bottom}`;
}
