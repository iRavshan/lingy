/**
 * Lesson progress of the website.
 *
 * Signed in: the account is the only source of truth (the same data the mobile app
 * shows). The page carries it as JSON, see templates/partials/progress.html.
 * Guest: kept in localStorage and moved to the account after signing in.
 *   uzsl_completed_lessons  ids of every lesson ever finished
 *   uzsl_total_xp           collected XP
 *   uzsl_daily              { date, lessons, rewarded } — starts over every day
 *   uzsl_pending            results that could not be sent yet (signed in, no internet)
 *   uzsl_hearts             { count, since } — a guest's hearts
 *
 * Hearts are shared by all lessons: a wrong answer costs one, and one comes back every
 * 30 minutes (same rules as apps/api/hearts.py).
 */
(function () {
    const API = '/api/v1/';
    // A guest's daily task comes from the answer to "Kuniga qança vaqt ajratmoqçisiz?"
    const GUEST_TARGET = Number(document.querySelector('meta[name="guest-daily-target"]')?.content) || 3;
    const DAILY_XP = 20;
    const MAX_HEARTS = 5;
    const REFILL_MS = 30 * 60 * 1000;
    const GUEST_KEYS = ['uzsl_completed_lessons', 'uzsl_total_xp', 'uzsl_daily'];

    const el = document.getElementById('progress-data');
    const account = el ? JSON.parse(el.textContent) : null;

    const read = (key, fallback) => {
        try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
    };
    const write = (key, value) => localStorage.setItem(key, JSON.stringify(value));

    // ---- Guest ----
    // Local calendar day, not UTC: the task must reset at the learner's midnight
    const today = () => {
        const d = new Date();
        return `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`;
    };
    const guestDay = () => {
        const saved = read('uzsl_daily', null);
        return saved && saved.date === today() ? saved : { date: today(), lessons: [], rewarded: false };
    };
    const guestXp = () => Number(read('uzsl_total_xp', 0)) || 0;

    function finishGuest(id, xp) {
        const completed = read('uzsl_completed_lessons', []);
        const first = !completed.includes(id);
        const day = guestDay();
        if (first) write('uzsl_completed_lessons', [...completed, id]);
        if (!day.lessons.includes(id)) day.lessons.push(id);
        const bonus = !day.rewarded && day.lessons.length >= GUEST_TARGET ? DAILY_XP : 0;
        if (bonus) day.rewarded = true;
        write('uzsl_daily', day);
        write('uzsl_total_xp', guestXp() + (first ? xp : 0) + bonus);
        return { xp: first ? xp : 0, bonus };
    }

    // ---- Hearts ----
    // `since`: when the next heart started coming back (ms); null when full.
    // The account's state arrives as "seconds until the next heart", so the
    // learner's clock being wrong does not matter.
    let hearts = account
        ? { count: account.hearts.count, since: account.hearts.next_in === null ? null : Date.now() - (REFILL_MS - account.hearts.next_in * 1000) }
        : read('uzsl_hearts', { count: MAX_HEARTS, since: null });

    function refillHearts() {
        if (hearts.count >= MAX_HEARTS || hearts.since === null) {
            hearts = { count: Math.min(hearts.count, MAX_HEARTS), since: hearts.count >= MAX_HEARTS ? null : Date.now() };
            return;
        }
        const gained = Math.floor((Date.now() - hearts.since) / REFILL_MS);
        if (gained > 0) {
            const count = Math.min(MAX_HEARTS, hearts.count + gained);
            hearts = { count, since: count >= MAX_HEARTS ? null : hearts.since + gained * REFILL_MS };
        }
    }
    function heartsState() {
        refillHearts();
        if (!account) write('uzsl_hearts', hearts);
        const nextIn = hearts.since === null ? null : Math.max(0, hearts.since + REFILL_MS - Date.now());
        return { count: hearts.count, max: MAX_HEARTS, nextIn };
    }

    // ---- Account ----
    // The cookie is newer than the page if the user has signed in again in another tab
    const csrf = () => document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] || el.dataset.csrf;

    async function post(path, body) {
        const res = await fetch(API + path, {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf() },
            body: JSON.stringify(body),
            signal: AbortSignal.timeout(8000),
        });
        if (!res.ok) throw Object.assign(new Error('HTTP ' + res.status), { status: res.status });
        return res.json();
    }
    // 400/404: the server will never accept it; anything else is worth another try
    const rejected = e => e.status === 400 || e.status === 404;

    /** Sends what is still only in this browser. Returns true if the account has changed. */
    async function sync() {
        let changed = false;

        const completed = read('uzsl_completed_lessons', []);
        if (Array.isArray(completed) && completed.length) {
            try {
                await post('me/progress/import/', {
                    completed_lessons: completed.map(String),
                    today: guestDay().lessons.map(String),
                    total_xp: Math.max(0, Math.round(guestXp())),
                });
                GUEST_KEYS.forEach(key => localStorage.removeItem(key));
                changed = true;
            } catch (e) { console.warn('Progress import:', e.message); }
        }

        for (const item of read('uzsl_pending', []).filter(p => p.user === account.user)) {
            let done = true;
            try { await post(`lessons/${item.id}/complete/`, item.result); changed = true; }
            catch (e) { done = rejected(e) || e.status === 403; }
            if (!done) break;
            write('uzsl_pending', read('uzsl_pending', []).filter(p => p.key !== item.key));
        }
        return changed;
    }
    const synced = account ? sync() : Promise.resolve(false);

    async function finishAccount(id, xp, result) {
        await synced;
        try {
            const res = await post(`lessons/${id}/complete/`, result);
            return { xp: res.xp_earned, bonus: res.daily_bonus };
        } catch (e) {
            if (rejected(e) || e.status === 403) return { xp: 0, bonus: 0, error: "Natija saqlanmadi" };
            const item = { key: `${Date.now()}`, user: account.user, id, result };
            write('uzsl_pending', [...read('uzsl_pending', []), item]);
            return { xp, bonus: 0, error: "Aloqa yöq — natija keyinroq saqlanadi" };
        }
    }

    window.Progress = {
        completed: () => account ? account.completed : read('uzsl_completed_lessons', []),
        xp: () => account ? account.total_xp : guestXp(),
        /** { count, max, nextIn } — nextIn: ms until the next heart, null when full */
        hearts: heartsState,
        /** A wrong answer. Returns the hearts left. */
        loseHeart() {
            const state = heartsState();
            if (state.count > 0) {
                hearts = { count: state.count - 1, since: state.count >= MAX_HEARTS ? Date.now() : hearts.since };
                if (!account) write('uzsl_hearts', hearts);
            }
            if (account) {
                // keepalive: the request survives leaving the page right after the answer
                fetch(API + 'me/hearts/lose/', {
                    method: 'POST', credentials: 'same-origin', keepalive: true,
                    headers: { 'X-CSRFToken': csrf() },
                }).catch(() => {});
            }
            return hearts.count;
        },
        /** "Yangi yurak 25 daqiqadan keyin" */
        nextHeartText() {
            const { nextIn } = heartsState();
            if (nextIn === null) return 'Yuraklar töla';
            const min = Math.max(1, Math.ceil(nextIn / 60000));
            return `Yangi yurak ${min} daqiqadan keyin`;
        },
        /** Different lessons finished today and how many are needed */
        daily: () => account
            ? { done: account.daily_done, target: account.daily_target }
            : { done: guestDay().lessons.length, target: GUEST_TARGET },
        /**
         * Call when a lesson is passed. `xp` is its full reward; the account's XP is
         * calculated on the server. Resolves to a text for the finish screen.
         */
        async finish(id, xp, result) {
            const r = await (account ? finishAccount(id, xp, result) : finishGuest(id, xp));
            if (r.error) return r.error;
            const parts = [];
            if (r.xp) parts.push(`+${r.xp} XP`);
            if (r.bonus) parts.push(`+${r.bonus} XP kunlik vazifa uçun`);
            return parts.join(', ') || 'Dars takrorlandi';
        },
    };

    // Show what has just been moved to the account (never interrupt a running lesson)
    synced.then(changed => {
        if (changed && !location.pathname.startsWith('/learn/lesson/')) location.reload();
    });
})();
