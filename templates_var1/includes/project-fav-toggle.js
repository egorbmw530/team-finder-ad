<script>
document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".project-fav-icon").forEach(button => {
        button.addEventListener("click", async event => {
            event.preventDefault();
            if (button.disabled) return;
            button.disabled = true;
            try {
                const response = await fetch(`/projects/${button.dataset.projectId}/toggle-favorite/`, {
                    method: "POST",
                    headers: {"X-CSRFToken": window.getCookie("csrftoken")}
                });
                const data = await response.json();
                if (response.status === 401) {
                    window.location.href = data.login_url;
                    return;
                }
                if (!response.ok) throw new Error(data.message || "Не удалось обновить избранное");
                button.classList.toggle("favorite", data.favorited);
                button.classList.toggle("not-favorite", !data.favorited);
                button.dataset.fav = String(data.favorited);
                button.title = data.favorited ? "Удалить из избранного" : "Добавить в избранное";
                if (document.body.dataset.page === "favorites" && !data.favorited) {
                    button.closest(".project-card").remove();
                    if (!document.querySelector(".project-card")) {
                        document.getElementById("empty-favorite-template").hidden = false;
                    }
                }
            } catch (error) {
                window.toast(error.message || "Ошибка сети", {type: "error"});
            } finally {
                button.disabled = false;
            }
        });
    });
});
</script>
