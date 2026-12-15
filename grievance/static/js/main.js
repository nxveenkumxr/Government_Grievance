/**
 * CivicResolve — Main JavaScript
 * Pure Vanilla JS — No jQuery, No Framework
 */

// ============================================================
// DOM Ready
// ============================================================
document.addEventListener('DOMContentLoaded', function () {
    initNavbar();
    initSidebar();
    initAlerts();
    initToastContainer();
    initDropdowns();
    initModals();
    markActiveSidebarLink();
    initPasswordToggles();
    initCharCounters();
    initFileUploads();
    initTableSearch();
    initTableSort();
    initFilterBars();
    autoShowDjangoMessages();
    initThemeToggle();
    initCountUpMetrics();
    initScrollReveal();
    initButtonRipples();
    initFormSubmitLoaders();
    initScrollTopButton();
    initRealtimePortalSocket();
});

// ============================================================
// NAVBAR — User menu dropdown
// ============================================================
function initNavbar() {
    const userMenu = document.querySelector('.user-menu');
    if (!userMenu) return;
    const trigger = userMenu.querySelector('.user-menu-trigger');
    const menu = userMenu.querySelector('.dropdown-menu');
    if (!trigger || !menu) return;

    trigger.addEventListener('click', function (e) {
        e.stopPropagation();
        const isOpen = userMenu.classList.toggle('open');
        menu.classList.toggle('open', isOpen);
        trigger.setAttribute('aria-expanded', isOpen);
    });

    document.addEventListener('click', function () {
        userMenu.classList.remove('open');
        menu.classList.remove('open');
        trigger.setAttribute('aria-expanded', false);
    });

    menu.addEventListener('click', function (e) { e.stopPropagation(); });
}

// ============================================================
// SIDEBAR — Toggle for mobile/desktop
// ============================================================
function initSidebar() {
    const sidebar = document.querySelector('.portal-sidebar');
    const toggleBtn = document.querySelector('.sidebar-toggle-btn');
    const overlay = document.querySelector('.sidebar-overlay');
    if (!sidebar) return;

    function openSidebar() {
        sidebar.classList.add('mobile-open');
        if (overlay) overlay.classList.add('visible');
        document.body.style.overflow = 'hidden';
    }
    function closeSidebar() {
        sidebar.classList.remove('mobile-open');
        if (overlay) overlay.classList.remove('visible');
        document.body.style.overflow = '';
    }

    if (toggleBtn) {
        toggleBtn.addEventListener('click', function () {
            if (sidebar.classList.contains('mobile-open')) closeSidebar();
            else openSidebar();
        });
    }
    if (overlay) {
        overlay.addEventListener('click', closeSidebar);
    }

    // Close sidebar on resize to desktop
    window.addEventListener('resize', function () {
        if (window.innerWidth > 768) closeSidebar();
    });
}

// ============================================================
// ACTIVE SIDEBAR LINK — Highlight current page
// ============================================================
function markActiveSidebarLink() {
    const currentPath = window.location.pathname;
    const links = document.querySelectorAll('.sidebar-link');
    links.forEach(function (link) {
        const href = link.getAttribute('href');
        if (href && href !== '#' && currentPath.startsWith(href)) {
            link.classList.add('active');
        }
    });
}

// ============================================================
// ALERTS — Auto-dismiss with close button
// ============================================================
function initAlerts() {
    document.querySelectorAll('.alert-close').forEach(function (btn) {
        btn.addEventListener('click', function () {
            const alert = btn.closest('.alert');
            if (alert) {
                alert.style.opacity = '0';
                alert.style.transform = 'translateY(-8px)';
                alert.style.transition = 'all .3s ease';
                setTimeout(function () { alert.remove(); }, 320);
            }
        });
    });

    // Auto-dismiss success alerts after 6 seconds
    document.querySelectorAll('.alert-success').forEach(function (alert) {
        setTimeout(function () {
            if (alert.parentNode) {
                alert.style.opacity = '0';
                alert.style.transform = 'translateY(-8px)';
                alert.style.transition = 'all .3s ease';
                setTimeout(function () { if (alert.parentNode) alert.remove(); }, 320);
            }
        }, 6000);
    });
}

