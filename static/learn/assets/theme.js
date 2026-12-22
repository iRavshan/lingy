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
        document.querySelectorAll('.theme-switch-item').forEach(item => {
            item.innerHTML = theme === 'dark'
                ? '<i class="fa-solid fa-sun"></i> <span>Yoruğ rejim</span>'
                : '<i class="fa-solid fa-moon"></i> <span>Qoronği rejim</span>';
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
