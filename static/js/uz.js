/**
 * Uzbek Latin alphabet helpers (2026 spelling: ö ğ ş ç, no "ng" letter).
 *
 * Media files in static/img keep their original names (sh.png, o'.png, To'rt.mp4…),
 * so letters and words are mapped back to the old spelling only when a URL is built.
 */
(function () {
    const OLD = { 'ş': 'sh', 'Ş': 'Sh', 'ç': 'ch', 'Ç': 'Ch', 'ö': "o'", 'Ö': "O'", 'ğ': "g'", 'Ğ': "G'" };
    const NEW = { sh: 'ş', ch: 'ç', "o'": 'ö', "g'": 'ğ' };
    // The file system in production is case-sensitive; these few names are capitalised
    const CAPITALISED = ['Lavlagi', "No'xat", 'Rediska', 'Tarvuz'];

    /** Old spelling, e.g. "şolğom" → "sholg'om" */
    const toOld = text => text.replace(/[şŞçÇöÖğĞ]/g, c => OLD[c]);

    /** New spelling; text may use either one, with any kind of apostrophe */
    const toNew = text => text
        .normalize('NFC')
        .replace(/[\u2018\u2019\u02BB\u02BC`\u00B4]/g, "'")
        .replace(/sh|ch|[og]'/gi, m => {
            const c = NEW[m.toLowerCase()];
            return m[0] === m[0].toLowerCase() ? c : c.toUpperCase();
        });

    const url = (dir, name, ext) => `/static/img/${dir}/${encodeURIComponent(name)}.${ext}`;

    window.Uz = {
        toOld,
        toNew,
        /** Lower-case letters of a text, without spaces, digits and punctuation */
        letters: text => toNew(text).toLowerCase().match(/[a-zşçöğ]/g) || [],
        signImage: letter => url('alphabet', toOld(letter.toLowerCase()), 'png'),
        signVideo: letter => url('pron', toOld(letter), 'mp4'),
        letterImage: letter => url('img_letter', toOld(letter.toLowerCase()), 'png'),
        wordImage: word => url('img_words', toOld(word.toLowerCase()).replace(/ /g, '_'), 'png'),
        wordVideo: word => {
            const name = toOld(word);
            return url('pron_words', CAPITALISED.includes(name) ? name : name.toLowerCase(), 'mp4');
        },
    };
})();