// ============================================================
// AUTO SHOW DJANGO MESSAGES AS TOASTS
// ============================================================
function autoShowDjangoMessages() {
    // Django messages are shown inline; this converts extra ones to toasts if flagged
    const msgsContainer = document.querySelector('[data-toast-messages]');
    if (!msgsContainer) return;
    const items = msgsContainer.querySelectorAll('[data-toast]');
    items.forEach(function (item) {
        const msg = item.dataset.toast;
        const type = item.dataset.type || 'info';
        if (msg) showToast(msg, type);
    });
}

// ============================================================
// TOAST SYSTEM
// ============================================================
function initToastContainer() {
    if (!document.querySelector('.toast-container')) {
        const tc = document.createElement('div');
        tc.className = 'toast-container';
        tc.setAttribute('aria-live', 'polite');
        document.body.appendChild(tc);
    }
}

function showToast(message, type, duration) {
    duration = duration || 4000;
    const container = document.querySelector('.toast-container');
    if (!container) return;

    const icons = {
        success: '✓',
        danger: '✕',
        warning: '⚠',
        info: 'ℹ'
    };

    const toast = document.createElement('div');
    toast.className = 'toast toast-' + (type || 'info');
    toast.innerHTML = '<span class="toast-icon">' + (icons[type] || 'ℹ') + '</span><span>' + message + '</span>';
    container.appendChild(toast);

    setTimeout(function () {
        toast.classList.add('hiding');
        setTimeout(function () { if (toast.parentNode) toast.remove(); }, 320);
    }, duration);
}

// ============================================================
// DROPDOWNS — Generic dropdown system
// ============================================================
function initDropdowns() {
    document.querySelectorAll('[data-dropdown-toggle]').forEach(function (trigger) {
        const targetId = trigger.dataset.dropdownToggle;
        const menu = document.getElementById(targetId);
        if (!menu) return;

        trigger.addEventListener('click', function (e) {
            e.stopPropagation();
            const isOpen = menu.classList.toggle('open');
            trigger.setAttribute('aria-expanded', isOpen);
        });

        document.addEventListener('click', function () {
            menu.classList.remove('open');
            trigger.setAttribute('aria-expanded', false);
        });
        menu.addEventListener('click', function (e) { e.stopPropagation(); });
    });
}

// ============================================================
// MODALS
// ============================================================
function initModals() {
    document.querySelectorAll('[data-modal-open]').forEach(function (btn) {
        btn.addEventListener('click', function () {
            const modalId = btn.dataset.modalOpen;
            openModal(modalId);
        });
    });

    document.querySelectorAll('[data-modal-close]').forEach(function (btn) {
        btn.addEventListener('click', function () {
            const overlay = btn.closest('.modal-overlay');
            if (overlay) closeModal(overlay.id);
        });
    });

    document.querySelectorAll('.modal-overlay').forEach(function (overlay) {
        overlay.addEventListener('click', function (e) {
            if (e.target === overlay) closeModal(overlay.id);
        });
    });

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
            document.querySelectorAll('.modal-overlay.open').forEach(function (m) {
                closeModal(m.id);
            });
        }
    });
}

function openModal(id) {
    const overlay = document.getElementById(id);
    if (overlay) {
        overlay.classList.add('open');
        document.body.style.overflow = 'hidden';
        const firstFocusable = overlay.querySelector('button, input, select, textarea, a');
        if (firstFocusable) firstFocusable.focus();
    }
}

function closeModal(id) {
    const overlay = document.getElementById(id);
    if (overlay) {
        overlay.classList.remove('open');
        document.body.style.overflow = '';
    }
}

