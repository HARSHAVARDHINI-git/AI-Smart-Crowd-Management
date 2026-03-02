// --- SYSTEM STATE ---
let isMonitoring = false;
let monitorInterval = null;
let cameraIds = ["0", "1"]; // Laptop and Phone

const crowdCountEl = document.getElementById('crowd-count');
const statusDisplayEl = document.getElementById('status-display');
const statusIconEl = document.getElementById('status-icon');
const statusTextEl = document.getElementById('status-text');
const alertBoxEl = document.getElementById('alert-box');

// UI Components
const circularProgress = document.getElementById('circular-progress');
const progressVal = document.getElementById('progress-val');
const countCard = document.getElementById('count-card');
const statusCard = document.getElementById('status-card');
const densityCard = document.getElementById('density-card');

// Configuration
const CONFIG = {
    SAFE_LIMIT: 2,
    WARNING_LIMIT: 5,
    MAX_COUNT: 20,
    UPDATE_INTERVAL: 1500
};

// --- ANALYTICS CHART ENGINE (Chart.js) ---
let crowdChart;
const MAX_CHART_POINTS = 25;
let chartData = [];
let chartLabels = [];

function initChart() {
    const ctx = document.getElementById('crowdTrendChart').getContext('2d');
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const gridColor = isDark ? 'rgba(255,255,255,0.05)' : 'rgba(15,23,42,0.05)';

    const gradient = ctx.createLinearGradient(0, 0, 0, 200);
    gradient.addColorStop(0, 'rgba(99, 102, 241, 0.4)');
    gradient.addColorStop(1, 'rgba(99, 102, 241, 0)');

    crowdChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: chartLabels,
            datasets: [{
                label: 'Global Density Trend',
                data: chartData,
                borderColor: '#6366f1',
                borderWidth: 3,
                backgroundColor: gradient,
                fill: true,
                tension: 0.4,
                pointRadius: 0,
                pointHoverRadius: 8,
                pointBackgroundColor: '#fff',
                pointBorderColor: '#6366f1',
                pointBorderWidth: 3
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: 'rgba(15, 23, 42, 0.9)',
                    padding: 12,
                    titleFont: { size: 10 },
                    bodyFont: { weight: 'bold' }
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    max: CONFIG.MAX_COUNT,
                    grid: { color: gridColor, drawBorder: false },
                    ticks: { color: '#64748b', font: { size: 10 } }
                },
                x: {
                    display: false
                }
            },
            animation: { duration: 800 }
        }
    });
}

function toggleAnalytics() {
    const content = document.getElementById('analytics-content');
    const icon = document.getElementById('chart-toggle-icon');
    const isExpanded = content.style.maxHeight !== '0px' && content.style.maxHeight !== '';

    if (!isExpanded) {
        content.style.maxHeight = '350px';
        icon.style.transform = 'rotate(180deg)';
        content.style.marginTop = '1rem';
        // Force chart resize to fit new height
        setTimeout(() => {
            if (crowdChart) crowdChart.resize();
        }, 300);
    } else {
        content.style.maxHeight = '0px';
        icon.style.transform = 'rotate(0deg)';
        content.style.marginTop = '0';
    }
}

function updateChart(newCount) {
    if (!crowdChart) return;
    const now = new Date().toLocaleTimeString([], { hour12: false });

    chartLabels.push(now);
    chartData.push(newCount);

    if (chartLabels.length > MAX_CHART_POINTS) {
        chartLabels.shift();
        chartData.shift();
    }

    let strokeColor = '#6366f1'; // Default Indigo
    if (newCount >= CONFIG.WARNING_LIMIT) strokeColor = '#ef4444'; // Danger Red
    else if (newCount >= CONFIG.SAFE_LIMIT) strokeColor = '#f59e0b'; // Warning Amber

    crowdChart.data.datasets[0].borderColor = strokeColor;
    crowdChart.update('none');
}

