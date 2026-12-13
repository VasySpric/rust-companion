const DEFAULT_LANGUAGE = "en";

let languages = {};
let translations = {};
let fallback = {};
let currentLanguage = DEFAULT_LANGUAGE;

async function loadLocale(filename) {
    const url = new URL(
        `../locales/${filename}.json`,
        import.meta.url
    );

    const response = await fetch(url);

    if (!response.ok) {
        throw new Error(`Cannot load locale: ${filename}`);
    }

    return response.json();
}

function getValue(dictionary, key) {
    return key.split(".").reduce(
        (value, part) => value?.[part],
        dictionary
    );
}

export function t(key, variables = {}) {
    let text =
        getValue(translations, key) ??
        getValue(fallback, key) ??
        key;

    for (const [name, value] of Object.entries(variables)) {
        text = text.replaceAll(`{${name}}`, String(value));
    }

    return text;
}

export function translatePage() {
    document.querySelectorAll("[data-i18n]").forEach(element => {
        element.textContent = t(element.dataset.i18n);
    });

    document.querySelectorAll("[data-i18n-placeholder]")
        .forEach(element => {
            element.placeholder = t(
                element.dataset.i18nPlaceholder
            );
        });

    document.querySelectorAll("[data-i18n-aria]")
        .forEach(element => {
            element.setAttribute(
                "aria-label",
                t(element.dataset.i18nAria)
            );
        });

    document.documentElement.lang = currentLanguage;
}

export async function setLanguage(language) {
    if (!Object.hasOwn(languages, language)) {
        language = DEFAULT_LANGUAGE;
    }

    try {
        translations = language === DEFAULT_LANGUAGE
            ? fallback
            : await loadLocale(language);
    } catch {
        language = DEFAULT_LANGUAGE;
        translations = fallback;
    }

    currentLanguage = language;

    localStorage.setItem("language", language);

    translatePage();

    document.getElementById("language-select").value = language;

    document.dispatchEvent(
        new Event("languageChanged")
    );
}

export async function initI18n() {
    languages = await loadLocale("languages");
    fallback = await loadLocale(DEFAULT_LANGUAGE);

    const select = document.getElementById("language-select");

    for (const [code, name] of Object.entries(languages)) {
        const option = document.createElement("option");

        option.value = code;
        option.textContent = name;

        select.appendChild(option);
    }

    select.addEventListener("change", event => {
        setLanguage(event.target.value);
    });

    const savedLanguage = localStorage.getItem("language");

    await setLanguage(savedLanguage || DEFAULT_LANGUAGE);
}