// ============================================================
// PASSWORD TOGGLES
// ============================================================
function initPasswordToggles() {
    document.querySelectorAll('.password-toggle').forEach(function (btn) {
        btn.addEventListener('click', function () {
            const wrapper = btn.closest('.password-wrapper');
            if (!wrapper) return;
            const input = wrapper.querySelector('input');
            if (!input) return;
            const isPassword = input.type === 'password';
            input.type = isPassword ? 'text' : 'password';
            btn.innerHTML = isPassword
                ? '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" fill="currentColor" viewBox="0 0 16 16"><path d="M13.359 11.238C15.06 9.72 16 8 16 8s-3-5.5-8-5.5a7.028 7.028 0 0 0-2.79.588l.77.771A5.944 5.944 0 0 1 8 3.5c2.12 0 3.879 1.168 5.168 2.457A13.134 13.134 0 0 1 14.828 8c-.058.087-.122.183-.195.288-.335.48-.83 1.12-1.465 1.755-.165.165-.337.328-.517.486l.708.709z"/><path d="M11.297 9.176a3.5 3.5 0 0 0-4.474-4.474l.823.823a2.5 2.5 0 0 1 2.829 2.829l.822.822zm-2.943 1.299.822.822a3.5 3.5 0 0 1-4.474-4.474l.823.823a2.5 2.5 0 0 0 2.829 2.829z"/><path d="M3.35 5.47c-.18.16-.353.322-.518.487A13.134 13.134 0 0 0 1.172 8l.195.288c.335.48.83 1.12 1.465 1.755C4.121 11.332 5.881 12.5 8 12.5c.716 0 1.39-.133 2.02-.36l.77.772A7.029 7.029 0 0 1 8 13.5C3 13.5 0 8 0 8s.939-1.721 2.641-3.238l.708.709zm10.296 8.884-12-12 .708-.708 12 12-.708.708z"/></svg>'
                : '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" fill="currentColor" viewBox="0 0 16 16"><path d="M16 8s-3-5.5-8-5.5S0 8 0 8s3 5.5 8 5.5S16 8 16 8zM1.173 8a13.133 13.133 0 0 1 1.66-2.043C4.12 4.668 5.88 3.5 8 3.5c2.12 0 3.879 1.168 5.168 2.457A13.133 13.133 0 0 1 14.828 8c-.058.087-.122.183-.195.288-.335.48-.83 1.12-1.465 1.755C11.879 11.332 10.119 12.5 8 12.5c-2.12 0-3.879-1.168-5.168-2.457A13.134 13.134 0 0 1 1.172 8z"/><path d="M8 5.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5zM4.5 8a3.5 3.5 0 1 1 7 0 3.5 3.5 0 0 1-7 0z"/></svg>';
        });
    });
}

// ============================================================
// CHARACTER COUNTERS
// ============================================================
function initCharCounters() {
    document.querySelectorAll('[data-char-counter]').forEach(function (input) {
        const targetId = input.dataset.charCounter;
        const maxLen = parseInt(input.dataset.maxLength || input.maxLength || 1000);
        const counter = document.getElementById(targetId);
        if (!counter) return;

        function updateCount() {
            const remaining = maxLen - input.value.length;
            counter.textContent = remaining + ' characters remaining';
            counter.className = 'char-counter';
            if (remaining < 50) counter.classList.add('warning');
            if (remaining < 0) counter.classList.add('over');
        }
        input.addEventListener('input', updateCount);
        updateCount();
    });
}

// ============================================================
// FILE UPLOADS — Drag & drop styling
// ============================================================
function initFileUploads() {
    document.querySelectorAll('.file-upload-zone').forEach(function (zone) {
        const input = zone.querySelector('input[type=file]');
        const label = zone.querySelector('.file-upload-label');
        if (!input) return;

        zone.addEventListener('dragover', function (e) {
            e.preventDefault();
            zone.classList.add('drag-over');
        });
        zone.addEventListener('dragleave', function () {
            zone.classList.remove('drag-over');
        });
        zone.addEventListener('drop', function (e) {
            e.preventDefault();
            zone.classList.remove('drag-over');
            if (e.dataTransfer.files.length) {
                input.files = e.dataTransfer.files;
                updateFileLabel(label, e.dataTransfer.files);
            }
        });
        input.addEventListener('change', function () {
            updateFileLabel(label, input.files);
        });
    });
}

function updateFileLabel(label, files) {
    if (!label || !files || !files.length) return;
    if (files.length === 1) {
        label.textContent = files[0].name;
    } else {
        label.textContent = files.length + ' files selected';
    }
}

// ============================================================
// TABLE SEARCH — Live client-side search
// ============================================================
function initTableSearch() {
    document.querySelectorAll('[data-table-search]').forEach(function (input) {
        const tableId = input.dataset.tableSearch;
        const table = document.getElementById(tableId);
        if (!table) return;
        const tbody = table.querySelector('tbody');
        if (!tbody) return;

        input.addEventListener('input', function () {
            const query = input.value.toLowerCase().trim();
            const rows = tbody.querySelectorAll('tr');
            let visibleCount = 0;
            rows.forEach(function (row) {
                const text = row.textContent.toLowerCase();
                const visible = !query || text.includes(query);
                row.style.display = visible ? '' : 'none';
                if (visible) visibleCount++;
            });

            // Update count display if exists
            const countEl = document.querySelector('[data-table-count="' + tableId + '"]');
            if (countEl) countEl.textContent = visibleCount + ' records';
        });
    });
}

