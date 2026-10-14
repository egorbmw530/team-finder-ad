document.addEventListener("click", async event => {
    const button = event.target.closest(".share-button");
    if (!button) return;
    event.preventDefault();
    const url = new URL(button.dataset.url || window.location.href, window.location.origin).href;
    try {
        if (!navigator.clipboard) throw new Error("Буфер обмена недоступен");
        await navigator.clipboard.writeText(url);
        window.toast("Ссылка скопирована: " + url);
    } catch {
        window.prompt("Скопируйте ссылку:", url);
    }
});
