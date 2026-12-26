import { state, CONSTANTS } from './state.js';
import { toggleDarkMode, initTheme } from './theme.js';
import { enableAntiCheat } from './utils.js';
import { renderGrid, renderQuestion } from './ui.js';
import { endTest, autoSubmit } from './result.js';
import { initPackageDropdown } from './package.js';

initTheme();
initPackageDropdown();

window.toggleDarkMode  = toggleDarkMode;
window.startSimulation = startSimulation;
window.clearAppCache   = clearAppCache;
window.endTest         = endTest;
window.toggleNavGrid   = toggleNavGrid;

// ─── Sidebar nav toggle ───────────────────────────────────────────────────────
function toggleNavGrid() {
    const sidebar = document.getElementById('sidebar-nav');
    if (!sidebar) return;
    sidebar.classList.toggle('open');
}

async function startSimulation() {
    const name     = document.getElementById('participant-name').value.trim();
    const paketVal = document.getElementById('package-selection').value;
    const btnLogin = document.getElementById('btn-login');

    hideError();

    if (!name)     { showError('Silakan masukkan nama!'); return; }
    if (!paketVal) { showError('Silakan pilih paket soal!'); return; }

    btnLogin.disabled    = true;
    btnLogin.textContent = 'Memuat soal...';

    try {
        state.username           = name;
        state.currentPackagePath = paketVal;

        await loadRules();

        document.getElementById('login-screen').style.display = 'none';
        document.getElementById('app-container').style.display = 'flex';
        document.getElementById('display-name').innerText = name;

        await fetchQuestions(state.currentPackagePath);
    } catch (err) {
        console.error(err);
        showError('Gagal memuat soal. Cek koneksi dan path folder data.');
        document.getElementById('login-screen').style.display = 'flex';
        document.getElementById('app-container').style.display = 'none';
        resetBtn();
    }
}

async function loadRules() {
    try {
        const url = new URL('ambang_batas.json', window.location.href).href;
        const res = await fetch(url, { cache: 'no-store' });
        if (!res.ok) return;
        const rules = await res.json();

        if (Number.isFinite(Number(rules.durasi_menit)) && Number(rules.durasi_menit) > 0) {
            CONSTANTS.TEST_DURATION = Number(rules.durasi_menit) * 60;
        }

        for (const subtes of rules.subtes || []) {
            const pass = Number(subtes.ambang_batas);
            if (!Number.isFinite(pass)) continue;
            if (subtes.kode === 'TWK') CONSTANTS.PASS_TWK = pass;
            if (subtes.kode === 'TIU') CONSTANTS.PASS_TIU = pass;
            if (subtes.kode === 'TKP') CONSTANTS.PASS_TKP = pass;
        }
    } catch (err) {
        console.warn('Gagal memuat ambang_batas.json, memakai nilai default.', err);
    }
}

async function clearAppCache() {
    const btn = document.getElementById('btn-clear-cache');
    if (btn) {
        btn.disabled    = true;
        btn.textContent = 'Menghapus cache...';
    }

    try { localStorage.clear(); } catch (e) {}
    try { sessionStorage.clear(); } catch (e) {}

    if ('caches' in window) {
        try {
            const keys = await caches.keys();
            await Promise.all(keys.map(key => caches.delete(key)));
        } catch (e) {}
    }

    if ('serviceWorker' in navigator) {
        try {
            const regs = await navigator.serviceWorker.getRegistrations();
            await Promise.all(regs.map(reg => reg.unregister()));
        } catch (e) {}
    }

    // Muat ulang dengan alamat baru agar browser mengambil file terbaru.
    window.location.replace(window.location.pathname + '?v=' + Date.now());
}

function showError(msg) {
    const el = document.getElementById('login-error');
    el.textContent   = msg;
    el.style.display = 'block';
}
function hideError() {
    document.getElementById('login-error').style.display = 'none';
}
function resetBtn() {
    const btn = document.getElementById('btn-login');
    btn.disabled    = false;
    btn.textContent = 'Mulai Ujian';
}

async function fetchQuestions(packageFolder) {
    try {
        const currentUrl = window.location.href;
        const files      = ['twk.json', 'tiu.json', 'tkp.json'];

        const fetchPromises = files.map(async file => {
            const filePath = `${packageFolder}/${file}`;
            const url      = new URL(filePath, currentUrl).href;

            const res = await fetch(url, { cache: 'no-store' });
            if (!res.ok) throw new Error(`Gagal memuat ${filePath}`);

            return res.json();
        });

        const results   = await Promise.all(fetchPromises);
        state.questions = [...results[0], ...results[1], ...results[2]];
        state.questions.forEach((q, idx) => { q.info.id = idx + 1; });

        resetBtn();
        initTest();
    } catch (error) {
        console.error(error);
        document.getElementById('login-screen').style.display  = 'flex';
        document.getElementById('app-container').style.display = 'none';
        resetBtn();
        showError('Gagal memuat soal: ' + error.message);
    }
}

function initTest() {
    enableAntiCheat();
    renderGrid(handleLoadQuestion);
    handleLoadQuestion(0);
    startTimer(CONSTANTS.TEST_DURATION);
}

function startTimer(duration) {
    let timer     = duration;
    const display = document.getElementById('timer');

    state.timerInterval = setInterval(() => {
        let h = Math.floor(timer / 3600);
        let m = Math.floor((timer % 3600) / 60);
        let s = Math.floor(timer % 60);

        display.innerText = `${String(h).padStart(2,'0')}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`;

        if (--timer < 0) {
            clearInterval(state.timerInterval);
            autoSubmit();
        }
    }, 1000);
}

function handleLoadQuestion(index) {
    state.currentIdx = index;
    renderQuestion(handleSelectOption, handleToggleMark, handleNext, handlePrev);
}

function handleSelectOption(qId, key) {
    state.userAnswers[qId] = key;
    handleLoadQuestion(state.currentIdx);
}

function handleNext() {
    if (state.currentIdx < state.questions.length - 1) handleLoadQuestion(state.currentIdx + 1);
}
function handlePrev() {
    if (state.currentIdx > 0) handleLoadQuestion(state.currentIdx - 1);
}
function handleToggleMark() {
    const qId = state.questions[state.currentIdx].info.id;
    if (state.markedQuestions.has(qId)) state.markedQuestions.delete(qId);
    else state.markedQuestions.add(qId);
    handleLoadQuestion(state.currentIdx);
}