// --- DASHBOARD UPDATER ---
function updateDashboard(totalCount) {
    // 1. Precise Number Animation
    animateNumber(crowdCountEl, parseInt(crowdCountEl.innerText) || 0, totalCount, 400);

    // 2. Status Mapping
    let status = 'SAFE';
    let color = '#10b981'; // Safe Green
    let icon = 'shield-check';
    let glowClass = 'card-glow-safe';
    let densityPercent = Math.min((totalCount / CONFIG.MAX_COUNT) * 100, 100);

    if (totalCount >= CONFIG.WARNING_LIMIT) {
        status = 'DANGER';
        color = '#ef4444';
        icon = 'alert-octagon';
        glowClass = 'card-glow-danger';
        handleDangerAlerts();
    } else if (totalCount >= CONFIG.SAFE_LIMIT) {
        status = 'WARNING';
        color = '#f59e0b';
        icon = 'alert-triangle';
        glowClass = 'card-glow-warning';
    }

    // 3. UI Element Updates
    statusTextEl.innerText = status;
    statusDisplayEl.style.background = `${color}1A`;
    statusDisplayEl.style.color = color;
    statusIconEl.setAttribute('data-lucide', icon);

    [countCard, statusCard, densityCard].forEach(card => {
        card.classList.remove('card-glow-safe', 'card-glow-warning', 'card-glow-danger');
        card.classList.add(glowClass);
    });

    lucide.createIcons();

    // 4. Circular Gauge Update
    const degrees = (densityPercent / 100) * 360;
    circularProgress.style.background = `conic-gradient(${color} ${degrees}deg, var(--bg-card-border) 0deg)`;
    progressVal.innerText = `${Math.floor(densityPercent)}%`;

    // 5. Alert Widget Update (Critical Alerts Log)
    if (status === 'DANGER') {
        // Only add log if it's a new second to avoid spamming (simple throttle)
        const now = new Date();
        const timeStr = now.toLocaleTimeString();

        // Check if the last log was from the same second
        const lastLog = alertBoxEl.querySelector('.alert-row:first-child .time');
        if (!lastLog || lastLog.innerText !== timeStr) {
            const logHtml = `
                <div class="alert-row" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem; animation: slideIn 0.3s ease-out; border-bottom: 1px solid rgba(239, 68, 68, 0.2); padding-bottom: 0.25rem;">
                    <div style="display: flex; align-items: center; gap: 0.5rem;">
                        <i data-lucide="zap" style="width: 14px; color: ${color};"></i>
                        <span style="font-size: 0.75rem; font-weight: 700; color: ${color};">CRITICAL DENSITY</span>
                    </div>
                    <span class="time" style="font-size: 0.65rem; color: var(--text-dim); font-family: monospace;">${timeStr}</span>
                </div>
            `;

            // If it was "System Nominal" state, clear it first
            if (alertBoxEl.innerText.includes("System Nominal")) {
                alertBoxEl.innerHTML = '';
            }

            alertBoxEl.insertAdjacentHTML('afterbegin', logHtml);

            // Keep only last 5 logs
            while (alertBoxEl.children.length > 5) {
                alertBoxEl.removeChild(alertBoxEl.lastChild);
            }
        }
        alertBoxEl.style.opacity = "1";
    } else if (alertBoxEl.children.length === 0 || alertBoxEl.innerText.includes("System Nominal")) {
        // Reset to nominal only if empty
        alertBoxEl.innerHTML = `
            <div style="text-align: center; opacity: 0.4;">
                <i data-lucide="bell" style="width: 38px; height: 38px; color: var(--text-dim);"></i>
                <p style="font-size: 0.8rem; margin-top: 0.5rem;">System Nominal</p>
            </div>
        `;
    }

    // 6. Analytics Update
    updateChart(totalCount);
}

// --- EVIDENCE MANAGEMENT ---
// Global state to handle race conditions
let isPurging = false;
let deletedSnapshots = new Set();

