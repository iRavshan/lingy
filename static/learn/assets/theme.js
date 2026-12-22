// ===== UzSL Learn Theme Toggle =====
(function() {
    const STORAGE_KEY = 'uzsl_theme';

    function getPreferred() {
        const saved = localStorage.getItem(STORAGE_KEY);
        if (saved) return saved;
        return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
    }

    function applyTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem(STORAGE_KEY, theme);

        // Update all toggle buttons
        const btns = document.querySelectorAll('.theme-toggle');
        btns.forEach(btn => {
            btn.innerHTML = theme === 'dark'
                ? '<i class="fa-solid fa-sun"></i>'
                : '<i class="fa-solid fa-moon"></i>';
            btn.title = theme === 'dark' ? 'Yoruğ rejim' : 'Qoronği rejim';
        });
        // The item in the "Köproq" menu names the theme it switches to
        // (its sun and moon pictures are swapped by CSS)
        document.querySelectorAll('.theme-switch-item span').forEach(label => {
            label.textContent = theme === 'dark' ? 'Yoruğ rejim' : 'Qoronği rejim';
        });
    }

    // Apply on load (before paint)
    applyTheme(getPreferred());
    // This runs in <head>; set the toggle icons once the buttons exist
    document.addEventListener('DOMContentLoaded', () => applyTheme(getPreferred()));

    // Expose toggle function globally
    window.toggleLearnTheme = function() {
        const current = document.documentElement.getAttribute('data-theme') || 'dark';
        applyTheme(current === 'dark' ? 'light' : 'dark');
    };
})();
