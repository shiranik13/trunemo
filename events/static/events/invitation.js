/* Trunemo invitation theme: small presentation helpers (no data logic). */
document.addEventListener("DOMContentLoaded", () => {
    // Switch language as soon as one is chosen; the Apply button still works.
    const picker = document.getElementById("site-language");
    if (picker && picker.form) {
        picker.addEventListener("change", () => picker.form.requestSubmit ? picker.form.requestSubmit() : picker.form.submit());
    }
});