async function updateEvidenceGallery() {
    // Prevent refresh if a mass-delete is active
    if (isPurging) return;

    try {
        const response = await fetch('http://127.0.0.1:8001/evidence-list?t=' + Date.now());
        const data = await response.json();
        const gallery = document.getElementById('evidence-gallery');

        // Filter out things we've just deleted locally (prevents "ghost" items during backend lag)
        const visibleEvidence = (data.evidence || []).filter(file => !deletedSnapshots.has(file));

        if (visibleEvidence.length === 0) {
            gallery.innerHTML = `
                <div style="grid-column: 1 / -1; text-align: center; padding: 4rem; border: 2px dashed var(--bg-card-border); border-radius: 20px;" id="empty-state">
                    <i data-lucide="box" style="width: 48px; height: 48px; color: var(--text-dim); opacity: 0.3; margin-bottom: 1rem;"></i>
                    <p style="color: var(--text-dim);">NO THREAT LOGS RECORDED</p>
                </div>
            `;
            lucide.createIcons();
            return;
        }

        gallery.innerHTML = visibleEvidence.map(file => {
            const parts = file.split('_');
            const timeStr = parts[3] ? parts[3].split('.')[0] : '000000';
            const formattedTime = timeStr.replace(/(\d{2})(\d{2})(\d{2})/, '$1:$2:$3');

            return `
                <div class="snapshot-card" id="snap-${file}">
                    <img src="http://127.0.0.1:8001/evidence/${file}" alt="Evidence" onclick="window.open('http://127.0.0.1:8001/evidence/${file}', '_blank')" style="cursor: pointer;">
                    
                    <button class="delete-btn badge" data-filename="${file}" style="position: absolute; top: 0.75rem; right: 0.75rem; background: rgba(239, 68, 68, 0.9); border: none; cursor: pointer; height: 28px; width: 28px; display: flex; align-items: center; justify-content: center; z-index: 10;">
                        <i data-lucide="trash-2" style="width: 14px; color: white; pointer-events: none;"></i>
                    </button>

                    <div style="position: absolute; bottom: 0; left: 0; right: 0; padding: 0.75rem; background: linear-gradient(transparent, rgba(0,0,0,0.9)); display: flex; justify-content: space-between; align-items: center; pointer-events: none;">
                        <span style="font-size: 0.65rem; font-weight: 800; color: #ef4444;">INCIDENT</span>
                        <span style="font-size: 0.7rem; font-weight: 600; color: #fff;">${formattedTime}</span>
                    </div>
                </div>
            `;
        }).join('');

        lucide.createIcons();
    } catch (e) { console.error("Gallery Sync Error"); }
}

async function deleteEvidence(filename, e) {
    if (e) { e.preventDefault(); e.stopPropagation(); }

    if (!confirm("Permanently remove this security record?")) return;

    // 1. Mark as deleted locally IMMEDIATELY
    deletedSnapshots.add(filename);

    // 2. Optimistic UI update
    const card = document.getElementById(`snap-${filename}`);
    if (card) {
        card.style.transition = 'all 0.4s cubic-bezier(0.4, 0, 0.2, 1)';
        card.style.opacity = '0';
        card.style.transform = 'scale(0.7) translateY(20px)';
        setTimeout(() => {
            if (card.parentNode) card.remove();
            updateEvidenceGallery();
        }, 400);
    }

    try {
        await fetch('http://127.0.0.1:8001/delete-evidence', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ filename })
        });
    } catch (err) {
        console.error("Delete request failed:", err);
    }
}

// --- PURGE LOGIC ---
async function deleteAllEvidence() {
    if (!confirm("Erase all security snapshots? This action is irreversible.")) return;

    isPurging = true;

    // Clear UI instantly
    const gallery = document.getElementById('evidence-gallery');
    gallery.style.opacity = '0.3';

    try {
        await fetch('http://127.0.0.1:8001/delete-all-evidence?confirm=true&t=' + Date.now());
        deletedSnapshots.clear();
    } finally {
        setTimeout(() => {
            isPurging = false;
            gallery.style.opacity = '1';
            updateEvidenceGallery();
        }, 1000); // Give backend a moment to finish FS ops
    }
}

// --- CORE UTILS ---
const ADMIN_PASSWORD = ""; // TODO: Set your admin password here (do NOT commit real passwords to GitHub)

function validateAdmin() {
    const pass = document.getElementById('admin-password').value;
    if (pass === ADMIN_PASSWORD) {
        document.getElementById('admin-login-section').style.display = 'none';
        document.getElementById('admin-panel').style.display = 'flex';
        lucide.createIcons();
    } else {
        const err = document.getElementById('login-error');
        err.style.display = 'block';
        setTimeout(() => err.style.display = 'none', 3000);
    }
}

function logoutAdmin() {
    document.getElementById('admin-login-section').style.display = 'block';
    document.getElementById('admin-panel').style.display = 'none';
    document.getElementById('admin-password').value = '';
}

