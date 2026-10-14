document.addEventListener("DOMContentLoaded", () => {
    const actions = [
        ["complete-project-btn", "complete", "id"],
        ["participate-btn", "toggle-participate", "project"]
    ];
    actions.forEach(([id, endpoint, attribute]) => {
        const button = document.getElementById(id);
        if (!button) return;
        button.addEventListener("click", async event => {
            event.preventDefault();
            if (button.disabled) return;
            button.disabled = true;
            try {
                const response = await fetch(`/projects/${button.dataset[attribute]}/${endpoint}/`, {
                    method: "POST",
                    headers: {"X-CSRFToken": window.getCookie("csrftoken")}
                });
                const data = await response.json();
                if (!response.ok) throw new Error(data.message || "Не удалось выполнить действие");
                window.location.reload();
            } catch (error) {
                window.toast(error.message || "Ошибка сети", {type: "error"});
                button.disabled = false;
            }
        });
    });
});