// ============================================================
// TABLE SORT
// ============================================================
function initTableSort() {
    document.querySelectorAll('th[data-sort]').forEach(function (th) {
        th.style.cursor = 'pointer';
        th.addEventListener('click', function () {
            const table = th.closest('table');
            if (!table) return;
            const tbody = table.querySelector('tbody');
            if (!tbody) return;
            const col = parseInt(th.dataset.sort);
            const isAsc = th.dataset.sortDir !== 'asc';
            th.dataset.sortDir = isAsc ? 'asc' : 'desc';

            // Reset other headers
            table.querySelectorAll('th[data-sort]').forEach(function (h) {
                if (h !== th) delete h.dataset.sortDir;
            });

            const rows = Array.from(tbody.querySelectorAll('tr'));
            rows.sort(function (a, b) {
                const aText = (a.cells[col] ? a.cells[col].textContent.trim() : '').toLowerCase();
                const bText = (b.cells[col] ? b.cells[col].textContent.trim() : '').toLowerCase();
                return isAsc ? aText.localeCompare(bText) : bText.localeCompare(aText);
            });
            rows.forEach(function (row) { tbody.appendChild(row); });
        });
    });
}

// ============================================================
// FILTER BARS — Client-side filtering
// ============================================================
function initFilterBars() {
    document.querySelectorAll('[data-filter-target]').forEach(function (select) {
        const tableId = select.dataset.filterTarget;
        const colIndex = parseInt(select.dataset.filterCol);
        const table = document.getElementById(tableId);
        if (!table) return;
        const tbody = table.querySelector('tbody');
        if (!tbody) return;

        select.addEventListener('change', function () {
            const value = select.value.toLowerCase().trim();
            const rows = tbody.querySelectorAll('tr');
            rows.forEach(function (row) {
                if (!value) {
                    row.style.display = '';
                    return;
                }
                const cell = row.cells[colIndex];
                const text = cell ? cell.textContent.toLowerCase().trim() : '';
                row.style.display = text.includes(value) ? '' : 'none';
            });
            runAllFilters(tableId);
        });
    });
}

function runAllFilters(tableId) {
    const table = document.getElementById(tableId);
    if (!table) return;
    const tbody = table.querySelector('tbody');
    if (!tbody) return;
    const filters = document.querySelectorAll('[data-filter-target="' + tableId + '"]');
    const rows = tbody.querySelectorAll('tr');

    rows.forEach(function (row) {
        let visible = true;
        filters.forEach(function (select) {
            const val = select.value.toLowerCase().trim();
            const col = parseInt(select.dataset.filterCol);
            if (!val) return;
            const cell = row.cells[col];
            const text = cell ? cell.textContent.toLowerCase().trim() : '';
            if (!text.includes(val)) visible = false;
        });
        row.style.display = visible ? '' : 'none';
    });
}

// ============================================================
// CONFIRMATION DIALOGS
// ============================================================
function confirmAction(message, callback) {
    const overlay = document.getElementById('confirm-modal');
    if (!overlay) {
        // Fallback to native confirm
        if (window.confirm(message)) callback();
        return;
    }
    const msgEl = overlay.querySelector('#confirm-modal-message');
    const confirmBtn = overlay.querySelector('#confirm-modal-confirm');
    if (msgEl) msgEl.textContent = message;

    openModal('confirm-modal');

    const newBtn = confirmBtn.cloneNode(true);
    confirmBtn.parentNode.replaceChild(newBtn, confirmBtn);
    newBtn.addEventListener('click', function () {
        closeModal('confirm-modal');
        callback();
    });
}

// Attach confirmation to forms with data-confirm
document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('[data-confirm]').forEach(function (el) {
        el.addEventListener('click', function (e) {
            const msg = el.dataset.confirm || 'Are you sure?';
            if (!window.confirm(msg)) e.preventDefault();
        });
    });

    // Forms with data-confirm-submit
    document.querySelectorAll('form[data-confirm-submit]').forEach(function (form) {
        form.addEventListener('submit', function (e) {
            const msg = form.dataset.confirmSubmit;
            if (!window.confirm(msg)) e.preventDefault();
        });
    });
});

