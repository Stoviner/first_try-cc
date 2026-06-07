// ═══════════════════════════════════
// 🍅 Apple-Style Pomodoro — Logic
// ═══════════════════════════════════

// ── State ──
const CIRCUMFERENCE = 2 * Math.PI * 88; // ≈ 552.92
const MODES = {
  work:  { label: '专注', emoji: '🍅', minutes: 25, color: 'var(--work)' },
  short: { label: '短休', emoji: '☕', minutes: 5,  color: 'var(--short)' },
  long:  { label: '长休', emoji: '🌿', minutes: 15, color: 'var(--long)' },
};

let mode = 'work';
let timeLeft = MODES.work.minutes * 60;
let totalTime = timeLeft;
let running = false;
let timerId = null;
let sessionsDone = 0;
const LONG_INTERVAL = 4;

// ── DOM refs ──
const $ringFg      = document.getElementById('ringFg');
const $timeText    = document.getElementById('timeText');
const $statusText  = document.getElementById('statusText');
const $btnPlay     = document.getElementById('btnPlay');
const $modeLabel   = document.querySelector('.mode-label');
const $dotsRow     = document.getElementById('dotsRow');
const segBtns      = document.querySelectorAll('.seg-btn');

// ── Helpers ──
function fmt(sec) {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
}

function updateRing() {
  const offset = CIRCUMFERENCE * (1 - timeLeft / totalTime);
  $ringFg.style.strokeDashoffset = offset;
  $ringFg.style.stroke = MODES[mode].color;
}

function updateDisplay() {
  $timeText.textContent = fmt(timeLeft);
  updateRing();
}

function updateDots() {
  const dots = $dotsRow.querySelectorAll('.progress-dot');
  dots.forEach((dot, i) => {
    dot.classList.toggle('done', i < sessionsDone);
  });
}

// ── Timer ──
function tick() {
  if (!running) return;
  timeLeft--;
  updateDisplay();

  if (timeLeft <= 0) {
    finish();
  }
}

function start() {
  running = true;
  timerId = setInterval(tick, 1000);
  $btnPlay.classList.remove('paused');
  document.querySelector('#iconPlay').outerHTML =
    '<rect x="6" y="4" width="4" height="16" rx="1" fill="currentColor"/><rect x="14" y="4" width="4" height="16" rx="1" fill="currentColor"/>';
  $statusText.textContent = MODES[mode].label + '中...';
}

function pause() {
  running = false;
  clearInterval(timerId);
  timerId = null;
  $btnPlay.classList.add('paused');
  document.querySelector('#iconPlay').outerHTML =
    '<polygon points="5 3 19 12 5 21 5 3" fill="currentColor"/>';
  $statusText.textContent = '已暂停';
}

function toggle() {
  running ? pause() : start();
}

function reset() {
  pause();
  timeLeft = totalTime;
  updateDisplay();
  $statusText.textContent = '准备开始';
}

function skip() {
  pause();
  finish();
}

function finish() {
  pause();
  playChime();

  if (mode === 'work') {
    sessionsDone++;
    if (sessionsDone >= LONG_INTERVAL) {
      sessionsDone = 0;
      switchMode('long');
    } else {
      switchMode('short');
    }
  } else {
    switchMode('work');
  }
  updateDots();
}

function switchMode(newMode) {
  mode = newMode;
  timeLeft = MODES[mode].minutes * 60;
  totalTime = timeLeft;
  running = false;
  clearInterval(timerId);
  timerId = null;

  // Update UI
  const m = MODES[mode];
  $modeLabel.textContent = `${m.emoji} ${m.label}`;
  $statusText.textContent = '准备开始';
  $btnPlay.classList.add('paused');
  document.querySelector('#iconPlay').outerHTML =
    '<polygon points="5 3 19 12 5 21 5 3" fill="currentColor"/>';

  // Segmented control
  segBtns.forEach(btn => {
    btn.classList.toggle('active', btn.dataset.mode === mode);
  });

  // Ring color
  $ringFg.style.stroke = m.color;

  // Play button color
  $btnPlay.style.background = m.color;
  $btnPlay.style.boxShadow = `0 4px 16px ${m.color}55`;

  updateDisplay();
  updateDots();
}

// ── Sound (Web Audio API) ──
function playChime() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const notes = [523.25, 659.25, 783.99, 1046.5]; // C5 E5 G5 C6
    notes.forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.25, ctx.currentTime + i * 0.18);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + i * 0.18 + 0.5);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(ctx.currentTime + i * 0.18);
      osc.stop(ctx.currentTime + i * 0.18 + 0.5);
    });
  } catch(e) { /* mute */ }
}

// ── Window Controls ──
document.getElementById('btnClose').addEventListener('click', () => {
  window.close();
});

document.getElementById('btnMin').addEventListener('click', () => {
  // Electron 最小化由主进程处理，这里最小化到托盘
  document.body.style.opacity = '0';
  setTimeout(() => {
    // 通过 preload API 通知主进程隐藏窗口
    if (window.pomodoroAPI) {
      window.pomodoroAPI.toggleAlwaysOnTop(false);
    }
  }, 200);
});

let isPinned = false;
document.getElementById('btnPin').addEventListener('click', function() {
  isPinned = !isPinned;
  this.classList.toggle('pinned', isPinned);
  if (window.pomodoroAPI) {
    window.pomodoroAPI.toggleAlwaysOnTop(isPinned);
  }
});

// Theme toggle
let isDark = true;
document.body.classList.add('dark');
document.getElementById('btnTheme').addEventListener('click', () => {
  isDark = !isDark;
  document.body.classList.toggle('dark', isDark);
});

// Mode buttons
segBtns.forEach(btn => {
  btn.addEventListener('click', () => {
    switchMode(btn.dataset.mode);
  });
});

// Control buttons
document.getElementById('btnPlay').addEventListener('click', toggle);
document.getElementById('btnReset').addEventListener('click', reset);
document.getElementById('btnSkip').addEventListener('click', skip);

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {
  if (e.code === 'Space') {
    e.preventDefault();
    toggle();
  } else if (e.code === 'KeyR') {
    e.preventDefault();
    reset();
  }
});

// ── Init ──
switchMode('work');
updateDisplay();
updateDots();
