const LOCAL_HOSTS = [
    "localhost",
    "127.0.0.1",
];

const isLocal = LOCAL_HOSTS.includes(
    window.location.hostname
);

export const API_BASE_URL = isLocal
    ? "http://127.0.0.1:8000/"
    : "https://api.vasyl-vishchur.politechlinux.webuniverseua.com/kursova/";
