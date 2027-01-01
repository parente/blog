(function() {
    const media = window.matchMedia('(prefers-color-scheme: dark)');

    function isDark() {
        const explicit = document.documentElement.dataset.theme;
        return explicit ? explicit === 'dark' : media.matches;
    }

    function updateUtterancesTheme(dark) {
        const theme = dark ? 'github-dark' : 'github-light';
        const iframe = document.querySelector('.utterances-frame');
        // Reload the iframe to change the theme to match. Utterances supports a 'set-theme'
        // postMessage. However, tracking if the iframe has been added to the page by the initial
        // script in order to listen for whether the iframe has loaded lazily or not yet to decide
        // whether to postMessage or to update src involves more JS than I care to maintain for
        // this edge case. I accept the brief flicker of the iframe reloading.
        if (iframe) {
            const url = new URL(iframe.src);
            const searchParams = new URLSearchParams(url.search);
            searchParams.set('theme', theme);
            url.search = searchParams.toString();
            iframe.src = url.toString();
        }
    }

    // Configure script dynamically so the theme can be set based on user or system preference
    const utterancesScript = document.createElement('script');
    utterancesScript.src = 'https://utteranc.es/client.js';
    utterancesScript.setAttribute('repo', 'parente/blog');
    utterancesScript.setAttribute('issue-term', "[${page['slug']}]");
    utterancesScript.setAttribute('crossorigin', 'anonymous');
    utterancesScript.setAttribute('async', '');
    utterancesScript.setAttribute('theme', isDark() ? 'github-dark' : 'github-light');
    // Insert the configured script into the DOM
    document.getElementById('userComments').appendChild(utterancesScript);

    // Listen for system color scheme changes (when no explicit override is set)
    media.addEventListener('change', () => {
        if (!document.documentElement.dataset.theme) {
            updateUtterancesTheme(media.matches);
        }
    });

    // Listen for manual theme toggle changes
    window.addEventListener('themechange', e => {
        updateUtterancesTheme(Boolean(e.detail && e.detail.dark));
    });
})();