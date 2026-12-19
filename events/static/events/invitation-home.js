/* Trunemo landing: envelope scroll story, order-of-the-day track, sample guest book.
   Presentation only; it reads nothing from and sends nothing to the server. */
document.addEventListener("DOMContentLoaded", () => {
    const $ = (s, r = document) => r.querySelector(s);
    const $$ = (s, r = document) => [...r.querySelectorAll(s)];
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches || document.documentElement.classList.contains("reduce-motion");
    const hasGsap = !!(window.gsap && window.ScrollTrigger);

    /* round-table line art */
    const tableArt = $("[data-table-art]");
    if (tableArt) {
        let s = '<circle cx="120" cy="82" r="36"/><circle cx="120" cy="82" r="30"/><path d="M106 82h28"/>';
        for (let i = 0; i < 10; i++) {
            const a = i / 10 * Math.PI * 2;
            s += `<circle cx="${(120 + Math.cos(a) * 52).toFixed(1)}" cy="${(82 + Math.sin(a) * 52).toFixed(1)}" r="7"/>`;
        }
        tableArt.innerHTML = s;
    }

    /* header becomes solid once the invitation has opened */
    const header = $(".site-header");
    const solid = () => header && header.classList.toggle("solid", scrollY > innerHeight * (hasGsap && !reduce ? 2.6 : .6));
    addEventListener("scroll", solid, { passive: true });
    solid();

    /* sample guest book: search + method filter, total re-added */
    const ledger = $("#ledger");
    if (ledger) {
        const rows = $$("[data-row]", ledger), totalEl = $("[data-total]", ledger), search = $("[data-demo-search]", ledger);
        const template = ledger.dataset.totalTemplate || "";
        const locale = document.documentElement.lang === "ru" ? "ru-RU" : "en-US";
        let method = "";
        const fmt = n => template.replace(/\d[\d,\s  ]*\d|\d/, new Intl.NumberFormat(locale).format(n));
        const update = () => {
            const q = (search.value || "").trim().toLowerCase();
            let total = 0;
            rows.forEach(r => {
                const show = (!method || r.dataset.method === method) && (!q || r.textContent.toLowerCase().includes(q));
                r.hidden = !show;
                if (show) total += +r.dataset.amount;
            });
            totalEl.textContent = fmt(total);
        };
        search.addEventListener("input", update);
        $$(".chip", ledger).forEach(c => c.addEventListener("click", () => {
            method = c.dataset.method;
            $$(".chip", ledger).forEach(x => x.setAttribute("aria-pressed", String(x === c)));
            update();
        }));
        $$("[data-feature]").forEach(b => b.addEventListener("click", () => {
            ledger.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "center" });
            setTimeout(() => {
                const f = b.dataset.feature;
                if (f === "search") search.focus();
                if (f === "filter") $(".chip[data-method='transfer']", ledger).click();
                if (f === "export") $("[data-export-demo]", ledger).focus();
            }, 500);
        }));
    }

    if (!hasGsap || reduce) { $("#invite")?.classList.add("static"); return; }
    gsap.registerPlugin(ScrollTrigger);
    document.body.classList.remove("static-invitation");
    $("#invite")?.classList.remove("static");

    const drawable = paths => paths.forEach(p => {
        const L = p.getTotalLength ? p.getTotalLength() : 300;
        p.style.strokeDasharray = L; p.style.strokeDashoffset = L;
    });

    /* 1 · the envelope opens and its card becomes the page */
    const scene = $("#invite"), env = $("#env"), card = $("#card");
    const idle = gsap.to(env, { y: -10, rotate: -.6, duration: 3, ease: "sine.inOut", yoyo: true, repeat: -1 });
    gsap.timeline({
        scrollTrigger: {
            trigger: scene, start: "top top", end: "+=280%", scrub: 1, pin: true, anticipatePin: 1, invalidateOnRefresh: true,
            onUpdate: s => s.progress > .01 ? idle.pause() : idle.play(),
        },
    })
        .to("#scrollHint", { opacity: 0, duration: .3 }, 0)
        .to(".invite-line", { opacity: 0, y: -40, duration: .7 }, 0)
        .to(env, { y: 0, rotate: 0, duration: .3 }, 0)
        .to("#seal", { scale: .2, rotate: 70, opacity: 0, duration: .55, ease: "power2.in" }, .15)
        .to("#flap", { rotateX: 180, duration: 1, ease: "power1.inOut" }, .5)
        .set("#flap", { zIndex: 1 }, 1)
        .to(card, { yPercent: -62, duration: 1.2, ease: "power2.out" }, 1.35)
        .set(card, { zIndex: 10 }, 2.55)
        .to(["#envFront", "#envBack", "#flap", "#envShadow"], { y: () => innerHeight * .75, opacity: 0, duration: 1.1, ease: "power2.in" }, 2.55)
        .to(card, {
            left: () => -env.offsetLeft, top: () => -env.offsetTop,
            width: () => scene.clientWidth, height: () => scene.clientHeight,
            yPercent: 0, borderRadius: 0, duration: 1.5, ease: "power2.inOut",
        }, 2.7)
        .fromTo(".c-sprig", { opacity: 0, scale: .6 }, { opacity: 1, scale: 1, duration: .8, stagger: .15 }, 3.5)
        .to(".c-extra", { opacity: 1, y: 0, maxHeight: () => innerHeight * .6, duration: .7 }, 3.9)
        .to({}, { duration: .5 });

    /* 2 · the order of the day slides sideways; each card draws its picture */
    const mm = gsap.matchMedia();
    mm.add("(min-width: 821px)", () => {
        const track = $("#track"), cards = $$(".panel-card");
        const dist = () => Math.max(0, track.scrollWidth - innerWidth);
        const tl = gsap.timeline({ scrollTrigger: { trigger: "#how-it-works", start: "top top", end: () => "+=" + dist(), scrub: 1, pin: true, invalidateOnRefresh: true } });
        tl.to(track, { x: () => (document.dir === "rtl" ? 1 : -1) * dist(), ease: "none", duration: 1 }, 0);
        cards.forEach((c, i) => {
            const art = $$(".art :is(path, circle, rect)", c); drawable(art);
            tl.to(art, { strokeDashoffset: 0, ease: "none", duration: .22, stagger: .004 }, Math.max(0, i * .24 - .05));
            tl.fromTo(c, { rotate: i % 2 ? 2 : -2 }, { rotate: 0, ease: "none", duration: .25 }, Math.max(0, i * .24 - .1));
        });
    });
    mm.add("(max-width: 820px)", () => {
        $$(".panel-card").forEach(c => {
            const art = $$(".art :is(path, circle, rect)", c); drawable(art);
            gsap.to(art, { strokeDashoffset: 0, ease: "none", scrollTrigger: { trigger: c, start: "top 80%", end: "bottom 70%", scrub: true } });
        });
    });

    /* 3 · the guest-book page unfolds; 4 · the reply card lands on the table */
    gsap.fromTo("#ledger", { clipPath: "inset(0 0 100% 0)" }, { clipPath: "inset(0 0 0% 0)", ease: "none", scrollTrigger: { trigger: "#demo", start: "top 80%", end: "top 20%", scrub: true } });
    gsap.fromTo("#rsvp", { rotate: -7, y: 120, scale: .92 }, { rotate: 0, y: 0, scale: 1, ease: "none", scrollTrigger: { trigger: "#why", start: "top 95%", end: "center 60%", scrub: true } });
    gsap.fromTo(".reply .sprig", { opacity: 0 }, { opacity: 1, ease: "none", stagger: .1, scrollTrigger: { trigger: "#why", start: "top 80%", end: "center 55%", scrub: true } });

    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => ScrollTrigger.refresh());
});