function updateSystemLimits() {
    CONFIG.SAFE_LIMIT = parseInt(document.getElementById('safe-limit-input').value) || 1;
    CONFIG.WARNING_LIMIT = parseInt(document.getElementById('warning-limit-input').value) || 2;
    updateBackendSettings();
}

function animateNumber(element, start, end, duration) {
    let startTime = null;
    function animation(currentTime) {
        if (!startTime) startTime = currentTime;
        const progress = Math.min((currentTime - startTime) / duration, 1);
        const value = Math.floor(progress * (end - start) + start);
        element.innerText = value;
        if (progress < 1) requestAnimationFrame(animation);
    }
    requestAnimationFrame(animation);
}

async function simulateStep() {
    try {
        let totalCount = 0;
        let anyDanger = false;

        for (const id of cameraIds) {
            const res = await fetch(`http://127.0.0.1:8001/crowd-data/${id}`);
            if (res.ok) {
                const data = await res.json();
                totalCount += data.crowd_count;
                if (data.status === 'DANGER') anyDanger = true;
            }
        }

        updateDashboard(totalCount);
        if (anyDanger || Math.random() > 0.98) updateEvidenceGallery();
    } catch (e) {
        statusTextEl.innerText = "OFFLINE";
    }
}

function toggleMonitoring(state) {
    if (state) {
        simulateStep();
        monitorInterval = setInterval(simulateStep, CONFIG.UPDATE_INTERVAL);
    } else {
        clearInterval(monitorInterval);
    }
}

// Global variable to prevent garbage collection of the speech object
let currentUtterance = null;

function handleDangerAlerts() {
    const alerts = document.getElementById('alerts-toggle')?.checked;
    if (!alerts || window.speechSynthesis.speaking) return;

    currentUtterance = new SpeechSynthesisUtterance("Security Alert: System Capacity Exceeded");
    currentUtterance.rate = 0.9;
    window.speechSynthesis.speak(currentUtterance);
}

function testAudio() {
    // Force stop anything currently playing
    window.speechSynthesis.cancel();
    currentUtterance = new SpeechSynthesisUtterance("Audio system operational");
    window.speechSynthesis.speak(currentUtterance);
}

async function updateBackendSettings() {
    const settings = {
        heatmap: document.getElementById('heatmap-toggle')?.checked,
        privacy: document.getElementById('privacy-toggle')?.checked,
        alerts: document.getElementById('alerts-toggle')?.checked,
        dijkstra: document.getElementById('dijkstra-toggle')?.checked,
        safe_limit: parseInt(document.getElementById('safe-limit-input')?.value),
        warning_limit: parseInt(document.getElementById('warning-limit-input')?.value),
        admin_mobile: document.getElementById('admin-mobile-input')?.value
    };
    cameraIds.forEach(id => {
        fetch('http://127.0.0.1:8001/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ...settings, cam_id: id })
        });
    });
}

document.addEventListener('DOMContentLoaded', () => {
    initChart();
    updateEvidenceGallery();
    toggleMonitoring(true);

    // 1. Clear All Bind
    document.getElementById('clear-all-btn')?.addEventListener('click', deleteAllEvidence);

    // 2. Individual Delete Delegation (More robust for dynamic content)
    document.getElementById('evidence-gallery').addEventListener('click', (e) => {
        const btn = e.target.closest('.delete-btn');
        if (btn) {
            const filename = btn.getAttribute('data-filename');
            deleteEvidence(filename, e);
        }
    });

    // 3. Load existing mobile number from backend
    fetch('http://127.0.0.1:8001/crowd-data/0')
        .then(res => res.json())
        .then(data => {
            if (data.admin_mobile) {
                const input = document.getElementById('admin-mobile-input');
                if (input) input.value = data.admin_mobile;
            }
            if (data.safe_limit) {
                const input = document.getElementById('safe-limit-input');
                if (input) {
                    input.value = data.safe_limit;
                    CONFIG.SAFE_LIMIT = data.safe_limit;
                }
            }
            if (data.warning_limit) {
                const input = document.getElementById('warning-limit-input');
                if (input) {
                    input.value = data.warning_limit;
                    CONFIG.WARNING_LIMIT = data.warning_limit;
                }
            }
        });

    // Version Check
    console.log("🚀 [SYSTEM] Dual-Cam Intelligence Engine V4.0 Online");
});
