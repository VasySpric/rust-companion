import { resetLists, activateItems, updateTitle } from "./lists.js";
import { openCatalog, closeCatalog } from "./catalog.js";
import {
    apiRequest,
    ApiError,
    setApiKey,
    clearApiKey,
} from "./api.js";

import {
    initI18n,
    t,
} from "./i18n.js";


const authPage = document.getElementById("auth-page");
const catalogPage = document.getElementById("catalog-page");
const authForm = document.getElementById("auth-form");
const keyInput = document.getElementById("api-key");
const loginButton = document.getElementById("login-button");
const logoutButton = document.getElementById("logout-button");
const errorMessage = document.getElementById("auth-error");


let loading = false;
let currentError = null;


function showError(key, variables = {}) {
    currentError = { key, variables };

    errorMessage.textContent = t(key, variables);
    errorMessage.hidden = false;
}


function clearError() {
    currentError = null;

    errorMessage.textContent = "";
    errorMessage.hidden = true;
}


function setLoading(value) {
    loading = value;

    loginButton.disabled = value;
    keyInput.disabled = value;

    loginButton.querySelector("span").textContent = t(
        value ? "auth.loading" : "auth.submit"
    );
}


function showAuth() {
    clearApiKey();

    authPage.hidden = false;
    catalogPage.hidden = true;
    logoutButton.hidden = true;

    keyInput.value = "";
    closeCatalog();
    resetLists();

    document.title = t("auth.title");
}


function showCatalog(categories) {
    authPage.hidden = true;
    catalogPage.hidden = false;
    logoutButton.hidden = false;

    keyInput.value = "";

    activateItems();
    openCatalog(categories);
    document.title = t("navigation.items");
}


async function handleLogin(event) {
    event.preventDefault();

    if (loading) {
        return;
    }

    const key = keyInput.value.trim();

    if (!key) {
        showError("errors.unauthorized");
        return;
    }

    clearError();
    setLoading(true);
    setApiKey(key);

    try {
        const categories = await apiRequest("/categories");

        showCatalog(categories);

    } catch (error) {
        clearApiKey();

        if (error instanceof ApiError) {
            switch (error.status) {
                case 401:
                    showError("errors.unauthorized");
                    break;

                case 429:
                    showError("errors.rateLimit", {
                        seconds: error.retryAfter ?? 60,
                    });
                    break;

                case 503:
                    showError("errors.unavailable");
                    break;

                default:
                    showError("errors.unknown");
            }
        } else {
            showError("errors.network");
        }

    } finally {
        setLoading(false);
    }
}


async function init() {
    await initI18n();

    showAuth();

    authForm.addEventListener("submit", handleLogin);

    logoutButton.addEventListener("click", () => {
        clearError();
        showAuth();
        keyInput.focus();
    });

    document.addEventListener("unauthorized", () => {
        showAuth();
        showError("errors.unauthorized");
    });

    document.addEventListener("languageChanged", () => {
        if (authPage.hidden) updateTitle();
        else document.title = t("auth.title");

        setLoading(loading);

        if (currentError) {
            showError(
                currentError.key,
                currentError.variables
            );
        }
    });
}


init().catch(error => {
    console.error("Application initialization failed", error);
});