// ============================================================
// FORM VALIDATION HELPERS
// ============================================================
function validateForm(form) {
    let valid = true;
    form.querySelectorAll('[required]').forEach(function (field) {
        clearFieldError(field);
        if (!field.value.trim()) {
            showFieldError(field, 'This field is required.');
            valid = false;
        }
    });
    return valid;
}

function showFieldError(field, message) {
    field.classList.add('error');
    const existing = field.parentNode.querySelector('.form-error');
    if (existing) existing.remove();
    const err = document.createElement('div');
    err.className = 'form-error';
    err.innerHTML = '<span>⚠</span> ' + message;
    field.parentNode.insertBefore(err, field.nextSibling);
}

function clearFieldError(field) {
    field.classList.remove('error');
    const existing = field.parentNode.querySelector('.form-error');
    if (existing) existing.remove();
}

// ============================================================
// FORM SUBMIT LOADING STATE
// ============================================================
document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('form[data-loading]').forEach(function (form) {
        form.addEventListener('submit', function () {
            const btn = form.querySelector('[type=submit]');
            if (btn) {
                btn.disabled = true;
                const originalText = btn.innerHTML;
                btn.innerHTML = '<span class="spinner"></span> Processing...';
                btn.dataset.originalText = originalText;
            }
        });
    });
});

// ============================================================
// STEPPER / TIMELINE — Animate progress line
// ============================================================
document.addEventListener('DOMContentLoaded', function () {
    const stepper = document.querySelector('.stepper');
    if (!stepper) return;
    const steps = stepper.querySelectorAll('.stepper-step');
    const progressLine = stepper.querySelector('.stepper-progress-line');
    if (!progressLine || !steps.length) return;

    let completedCount = 0;
    steps.forEach(function (step) {
        if (step.classList.contains('completed')) completedCount++;
    });

    const totalGap = 80; // 10% each side = 80% total span
    const segmentWidth = completedCount > 0 ? (totalGap / (steps.length - 1)) * completedCount : 0;
    setTimeout(function () {
        progressLine.style.width = segmentWidth + '%';
    }, 100);
});

// ============================================================
// BACK BUTTON
// ============================================================
document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.js-back-btn').forEach(function (btn) {
        btn.addEventListener('click', function (e) {
            e.preventDefault();
            history.back();
        });
    });
});

// ============================================================
// STATUS COLOR CLASS helper
// ============================================================
function getStatusClass(status) {
    const map = {
        'pending': 'status-pending',
        'assigned': 'status-assigned',
        'in_progress': 'status-in_progress',
        'resolved': 'status-resolved',
        'rejected': 'status-rejected',
        'closed': 'status-closed'
    };
    return map[(status || '').toLowerCase()] || 'badge-neutral';
}

// ============================================================
// NOTIFICATION MARK READ
// ============================================================
document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.notif-item[data-mark-read-url]').forEach(function (item) {
        item.addEventListener('click', function () {
            const url = item.dataset.markReadUrl;
            if (!url) return;
            fetch(url, {
                method: 'POST',
                headers: { 'X-CSRFToken': getCookie('csrftoken') }
            }).then(function () {
                item.classList.remove('unread');
            }).catch(function () {});
        });
    });
});

// ============================================================
// CSRF TOKEN HELPER
// ============================================================
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// ============================================================
// EXPOSE GLOBALS
// ============================================================
window.CivicResolve = {
    showToast: showToast,
    openModal: openModal,
    closeModal: closeModal,
    confirmAction: confirmAction,
    validateForm: validateForm,
    getCookie: getCookie
};


// ============================================================
// THEME TOGGLE (Light / Dark Mode persisted in localStorage)
// ============================================================
function initThemeToggle() {
    const btn = document.getElementById('theme-toggle-btn');
    const root = document.documentElement;

    function syncIcon() {
        if (!btn) return;
        const isDark = root.getAttribute('data-theme') === 'dark';
        const icon = btn.querySelector('i');
        if (icon) {
            icon.className = isDark ? 'bi bi-sun-fill' : 'bi bi-moon-stars';
        }
        btn.setAttribute('aria-pressed', isDark ? 'true' : 'false');
    }

    syncIcon();
    if (!btn) return;

    btn.addEventListener('click', function () {
        const nextIsDark = root.getAttribute('data-theme') !== 'dark';
        if (nextIsDark) {
            root.setAttribute('data-theme', 'dark');
            try { localStorage.setItem('civic_theme', 'dark'); } catch (e) {}
        } else {
            root.removeAttribute('data-theme');
            try { localStorage.setItem('civic_theme', 'light'); } catch (e) {}
        }
        syncIcon();
    });
}

