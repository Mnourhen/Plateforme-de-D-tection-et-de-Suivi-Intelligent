// ============================================================
// DASHBOARD STATS DYNAMIQUES
// ============================================================
async function loadDashboardStats() {
    try {
        const res = await fetch("/api/dashboard-stats/");
        const data = await res.json();

        // --- Équipements ---
        document.getElementById("stat-total").innerText = data.total;

        // Barre de progression (max visuel = 50 détections)
        const barWidth = Math.min((data.total / 50) * 100, 100);
        document.getElementById("stat-bar").style.width = barWidth + "%";

        // Pourcentage semaine
        const percentEl = document.getElementById("stat-percent");
        if (data.percent > 0) {
            percentEl.className = "text-green-400 text-[10px] font-bold";
            percentEl.innerText = `+${data.percent}% cette semaine`;
        } else if (data.percent < 0) {
            percentEl.className = "text-red-400 text-[10px] font-bold";
            percentEl.innerText = `${data.percent}% cette semaine`;
        } else {
            percentEl.className = "text-gray-400 text-[10px] font-bold";
            percentEl.innerText = `Stable cette semaine`;
        }

        // --- Alertes ---
        const container = document.getElementById("alerts-container");
        if (data.alerts.length === 0) {
            container.innerHTML = `
                <div class="flex gap-3 items-center">
                    <div class="w-8 h-8 rounded-full bg-green-500/10 flex items-center justify-center text-green-500 text-[10px]">✓</div>
                    <p class="text-[10px] text-green-400 font-bold">Aucune alerte active</p>
                </div>`;
            return;
        }

        container.innerHTML = data.alerts.map(alert => {
            const isError = alert.type === "error";
            const colorBg = isError ? "bg-red-500/10" : "bg-orange-500/10";
            const colorText = isError ? "text-red-500" : "text-orange-500";
            const icon = isError ? "✕" : "!";
            const titleClass = isError ? "text-[11px] font-bold text-red-400 uppercase" : "text-[11px] font-bold";

            return `
                <div class="flex gap-3">
                    <div class="w-8 h-8 rounded-full ${colorBg} flex items-center justify-center ${colorText} text-[10px]">${icon}</div>
                    <div class="flex-1">
                        <div class="flex justify-between">
                            <p class="${titleClass}">${alert.title}</p>
                            <span class="text-[9px] text-gray-500">${alert.time}</span>
                        </div>
                        ${alert.message ? `<p class="text-[9px] text-gray-500 mt-0.5">${alert.message}</p>` : ""}
                    </div>
                </div>`;
        }).join("");

    } catch(e) {
        console.error("Erreur stats dashboard:", e);
    }
}

// Charge au démarrage puis toutes les 30 secondes
document.addEventListener("DOMContentLoaded", () => {
    loadDashboardStats();
    setInterval(loadDashboardStats, 30000);
});