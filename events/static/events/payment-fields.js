// Keep the optional app name relevant without relying on JavaScript for validation.
(() => {
    function update(scope = document) {
        const groups = scope.matches?.("[data-payment-fields]") ? [scope] : scope.querySelectorAll("[data-payment-fields]");
        for (const group of groups) {
            const method = group.querySelector("[data-payment-method] select");
            const app = group.querySelector("[data-payment-app]");
            const input = app.querySelector("input");
            app.hidden = method.value !== "app";
            input.disabled = method.disabled || app.hidden;
        }
    }
    update();
    document.addEventListener("change", (event) => {
        if (event.target.matches("[data-payment-method] select")) update(event.target.closest("[data-payment-fields]"));
    });
    document.addEventListener("payment-fields-updated", (event) => update(event.target));
})();
