(() => {
    const key = "trunemo-display-preferences";
    const root = document.documentElement;
    const defaults = { text: "100", motion: false, contrast: false };
    let preferences = { ...defaults };
    try {
        const stored = JSON.parse(localStorage.getItem(key) || "null");
        if (stored && typeof stored === "object") {
            preferences.text = ["100", "112", "125"].includes(stored.text) ? stored.text : "100";
            preferences.motion = stored.motion === true;
            preferences.contrast = stored.contrast === true;
        }
    } catch { /* Preferences also work when browser storage is unavailable. */ }
    const systemMotion = matchMedia("(prefers-reduced-motion: reduce)");
    const apply = () => {
        root.dataset.textSize = preferences.text;
        root.classList.toggle("high-contrast", preferences.contrast);
        root.classList.toggle("reduce-motion", preferences.motion || systemMotion.matches);
    };
    const save = () => {
        apply();
        try { localStorage.setItem(key, JSON.stringify(preferences)); } catch { /* Optional storage. */ }
    };
    apply();
    systemMotion.addEventListener("change", apply);
    document.addEventListener("DOMContentLoaded", () => {
        const text = document.querySelector("[data-accessibility-text]");
        const motion = document.querySelector("[data-accessibility-motion]");
        const contrast = document.querySelector("[data-accessibility-contrast]");
        const reset = document.querySelector("[data-accessibility-reset]");
        if (!text || !motion || !contrast || !reset) return;
        const reflect = () => { text.value = preferences.text; motion.checked = preferences.motion; contrast.checked = preferences.contrast; };
        reflect();
        text.addEventListener("change", () => { preferences.text = text.value; save(); });
        motion.addEventListener("change", () => { preferences.motion = motion.checked; save(); });
        contrast.addEventListener("change", () => { preferences.contrast = contrast.checked; save(); });
        reset.addEventListener("click", () => { preferences = { ...defaults }; save(); reflect(); });
    });
})();