// ============================================================
// KPI METRIC COUNT-UP ANIMATION
// ============================================================
function initCountUpMetrics() {
    const counters = document.querySelectorAll('.metric-value, .stat-value, .kpi-number, [data-countup]');
    counters.forEach(function (el) {
        const raw = el.textContent.trim();
        const match = raw.match(/^(\d+)(%?)$/);
        if (!match) return;
        const target = parseInt(match[1], 10);
        const suffix = match[2] || '';
        if (!target || target <= 0) return;

        const duration = 600;
        const start = performance.now();
        el.textContent = '0' + suffix;

        function tick(now) {
            const elapsed = Math.min((now - start) / duration, 1);
            const eased = 1 - Math.pow(1 - elapsed, 3);
            el.textContent = Math.round(target * eased) + suffix;
            if (elapsed < 1) requestAnimationFrame(tick);
        }
        requestAnimationFrame(tick);
    });
}

// ============================================================
// SCROLL-REVEAL STAGGER ANIMATIONS
// ============================================================
function initScrollReveal() {
    const targets = document.querySelectorAll('.metric-card, .stat-card, .content-card, .info-block');
    if (!targets.length || !('IntersectionObserver' in window)) return;

    const observer = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
            if (entry.isIntersecting) {
                entry.target.classList.add('reveal-visible');
                observer.unobserve(entry.target);
            }
        });
    }, { threshold: 0.08 });

    targets.forEach(function (el, idx) {
        el.classList.add('reveal-ready');
        el.style.transitionDelay = Math.min(idx * 45, 240) + 'ms';
        observer.observe(el);
    });
}

// ============================================================
// BUTTON RIPPLE & DOUBLE-SUBMIT LOADING SPINNER
// ============================================================
function initButtonRipples() {
    document.addEventListener('click', function (e) {
        const btn = e.target.closest('.btn');
        if (!btn || btn.disabled) return;
        const rect = btn.getBoundingClientRect();
        const size = Math.max(rect.width, rect.height);
        const ink = document.createElement('span');
        ink.className = 'btn-ripple-ink';
        ink.style.width = ink.style.height = size + 'px';
        ink.style.left = (e.clientX - rect.left - size / 2) + 'px';
        ink.style.top = (e.clientY - rect.top - size / 2) + 'px';
        btn.appendChild(ink);
        setTimeout(function () { ink.remove(); }, 600);
    });
}

function initFormSubmitLoaders() {
    document.querySelectorAll('form').forEach(function (form) {
        if ((form.getAttribute('method') || 'get').toLowerCase() === 'get') return;
        form.addEventListener('submit', function () {
            const btn = form.querySelector('button[type="submit"], input[type="submit"]');
            if (!btn || btn.dataset.loadingBound === '1') return;
            btn.dataset.loadingBound = '1';
            setTimeout(function () {
                if (btn.tagName === 'BUTTON') {
                    btn.disabled = true;
                    btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1" role="status" aria-hidden="true"></span> Please wait...';
                }
            }, 0);
        });
    });
}

// ============================================================
// BACK TO TOP FLOATING BUTTON & OPTIONAL WS HOOK
// ============================================================
function initScrollTopButton() {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'back-to-top-btn';
    btn.setAttribute('aria-label', 'Back to top');
    btn.innerHTML = '<i class="bi bi-arrow-up" aria-hidden="true"></i>';
    document.body.appendChild(btn);

    window.addEventListener('scroll', function () {
        btn.classList.toggle('visible', window.scrollY > 280);
    }, { passive: true });

    btn.addEventListener('click', function () {
        window.scrollTo({ top: 0, behavior: 'smooth' });
    });
}

function initRealtimePortalSocket() {
    if (!window.CIVIC_WS_TOKEN) return;
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const ws = new WebSocket(proto + '//' + window.location.host + '/ws/updates/?token=' + encodeURIComponent(window.CIVIC_WS_TOKEN));
    ws.onmessage = function (ev) {
        try {
            const data = JSON.parse(ev.data);
            if (data.message && typeof showToast === 'function') {
                showToast(data.message, 'info');
            }
        } catch (e) {}
    };
}
