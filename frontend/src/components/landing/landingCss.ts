/** index.html theme CSS, scoped under .mi-landing (generated). */
const landingCss = `
*{margin:0;padding:0;box-sizing:border-box}
.mi-landing :root{--ink:#0b0b0b;--muted:#6f6f6f;--line:#e9e9e9;--blue:#167dff;--sky:#29b6ff;--orange:#ff9f0a}
.mi-landing html{scroll-behavior:smooth}
/* Lenis smooth scroll */
.mi-landing html.lenis, .mi-landing html.lenis body{height:auto}
.mi-landing .lenis.lenis-smooth{scroll-behavior:auto !important}
.mi-landing .lenis.lenis-smooth [data-lenis-prevent]{overscroll-behavior:contain}
.mi-landing .lenis.lenis-stopped{overflow:clip}
.mi-landing .lenis.lenis-smooth iframe{pointer-events:none}
.mi-landing body{font-family:'Inter',-apple-system,'Segoe UI',Roboto,Arial,sans-serif;background:#efefef;color:var(--ink);overflow-x:hidden;width:100%}
.mi-landing a{color:inherit;text-decoration:none}button{font-family:inherit;cursor:pointer}
/* FULL BLEED - no side gaps */
.mi-landing .wrap{width:100%;margin:0;background:#efefef}
/* NAV */
.mi-landing .nav{width:100%;background:#fff;display:flex;align-items:center;justify-content:space-between;padding:18px 42px;border-bottom:1px solid #eee;position:sticky;top:0;z-index:100}
.mi-landing .logo{display:flex;align-items:center;gap:10px;font-weight:700;font-size:22px;letter-spacing:-.02em}
.mi-landing .dots4{display:grid;grid-template-columns:1fr 1fr;gap:3px;width:24px;height:24px}.dots4 i{width:10px;height:10px;border-radius:50%;background:#111;display:block}.dots4 i:first-child{background:var(--sky)}
.mi-landing .trimark{--d:10px;--g:3px;display:inline-flex;flex-direction:column;align-items:center;gap:var(--g);vertical-align:middle}
.mi-landing .trimark i{width:var(--d);height:var(--d);border-radius:50%;background:#111;display:block}
.mi-landing .trimark i:first-child{background:var(--sky)}
.mi-landing .trimark .tr{display:flex;gap:var(--g)}
.mi-landing .nav-links{display:flex;gap:38px;font-size:14.5px}
.mi-landing .nav-right{display:flex;align-items:center;gap:18px;font-size:14.5px}
.mi-landing .btn-outline{border:1px solid #c9d3e0;border-radius:10px;padding:10px 20px;background:#fff}
.mi-landing .btn-blue{background:var(--blue);color:#fff;border:0;border-radius:12px;padding:15px 34px;font-size:15px;font-weight:500;box-shadow:0 12px 26px rgba(22,125,255,.35)}
.mi-landing .hamb{display:none;border:1px solid #ddd;background:#fff;border-radius:10px;padding:8px 12px}
/* HERO */
.mi-landing .hero{width:100%;background:#fff;padding:14px 14px 0;height:100vh;position:relative;overflow:hidden}
.mi-landing .hero, .mi-landing .wrap{width:100vw !important;max-width:100vw !important}
.mi-landing .hero{padding-top:0 !important;margin-top:0 !important;top:0 !important;left:0 !important}
.mi-landing .pin-spacer{margin:0 !important;padding-top:0 !important;top:0 !important}
/* ---- PROCESS SHOWCASE (pinned orbit carousel, light) ---- */
.mi-landing .process-showcase{position:relative;height:100vh;background:#fff;color:#111}
.mi-landing .ps-pin{position:relative;height:100vh;display:flex;flex-direction:column;overflow:hidden}
.mi-landing .ps-head{text-align:center;padding:30px 24px 0;max-width:720px;margin:0 auto}
.mi-landing .ps-head h2{font-size:clamp(30px,3.6vw,48px);letter-spacing:-.03em;line-height:1.08}
.mi-landing .ps-head p{color:#666;font-size:15px;margin-top:12px}
.mi-landing .ps-grid{max-width:1200px;height:100%;flex:1;min-height:0;margin:0 auto;display:flex;align-items:center;justify-content:space-between;padding:0 0 0 40px;box-sizing:border-box;overflow:visible;gap:40px;width:100%}
.mi-landing .ps-atmo{position:absolute;inset:0;pointer-events:none;z-index:0}
.mi-landing .ps-atmo i{position:absolute;display:block;border-radius:50%}
.mi-landing .ps-atmo i:first-child{width:640px;height:640px;right:-180px;top:-120px;background:radial-gradient(circle,rgba(22,125,255,.10),transparent 65%)}
.mi-landing .ps-atmo i:last-child{width:520px;height:520px;left:-160px;bottom:-140px;background:radial-gradient(circle,rgba(20,20,40,.06),transparent 65%)}
.mi-landing .ps-left{flex:0 0 40%;max-width:440px;position:relative;min-height:360px}
.mi-landing .ps-text{position:absolute;left:0;top:0;width:100%}
.mi-landing .ps-text h2{font-size:clamp(28px,3vw,42px);letter-spacing:-.03em;line-height:1.1;margin:16px 0 14px}
.mi-landing .ps-text p.body{font-size:15px;line-height:1.65;color:#555}
.mi-landing .ps-stat{margin-top:20px;font-size:15px;line-height:1.6;color:#444}
.mi-landing .ps-stat b{color:#111}
.mi-landing .ps-stage{flex:0 0 60%;perspective:1400px;height:68vh;min-height:440px;position:relative;display:flex;align-items:center;justify-content:flex-end;min-width:0;overflow:visible}
.mi-landing .ps-tilt{position:relative;width:100%;height:100%;transform:rotateY(-8deg);transform-style:preserve-3d}
.mi-landing .ps-card{position:absolute;left:2%;top:50%;width:min(920px,60vw);aspect-ratio:16/10;max-height:68vh;background:#fff;border:1px solid rgba(0,0,0,.08);border-radius:24px;overflow:hidden;box-shadow:0 30px 80px rgba(0,0,0,.12)}
.mi-landing .ps-card img{width:100%;height:100%;object-fit:cover;object-position:top;display:block;margin:0;padding:0}
.mi-landing #psc3 img{object-position:74% 0}
@media(max-width:900px){.process-showcase{height:auto}.ps-pin{height:auto;display:block}.ps-grid{flex-direction:column;gap:16px;justify-content:center;padding:0 20px}.ps-left{flex:none;width:100%;max-width:100%;min-height:0}.ps-text{position:static;margin-bottom:6px}.ps-stage{flex:none;width:100%;height:auto;display:block}.ps-tilt{transform:none}.ps-card{position:relative;left:auto;top:auto;width:100%;margin-bottom:20px}}
.mi-landing .hero-inner{width:100%;background:#fbfbfb;background-image:radial-gradient(#e2e2e2 1.1px,transparent 1.2px);background-size:11px 11px;border:1px solid #e8e8e8;border-radius:26px;position:relative;overflow:hidden;height:calc(100vh - 14px);min-height:calc(100vh - 14px);display:flex;flex-direction:column;align-items:center;text-align:center;padding:90px 16px 0}
.mi-landing .hero-logo{width:74px;height:74px;background:#fff;border-radius:20px;box-shadow:0 22px 50px rgba(0,0,0,.16);display:grid;place-items:center;margin-bottom:24px;z-index:3}
.mi-landing .hero-logo .dots4{width:38px;height:38px;gap:5px}.hero-logo .dots4 i{width:16px;height:16px}
.mi-landing .hero h1{font-size:clamp(38px,5.4vw,76px);line-height:1.02;letter-spacing:-.045em;font-weight:600;z-index:3}
.mi-landing .hero h1 span{display:block;color:#a9a9a9;font-weight:500}
.mi-landing .hero .sub{margin-top:22px;font-size:16.5px;z-index:3}
.mi-landing .hero .btn-blue{margin-top:28px;z-index:3}
/* left sticky */
.mi-landing .sticky{position:absolute;left:34px;top:26px;width:212px;background:#fff38d;padding:18px 14px 30px;font-family:'Caveat',cursive;font-size:20px;line-height:1.12;text-align:left;transform:rotate(-3deg);box-shadow:0 14px 26px rgba(0,0,0,.14);z-index:2}
.mi-landing .sticky::before{content:'';position:absolute;top:-9px;left:50%;width:13px;height:13px;background:#c93a2e;border-radius:50%;box-shadow:inset -2px -2px 0 rgba(0,0,0,.3),0 2px 4px rgba(0,0,0,.3)}
.mi-landing .paper{position:absolute;left:-10px;top:118px;width:180px;height:230px;background:#fff;border-radius:8px;transform:rotate(-13deg);box-shadow:0 14px 30px rgba(0,0,0,.1);z-index:1}
.mi-landing .paper2{position:absolute;left:36px;top:132px;width:150px;height:130px;background:#fdf6d8;border:1px solid #f0e6b0;border-radius:4px;transform:rotate(-6deg);z-index:1}
.mi-landing .check3d{position:absolute;left:64px;top:232px;width:92px;height:92px;background:linear-gradient(180deg,#fff,#f1f1f1);border-radius:22px;display:grid;place-items:center;box-shadow:0 22px 44px rgba(0,0,0,.2);z-index:3}
.mi-landing .check3d b{width:44px;height:44px;background:linear-gradient(180deg,#5eb2ff,#167dff);border-radius:11px;display:grid;place-items:center;color:#fff;font-size:26px}
/* right reminders */
.mi-landing .rem-stack{position:absolute;right:40px;top:16px;width:236px;transform:rotate(9deg);z-index:3}
.mi-landing .rem-back{position:absolute;inset:8px -10px -10px 10px;background:#eef0f2;border-radius:16px;transform:rotate(-4deg);z-index:-1;border:1px solid #e3e3e3}
.mi-landing .rem-card{background:#fff;border:1px solid #ececec;border-radius:16px;box-shadow:0 24px 50px rgba(0,0,0,.16);padding:14px;text-align:left}
.mi-landing .rem-card h4{font-size:16px;margin:4px 0 12px}
.mi-landing .rem-line{height:20px;background:#f3f3f3;border-radius:6px;margin-bottom:10px}
.mi-landing .meet{background:#f6f9ff;border:1px solid #e4efff;border-radius:12px;padding:12px;font-size:12.5px}
.mi-landing .meet small{color:#8a8a8a}.time-pill{display:inline-block;margin-top:10px;background:#d3efff;color:#0b7ab5;border-radius:7px;padding:5px 10px;font-size:12px;font-weight:600}
.mi-landing .sw-mini{position:absolute;left:-58px;top:38px;width:76px;height:76px;background:linear-gradient(180deg,#fff,#eee);border-radius:20px;box-shadow:0 20px 40px rgba(0,0,0,.2);display:grid;place-items:center;z-index:4}
/* bottom cards */
.mi-landing .tasks-hero{position:absolute;left:30px;bottom:130px;width:330px;background:#ffffff;border:1px solid #dcdcdc;border-bottom:0;border-radius:6px 18px 0 0;padding:30px 14px 12px;text-align:left;box-shadow:0 -14px 34px rgba(0,0,0,.10);z-index:6;transform:rotate(-3.5deg);transform-origin:bottom left}
.mi-landing .tasks-hero::before{content:'';position:absolute;top:-22px;left:-1px;width:132px;height:24px;background:#ffffff;border:1px solid #dcdcdc;border-bottom:0;border-radius:12px 16px 0 0}
.mi-landing .tasks-hero::after{content:'';position:absolute;top:-22px;left:116px;width:30px;height:24px;background:#fff;transform:skewX(26deg);border-right:1px solid #dcdcdc}
.mi-landing .tasks-hero h4, .mi-landing .integ-hero b{font-size:15px}
.mi-landing .trow{background:#fff;border-radius:11px;padding:11px;margin-top:10px;box-shadow:0 2px 8px rgba(0,0,0,.05)}
.mi-landing .trow .t{font-size:11.5px;font-weight:600;display:flex;justify-content:space-between;align-items:center}
.mi-landing .nbadge{width:17px;height:17px;border-radius:5px;color:#fff;font-size:10px;display:inline-grid;place-items:center;margin-right:6px;font-weight:700}
.mi-landing .bar{height:5px;background:#e8e8e8;border-radius:99px;margin-top:9px;overflow:hidden;position:relative}
.mi-landing .bar i{position:absolute;left:0;top:0;bottom:0;background:#29b6ff;border-radius:99px}
.mi-landing .avatars{display:flex}.avatars em{width:20px;height:20px;border-radius:50%;border:2px solid #fff;margin-left:-7px;font-style:normal;display:grid;place-items:center;font-size:8px;color:#fff;font-weight:700}
.mi-landing .integ-hero{position:absolute;right:30px;bottom:130px;width:348px;background:#ffffff;border:1px solid #dcdcdc;border-bottom:0;border-radius:6px 18px 0 0;padding:30px 18px 18px;text-align:left;z-index:6;transform:rotate(-3.5deg);transform-origin:bottom left;box-shadow:0 -14px 34px rgba(0,0,0,.10)}
.mi-landing .integ-hero::before{content:'';position:absolute;top:-22px;left:-1px;width:132px;height:24px;background:#ffffff;border:1px solid #dcdcdc;border-bottom:0;border-radius:12px 16px 0 0}
.mi-landing .integ-hero::after{content:'';position:absolute;top:-22px;left:116px;width:30px;height:24px;background:#fff;transform:skewX(26deg);border-right:1px solid #dcdcdc}
/* folder open-lift on click */
.mi-landing .integ-hero:active, .mi-landing .tasks-hero:active{transform:rotate(0deg) translateY(-4px)}
/* ---- Uiverse folder open animation (click, white theme) ---- */
.mi-landing .folder-anim{perspective:1200px}
.mi-landing .folder-anim .folder-toggle{display:none}
.mi-landing .folder-anim .pop{position:absolute;left:10%;width:80%;bottom:46px;height:0;z-index:2;pointer-events:none}
.mi-landing .folder-anim .file{position:absolute;bottom:0;left:0;width:100%;height:70px;border-radius:10px;box-shadow:inset 0 1px 1px rgba(255,255,255,.5),inset 0 -8px 18px rgba(0,0,0,.18),0 10px 24px rgba(0,0,0,.28);transition:transform .55s cubic-bezier(.68,-.55,.265,1.55);display:flex;align-items:center;gap:8px;padding:10px 12px;font-size:10.5px;font-weight:800;color:#fff;text-shadow:0 1px 4px rgba(0,0,0,.35);overflow:hidden}
.mi-landing .folder-anim .f1{background:linear-gradient(135deg,#7c3aed 0%,#a855f7 55%,#d8b4fe 130%);z-index:24;transition-delay:.14s;border:1px solid rgba(255,255,255,.4)}
.mi-landing .folder-anim .f2{background:linear-gradient(135deg,#0c4a6e 0%,#0284c7 55%,#22d3ee 130%);z-index:23;transition-delay:.1s;border:1px solid rgba(255,255,255,.4)}
.mi-landing .folder-anim .f3{background:linear-gradient(135deg,#9a3412 0%,#f97316 55%,#fbbf24 130%);z-index:22;transition-delay:.06s;border:1px solid rgba(255,255,255,.4)}
.mi-landing .folder-anim .f4{background:linear-gradient(135deg,#064e3b 0%,#059669 55%,#34d399 130%);z-index:21;transition-delay:.02s;border:1px solid rgba(255,255,255,.4)}
.mi-landing .folder-anim .file .shine{position:absolute;top:0;left:-100%;width:50%;height:100%;background:linear-gradient(90deg,transparent,rgba(255,255,255,.45),transparent);transform:skewX(-20deg)}
.mi-landing .folder-anim .folder-toggle:checked ~ .pop .shine{left:150%;transition:left .8s ease-in-out .3s}
.mi-landing .folder-anim .folder-toggle:checked ~ .pop .f1{transform:translateY(-104px) rotate(-9deg)}
.mi-landing .folder-anim .folder-toggle:checked ~ .pop .f2{transform:translateY(-80px) rotate(7deg)}
.mi-landing .folder-anim .folder-toggle:checked ~ .pop .f3{transform:translateY(-56px) rotate(-6deg)}
.mi-landing .folder-anim .folder-toggle:checked ~ .pop .f4{transform:translateY(-32px) rotate(5deg)}
.mi-landing .folder-anim .front{position:relative;z-index:5;transition:transform .5s cubic-bezier(.175,.885,.32,1.275);transform-origin:bottom}
.mi-landing .folder-anim .folder-toggle:checked ~ .front{transform:rotateX(-42deg)}
.mi-landing .folder-anim .hint{position:absolute;top:-34px;right:12px;font-size:10px;font-weight:800;color:#60a5fa;text-decoration:underline;letter-spacing:.4px;z-index:40;cursor:pointer;animation:floatHint 2.5s ease-in-out infinite;background:#fff;padding:2px 6px;border-radius:6px}
@keyframes floatHint{0%,100%{transform:translateY(0)}50%{transform:translateY(5px)}}
.mi-landing .folder-anim .folder-toggle:checked ~ .hint{opacity:0;pointer-events:none}
.mi-landing .folder-anim .counter{position:absolute;top:-118px;right:0;background:#a18cd1;padding:4px 10px;border-radius:99px;font-size:9px;font-weight:800;color:#fff;transform:scale(0);opacity:0;transition:all .45s cubic-bezier(.34,1.56,.64,1) .2s;white-space:nowrap;box-shadow:0 8px 18px rgba(0,0,0,.25)}
.mi-landing .folder-anim .folder-toggle:checked ~ .pop .counter{transform:scale(1);opacity:1}
.mi-landing .folder-anim .clicklayer{position:absolute;inset:-22px 0 0 0;z-index:30;cursor:pointer}
.mi-landing .folder-anim .pop{pointer-events:none}
.mi-landing .integ-row{display:flex;gap:10px;margin-top:14px;align-items:flex-end}
.mi-landing .appbox{width:76px;height:76px;background:#fff;border-radius:19px;display:grid;place-items:center;box-shadow:0 12px 26px rgba(0,0,0,.14);overflow:hidden}
.mi-landing .integ-row .appbox:nth-child(1){transform:rotate(-8deg)}
.mi-landing .integ-row .appbox:nth-child(2){transform:rotate(3deg) translateY(-6px);width:82px;height:82px}
.mi-landing .integ-row .appbox:nth-child(3){transform:rotate(10deg)}
.mi-landing .appbox img{width:44px;height:44px;object-fit:contain}
/* SECTIONS full bleed */
.mi-landing section.block{width:100%;background:#f7f7f7;padding:56px 42px;margin:0;border-top:1px solid #e8e8e8}
.mi-landing .pill{display:inline-block;border:1px solid #e0e0e0;background:#fff;border-radius:99px;padding:9px 20px;font-size:13px;color:#555;box-shadow:0 6px 14px rgba(0,0,0,.06)}
.mi-landing .center{text-align:center}.h2{font-size:clamp(30px,4vw,52px);letter-spacing:-.032em;line-height:1.08;font-weight:600;margin-top:20px}.sub2{color:#5c5c5c;margin-top:12px;font-size:15.5px}
/* solutions */
.mi-landing .sol-grid{display:grid;grid-template-columns:1fr 1fr 1fr;background:#fff;border:1px solid #e8e8e8;border-radius:16px;margin-top:36px;overflow:hidden;position:relative}
.mi-landing .sol-grid::after{content:'';position:absolute;top:14px;left:8%;right:8%;height:1px;background:#eee}
.mi-landing .sol-grid::before{content:'●  ●  ●  ●';position:absolute;top:6px;left:8%;right:8%;display:flex;justify-content:space-between;color:#fff;text-shadow:0 0 0 #ddd;font-size:14px;letter-spacing:0}
.mi-landing .sol{padding:30px 30px 28px;font-size:13.5px;line-height:1.55;color:#333;border-left:1px solid #efefef}.sol:first-child{border-left:0}
.mi-landing .solic{width:26px;height:26px;margin-bottom:14px;color:#e8930c}
/* BLUE DASHBOARD - exact */
.mi-landing .blue{margin-top:28px;background:linear-gradient(180deg,#2fb8f7 0%,#4cc7ff 55%,#cdeeff 100%);border-radius:28px;padding:42px 42px 0;position:relative;overflow:hidden}
.mi-landing .dash{width:100%;max-width:1180px;margin:0 auto;background:#fff;border-radius:20px 20px 0 0;box-shadow:0 30px 80px rgba(0,0,0,.22);display:grid;grid-template-columns:212px 1fr;overflow:hidden;min-height:560px}
.mi-landing .side{border-right:1px solid #eee;padding:18px 12px;font-size:12px;background:#fff}
.mi-landing .side h5{font-size:13.5px;display:flex;gap:7px;align-items:center;margin-bottom:12px}
.mi-landing .create{width:100%;border:1px solid #eee;background:#fafafa;border-radius:9px;padding:8px 10px;font-size:12px;text-align:left;margin-bottom:12px}
.mi-landing .ssec{font-size:9px;letter-spacing:.1em;color:#a5a5a5;margin:12px 6px 6px}
.mi-landing .sitem{padding:7px 9px;border-radius:7px;display:flex;align-items:center;gap:9px;color:#4a4a4a;font-size:12px}
.mi-landing .sitem .n{margin-left:auto;color:#999}
.mi-landing .sitem svg.sicon{width:15px;height:15px;flex-shrink:0}
.mi-landing .sitem img.sicon{width:15px;height:15px;object-fit:contain;flex-shrink:0}
.mi-landing .hicon{width:14px;height:14px;vertical-align:-2px}
.mi-landing .topicon{width:14px;height:14px;vertical-align:-2px}
.mi-landing .calicon{width:13px;height:13px;object-fit:contain;vertical-align:-2px}
.mi-landing .sitem.active{background:#efefef;font-weight:600;color:#111}
.mi-landing .sitem span.n{color:#999}
.mi-landing .main2{padding:16px 20px 0;background:#fdfdfd;background-image:radial-gradient(#efefef 1px,transparent 1.2px);background-size:10px 10px}
.mi-landing .topbar{display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#666}
.mi-landing .topbar .r{display:flex;gap:14px;align-items:center}
.mi-landing .greetrow{display:flex;justify-content:space-between;align-items:center;margin:10px 0 14px}
.mi-landing .greet{font-size:26px;color:#a3a3a3;font-weight:400}.greet b{color:#111;font-weight:600}
.mi-landing .cust{font-size:11px;border:1px solid #e5e5e5;background:#fff;border-radius:99px;padding:6px 12px}
.mi-landing .grid3{display:grid;grid-template-columns:1.25fr .95fr 1.05fr;gap:14px}
.mi-landing .card{background:#fff;border:1px solid #ededed;border-radius:14px;padding:14px;box-shadow:0 6px 16px rgba(0,0,0,.05)}
.mi-landing .card h6{font-size:13.5px;display:flex;justify-content:space-between;align-items:center;padding-bottom:10px;border-bottom:1.5px solid #111;margin-bottom:6px}
.mi-landing .card h6.nob{border:0;margin:0;padding-bottom:6px}
.mi-landing .todo{font-size:11px;line-height:1.5;color:#4c4c4c}.todo .r{border-top:1px solid #f1f1f1;padding:7px 0;display:flex;gap:7px;align-items:flex-start}
.mi-landing .cbox{width:14px;height:14px;border:1.5px solid #c9c9c9;border-radius:4px;flex-shrink:0;margin-top:1px;display:grid;place-items:center;font-size:9px;color:#fff}
.mi-landing .cbox.on{background:var(--blue);border-color:var(--blue)}
.mi-landing .timer{font-size:34px;font-weight:700;letter-spacing:-.02em;text-align:center;margin:18px 0 14px;font-variant-numeric:tabular-nums}
.mi-landing .tbtns{display:flex;gap:10px;justify-content:center;padding-bottom:8px}
.mi-landing .tbtn{width:30px;height:30px;border-radius:50%;border:1px solid #e2e2e2;background:#fff;display:grid;place-items:center;font-size:11px}
.mi-landing .tbtn.stop{background:#f04438;border-color:#f04438;color:#fff}
.mi-landing .act-num{font-size:11px;color:#777}.act-num b{display:block;font-size:17px;color:#111}.act-num b.o{color:var(--orange)}
.mi-landing .donut{width:132px;height:132px;border-radius:50%;margin:10px auto 4px;background:conic-gradient(#ffa928 0 62%,#29b6ff 62% 82%,#e8e8e8 82% 100%);display:grid;place-items:center;position:relative;flex-shrink:0}
.mi-landing .donut::after{content:'';position:absolute;inset:14px;background:#fff;border-radius:50%}
.mi-landing .donut::before{content:'';position:absolute;inset:24px;border:6px solid #29b6ff;border-top-color:#ffa928;border-right-color:#ffa928;border-radius:50%;z-index:1;background:transparent}
.mi-landing .wide{margin-top:14px}.tabs{font-size:11px;display:flex;gap:14px;color:#888}.tabs b{color:var(--blue);border-bottom:2px solid var(--blue);padding-bottom:6px}
.mi-landing .arow{display:grid;grid-template-columns:22px 1fr 150px 60px;gap:8px;align-items:center;font-size:11px;padding:9px 0;border-top:1px solid #f2f2f2}
.mi-landing .pbar{height:5px;background:#ececec;border-radius:99px;overflow:hidden;position:relative}.pbar i{position:absolute;inset:0 auto 0 0;background:#29b6ff;border-radius:99px}
.mi-landing .float20{position:absolute;left:6px;top:47%;width:80px;height:80px;background:linear-gradient(180deg,#fff,#eee);border-radius:20px;box-shadow:0 20px 40px rgba(0,0,0,.25);display:grid;place-items:center;font-size:36px;font-weight:300;transform:rotate(-8deg);z-index:5}
.mi-landing .floatCk{position:absolute;right:8px;top:28%;width:68px;height:68px;background:linear-gradient(180deg,#fff,#eee);border-radius:18px;box-shadow:0 20px 40px rgba(0,0,0,.25);display:grid;place-items:center;transform:rotate(9deg);z-index:5}
.mi-landing .floatCk b{width:36px;height:36px;background:#0fbd8c;border-radius:9px;display:grid;place-items:center;color:#fff;font-size:21px}
.mi-landing .blue::after{content:'';position:absolute;left:0;right:0;bottom:0;height:150px;background:linear-gradient(180deg,rgba(247,247,247,0) 0%,#f7f7f7 88%);pointer-events:none;z-index:6}
/* time-tracker widget (light theme, matches site) */
.mi-landing .tt{display:flex;flex-direction:column;align-items:center}
.mi-landing .tt-head{width:100%;display:flex;justify-content:space-between;align-items:center;padding-bottom:10px;border-bottom:1.5px solid #111;margin-bottom:6px}
.mi-landing .tt-title{font-size:13.5px;font-weight:600}
.mi-landing .tt-menu{background:none;border:0;cursor:pointer;display:flex;flex-direction:column;gap:2.5px;padding:4px}
.mi-landing .tt-menu span{width:4px;height:4px;background:#000;border-radius:50%;display:block}
.mi-landing .tt-run{font-size:11px;color:#555;margin-top:8px;display:flex;align-items:center;gap:6px}
.mi-landing .tt-run i{width:7px;height:7px;background:#22c55e;border-radius:50%;display:block}
.mi-landing .tt-display{font-size:46px;font-weight:600;letter-spacing:-1px;margin:14px 0 18px;font-variant-numeric:tabular-nums}
.mi-landing .tt-controls{display:flex;gap:16px;align-items:center}
.mi-landing .tt-btn{width:54px;height:54px;border-radius:50%;border:0;cursor:pointer;display:flex;justify-content:center;align-items:center;transition:transform .1s}
.mi-landing .tt-btn:active{transform:scale(.94)}
.mi-landing .tt-pause{background:#f8f9fa;border:1px solid #e9ecef}
.mi-landing .tt-pause-ic{display:flex;gap:4px}
.mi-landing .tt-pause-ic i{width:4px;height:14px;background:#000;border-radius:1px;display:block}
.mi-landing .tt-play-ic{width:0;height:0;border-top:7px solid transparent;border-bottom:7px solid transparent;border-left:12px solid #000;margin-left:2px;display:none}
.mi-landing .tt-stop{background:#ff451d}
.mi-landing .tt-stop-ic{width:14px;height:14px;background:#fff;border-radius:2px;display:block}
.mi-landing .tt-sub{font-size:11px;color:#555;margin:16px 0 4px;display:flex;align-items:center;gap:6px}
.mi-landing .tt-sub i{width:7px;height:7px;background:#22c55e;border-radius:50%;display:block}
.mi-landing .donut.ig{background:conic-gradient(#167dff 0 59%,#7cc4ff 59% 85%,#29b6ff 85% 100%)}
.mi-landing .donut.ig span{position:relative;z-index:2;text-align:center;max-width:62%;line-height:1.3;display:block}
.mi-landing .donut.ig b{font-size:17px;display:block;line-height:1.15}
.mi-landing .donut.ig small{font-size:9px;color:#777;display:block}
.mi-landing .ig-legend{display:flex;gap:12px;justify-content:center;font-size:10px;color:#777;margin-top:10px;flex-wrap:wrap}
.mi-landing .ig-legend i{width:8px;height:8px;border-radius:50%;display:inline-block;margin-right:4px}
.mi-landing .arow.ig-row{grid-template-columns:26px 1fr 150px 56px 16px}
.mi-landing .ig-ic{width:24px;height:24px;object-fit:contain}
.mi-landing .pill-active{font-style:normal;font-size:10px;font-weight:700;color:#16a34a;background:#e6f9ec;border-radius:99px;padding:2px 10px;margin-left:6px}
.mi-landing .arow small{color:#888;font-size:10px}
.mi-landing .uinfo{text-align:right}.uinfo b{display:block;font-size:12px}.uinfo small{color:#999;font-size:9px}
.mi-landing .urow{display:grid;grid-template-columns:18px 1fr auto;gap:10px;align-items:center;font-size:11px;padding:9px 0;border-top:1px solid #f2f2f2}
.mi-landing .udate{color:#888;font-size:10.5px;white-space:nowrap}
/* features */
.mi-landing .bento{max-width:1200px;margin:0 auto;padding:0 32px}
.mi-landing .fgrid{display:grid;grid-template-columns:minmax(0,.72fr) minmax(0,1.28fr);gap:24px;margin:30px 0 0}
.mi-landing .fgrid2{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(0,1fr);gap:24px;margin:24px 0 0}
.mi-landing .fcard{min-width:0}
.mi-landing .fol-card{max-width:100%}
.mi-landing .auto-row{flex-wrap:wrap}
.mi-landing .mini-conv{flex:1 1 200px;min-width:0}
.mi-landing .mini-stat, .mi-landing .mini-ring{flex:0 1 auto;min-width:0}
.mi-landing .mc-row span{min-width:0;overflow:hidden}
.mi-landing .mc-row b, .mi-landing .mc-row small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mi-landing .track-wrap{flex-wrap:wrap}
.mi-landing .track-panel{min-width:0;flex:1 1 300px}
.mi-landing .track-side{flex:1 1 150px}
.mi-landing .feat-wrap{width:100%;max-width:1200px;margin-left:auto !important;margin-right:auto !important;padding:40px 24px;box-sizing:border-box}
.mi-landing #features{overflow:hidden}
.mi-landing .top-row{display:flex;flex-direction:row;gap:24px;margin-bottom:24px;width:100%;perspective:1200px}
.mi-landing .top-row .fcard{flex:1;min-width:0}
.mi-landing .bot-row{display:grid;grid-template-columns:1fr;gap:24px;perspective:1200px;width:100%;margin-left:auto;margin-right:auto}
@media(min-width:768px){.top-row{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.bot-row{grid-template-columns:repeat(12,minmax(0,1fr))}.span7{grid-column:span 7}.span5{grid-column:span 5}}
.mi-landing .top-row .mock{min-height:260px}
.mi-landing .top-row .auto-row{min-height:260px;align-items:center}
.mi-landing .fcard{background:#e9edf1;border:1px solid rgba(0,0,0,.06);border-radius:24px;padding:32px;overflow:hidden;position:relative;min-height:0;display:flex;flex-direction:column;justify-content:space-between;min-width:0}
.mi-landing .fcard h3{font-size:22px;font-weight:700;margin:20px 0 8px 0;text-align:center;color:#111}.fcard p{font-size:14px;line-height:1.6;color:#666;text-align:center;margin:0}
.mi-landing .mock{flex:1;min-height:200px;position:relative}
.mi-landing .ws-panel{background:#fff;border:1px solid #eee;border-radius:14px;padding:12px;font-size:11px;width:178px;transform:rotate(-5deg);box-shadow:0 8px 20px rgba(0,0,0,.06)}
.mi-landing .ws-head{font-size:9px;letter-spacing:.06em;color:#999;display:flex;justify-content:space-between;margin-bottom:10px}
.mi-landing .ws-row{display:flex;align-items:center;gap:8px;padding:6px 2px;color:#333;font-weight:500}
.mi-landing .ws-row .sicon{width:14px;height:14px}.ws-row img.sicon{object-fit:contain}
.mi-landing .count-pill{margin-left:auto;background:#bfe3ff;color:#0b7ab5;font-size:10px;font-weight:700;border-radius:99px;padding:2px 9px}
.mi-landing .fol-card{background:#fff;border:1px solid #eee;border-radius:14px;padding:12px;font-size:11px;width:188px;box-shadow:0 16px 34px rgba(0,0,0,.12);margin:-140px 0 0 104px;position:relative;z-index:2}
.mi-landing .fol-head{display:flex;justify-content:space-between;align-items:center;font-weight:600;margin-bottom:10px}
.mi-landing .fol-row{display:flex;gap:10px;align-items:center;padding:8px 0;border-top:1px solid #f3f3f3}
.mi-landing .fol-row img{width:32px;height:32px;border-radius:50%;object-fit:cover}
.mi-landing .fol-row b{display:block;font-size:12px}.fol-row small{color:#888;font-size:10px}
.mi-landing .auto-row{display:flex;gap:6px;align-items:stretch;justify-content:flex-start}
.mi-landing .mini-stat, .mi-landing .mini-conv, .mi-landing .mini-ring{background:#fff;border:1px solid #eee;border-radius:14px;padding:8px;box-shadow:0 8px 20px rgba(0,0,0,.05)}
.mi-landing .mini-stat small, .mi-landing .mini-ring small{color:#555;font-size:10px}
.mi-landing .mini-stat b{font-size:20px;display:block;margin:2px 0 6px}.mini-stat b em{font-style:normal;color:#16a34a;font-size:11px}
.mi-landing .bars5{display:flex;gap:4px;align-items:end;height:58px}
.mi-landing .bars5 i{width:13px;border-radius:5px 5px 3px 3px;background:linear-gradient(180deg,#5eb2ff,#167dff);display:block}
.mi-landing .bars5-wrap{display:flex;gap:6px;font-size:8px;color:#999;text-align:center}
.mi-landing .mc-head{font-size:11px;font-weight:600;display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;padding-bottom:4px}
.mi-landing .mc-head a{color:var(--blue);font-weight:600;font-size:10px}
.mi-landing .mc-row{display:flex;gap:9px;align-items:center;padding:9px 0;border-top:1px solid #f3f3f3;font-size:10px;line-height:1.65}
.mi-landing .mc-row img{width:24px;height:24px;border-radius:50%;object-fit:cover}
.mi-landing .mc-row b{display:block;font-size:11px}.mc-row small{color:#777}
.mi-landing .mc-row time{margin-left:auto;color:#999;font-size:9px}
.mi-landing .mc-dot{width:8px;height:8px;border-radius:50%;background:#4f46e5}
.mi-landing .gg-badge{position:absolute;left:20px;top:20px;width:46px;height:46px;background:#fff;border-radius:13px;box-shadow:0 10px 24px rgba(0,0,0,.12);display:grid;place-items:center;color:#167dff;font-size:24px;font-weight:800}
.mi-landing .track-wrap{display:flex;gap:18px;align-items:center}
.mi-landing .track-side{flex:0 0 150px}.track-side h3{text-align:left;font-size:19px}.track-side p{text-align:left}
.mi-landing .track-panel{flex:1;background:#fff;border:1px solid #eee;border-radius:14px;padding:14px;box-shadow:0 12px 28px rgba(0,0,0,.08)}
.mi-landing .stat3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin-bottom:10px}
.mi-landing .stat3 small{color:#666;font-size:10px}.stat3 b{font-size:21px;display:block;margin:2px 0}.stat3 em{font-style:normal;color:#16a34a;font-size:11px;font-weight:700}
.mi-landing .kw-card, .mi-landing .tp-card{background:#fff;border:1px solid #eee;border-radius:14px;padding:12px;font-size:11px;width:130px;box-shadow:0 10px 24px rgba(0,0,0,.08)}
.mi-landing .kw-card{transform:rotate(-7deg)}.tp-card{transform:rotate(7deg)}
.mi-landing .kw-card span, .mi-landing .tp-card span{display:block;background:#eef4ff;color:#33507a;border-radius:8px;padding:5px 10px;margin-top:8px;font-size:10px;font-weight:600}
.mi-landing .auto-y{background:#ffd93d;border-radius:16px;box-shadow:0 16px 34px rgba(0,0,0,.18);padding:14px 18px;text-align:center;z-index:2}
.mi-landing .auto-y b{font-size:12px}.auto-timer{font-size:24px;font-weight:800;margin:6px 0 10px;font-variant-numeric:tabular-nums}
.mi-landing .auto-btns{display:flex;gap:10px;justify-content:center}
.mi-landing .auto-btns i{width:34px;height:34px;border-radius:50%;display:grid;place-items:center;font-style:normal;font-size:12px}
.mi-landing .auto-btns .p{background:#fff}.auto-btns .s{background:#ff3b30;color:#fff}
.mi-landing .ph3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin-top:14px}
.mi-landing .span5 .auto-row{flex-wrap:nowrap;gap:6px;align-items:start}
.mi-landing .span5 .kw-card, .mi-landing .span5 .tp-card{width:auto;flex:1 1 0;min-width:0;padding:8px;font-size:10px}
.mi-landing .span5 .kw-card span, .mi-landing .span5 .tp-card span{padding:4px 6px;font-size:9px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mi-landing .span5 .auto-y{padding:10px 10px;flex:1.2 1 0;min-width:0}
.mi-landing .span5 .auto-timer{font-size:19px}
.mi-landing .ph3 div{height:74px;background:#f4f4f4;border:1px solid #eee;border-radius:10px}
/* integrations - use curated svgs */
.mi-landing .intgrid{max-width:1240px;margin:30px auto 0;position:relative}
.mi-landing .introw{display:grid;grid-template-columns:repeat(7,1fr);gap:18px;margin-bottom:18px}
.mi-landing .cell{background:#fff;border:1px solid #eee;border-radius:20px;aspect-ratio:1/.92;display:grid;place-items:center;box-shadow:0 10px 24px rgba(0,0,0,.07);padding:22px}
.mi-landing .cell img{width:56px;height:56px;object-fit:contain}
.mi-landing .cell.hero-cell{box-shadow:0 18px 40px rgba(0,0,0,.16)}
/* testimonials */
.mi-landing .testi{display:grid;grid-template-columns:1fr 1fr 1fr;gap:24px;margin:36px auto 0;max-width:1200px;align-items:start}
.mi-landing .tcard{background:#fff;border:1px solid #e8e8e8;border-radius:20px;padding:28px;font-size:16.5px;line-height:1.55;box-shadow:0 6px 16px rgba(0,0,0,.04)}
.mi-landing .who{display:flex;gap:14px;align-items:center;margin-top:28px}.face{width:48px;height:48px;border-radius:14px;display:grid;place-items:center;color:#fff;font-weight:700;flex-shrink:0;overflow:hidden}
.mi-landing .face img{width:100%;height:100%;object-fit:cover;object-position:top center;border-radius:10px;display:block}
.mi-landing .avatars img{width:20px;height:20px;border-radius:50%;border:2px solid #fff;margin-left:-7px;object-fit:cover;display:block}
.mi-landing .topav{width:22px;height:22px;border-radius:50%;object-fit:cover;vertical-align:-6px}
.mi-landing .mini-av{width:18px;height:18px;border-radius:50%;object-fit:cover;vertical-align:-4px;margin-left:4px}
.mi-landing .mem-av{width:16px;height:16px;border-radius:50%;object-fit:cover;vertical-align:-3px;margin-right:4px}
.mi-landing .who small{color:#8a8a8a;font-size:13px}.who b{font-size:15px}
.mi-landing .tall{display:flex;flex-direction:column}.tall .who{margin-top:auto;padding-top:40px}
.mi-landing .vcard{border-radius:20px;overflow:hidden;position:relative;min-height:460px;background:#f4c9a8;display:flex;align-items:flex-end;padding:20px}
.mi-landing .vcard img.person{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.mi-landing .vlabel{position:relative;border:1px solid rgba(255,255,255,.6);color:#fff;border-radius:10px;padding:8px 14px;font-size:13px;background:rgba(0,0,0,.3);backdrop-filter:blur(6px)}
.mi-landing .ytb{position:absolute;right:14px;bottom:70px;width:66px;height:66px;background:#fff;border-radius:18px;display:grid;place-items:center;box-shadow:0 16px 34px rgba(0,0,0,.25)}
.mi-landing .ytb img{width:34px;height:34px}
.mi-landing .chat-float{position:absolute;width:66px;height:66px;background:#fff;border-radius:18px;box-shadow:0 16px 34px rgba(0,0,0,.18);display:grid;place-items:center;font-size:22px;letter-spacing:3px;color:#111;z-index:3;transform:rotate(-6deg)}
.mi-landing .cbubble::after{content:'';position:absolute;bottom:-9px;left:24px;border:11px solid transparent;border-top-color:#fff;border-bottom:0}
.mi-landing .vcard img.cover{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.mi-landing .vscript{position:absolute;top:22px;left:22px;font-family:'Caveat',cursive;color:#fff;font-size:31px;line-height:1;transform:rotate(-8deg);text-shadow:0 2px 8px rgba(0,0,0,.45);z-index:2;text-align:left}
.mi-landing .vwatch{position:relative;z-index:2;display:flex;align-items:center;gap:12px;border:1px solid rgba(255,255,255,.55);background:rgba(0,0,0,.35);backdrop-filter:blur(8px);color:#fff;border-radius:99px;padding:10px 24px 10px 10px;font-size:14px}
.mi-landing .vwatch b{width:34px;height:34px;background:#fff;color:#111;border-radius:50%;display:grid;place-items:center;font-size:13px}
.mi-landing .igbadge{position:absolute;right:-20px;bottom:96px;width:68px;height:68px;background:#fff;border-radius:18px;display:grid;place-items:center;box-shadow:0 16px 34px rgba(0,0,0,.25);transform:rotate(7deg);z-index:3}
.mi-landing .igbadge img{width:40px;height:40px}
/* pricing */
.mi-landing .pgrid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:20px;margin:40px auto 0;max-width:1120px;align-items:stretch}
.mi-landing .pcard{background:#f4f4f4;border:1px solid #e4e4e4;border-radius:22px;padding:30px 28px}
.mi-landing .pcard.pro{background:var(--blue);color:#fff;border-color:var(--blue);box-shadow:0 34px 70px rgba(22,125,255,.4);position:relative}
.mi-landing .pcard h3{font-size:21px;font-weight:500}.pcard .d{font-size:13.5px;color:#7a7a7a;margin-top:5px}.pcard.pro .d{color:#cde4ff}
.mi-landing .price{font-size:56px;font-weight:700;letter-spacing:-.045em;margin:20px 0 2px}.price small{font-size:27px;color:#8a8a8a;font-weight:500}.pcard.pro .price small{color:#9ac6ff}
.mi-landing .best{font-size:13.5px;color:#d6e9ff;margin-bottom:14px}
.mi-landing .pbtn{width:100%;background:var(--blue);color:#fff;border:0;border-radius:11px;padding:13px;font-size:14px;margin-top:16px}
.mi-landing .pcard.pro .pbtn{background:#fff;color:#111}
.mi-landing .plist{list-style:none;margin-top:20px;border-top:1px solid #e0e0e0;padding-top:20px;display:grid;gap:13px;font-size:14px}
.mi-landing .pcard.pro .plist{border-color:rgba(255,255,255,.25)}
.mi-landing .bolt{position:absolute;top:-28px;right:20px;width:68px;height:68px;background:linear-gradient(180deg,#fff,#eee);border-radius:18px;display:grid;place-items:center;box-shadow:0 18px 36px rgba(0,0,0,.25);transform:rotate(9deg);font-size:36px}
.mi-landing .tk{color:var(--blue);font-weight:700}
.mi-landing .pcard.pro .tk{color:#fff}
.mi-landing .pcard{cursor:pointer;transition:transform .25s,box-shadow .25s,background .25s}
.mi-landing .pcard.pro{z-index:2}
/* footer */
.mi-landing .footer{width:100%;background:#fbfbfb;background-image:radial-gradient(#e2e2e2 1.1px,transparent 1.2px);background-size:11px 11px;border-top:1px solid #e6e6e6;padding:54px 42px 18px;position:relative;overflow:hidden}
.mi-landing .foot-top{display:grid;grid-template-columns:1.3fr 1fr;gap:20px;max-width:1280px;margin:0 auto}
.mi-landing .flink{display:grid;grid-template-columns:1fr 1fr;gap:10px;font-size:14.5px}
.mi-landing .ficons{position:relative;min-height:320px;max-width:1280px;margin:26px auto 0}
.mi-landing .fapp{position:absolute;width:88px;height:88px;background:linear-gradient(180deg,#fff,#efefef);border-radius:22px;box-shadow:0 20px 40px rgba(0,0,0,.16);display:grid;place-items:center;overflow:hidden}
.mi-landing .fapp img{width:48px;height:48px;object-fit:contain}
.mi-landing .fapp.txt{font-size:32px;color:#111;font-weight:300}
.mi-landing .copy{border-top:1px solid #e2e2e2;margin-top:8px;padding-top:16px;display:flex;justify-content:space-between;font-size:13px;color:#666;max-width:1280px;margin-left:auto;margin-right:auto}
.mi-landing .ft-cta{max-width:1280px;margin:0 auto 54px;background:linear-gradient(180deg,#f6faff,#e9f2ff);border-radius:28px;padding:72px 30px;text-align:center;position:relative;overflow:hidden}
.mi-landing .ft-cta::before{content:'';position:absolute;width:560px;height:560px;left:-160px;top:-160px;background:radial-gradient(circle,rgba(22,125,255,.14),transparent 65%);border-radius:50%}
.mi-landing .ft-cta::after{content:'';position:absolute;width:620px;height:620px;right:-180px;bottom:-220px;background:radial-gradient(circle,rgba(22,125,255,.12),transparent 65%);border-radius:50%}
.mi-landing .ft-cta h2{font-size:clamp(32px,4.4vw,58px);letter-spacing:-.032em;line-height:1.08;position:relative;z-index:2}
.mi-landing .ft-cta h2 span{color:var(--blue)}
.mi-landing .ft-cta>p{color:#5b6b7f;margin:14px auto 0;max-width:660px;font-size:15.5px;position:relative;z-index:2}
.mi-landing .ft-go{background:var(--blue);color:#fff;border:0;border-radius:12px;padding:15px 44px;font-size:16px;font-weight:600;margin-top:26px;cursor:pointer;position:relative;z-index:2}
.mi-landing .ft-note{font-size:13px;color:#6b7a8d;margin-top:14px;position:relative;z-index:2}
.mi-landing .ft-ig{position:absolute;left:8%;top:36%;width:64px;height:64px;background:#fff;border-radius:18px;box-shadow:0 16px 34px rgba(0,0,0,.12);display:grid;place-items:center;z-index:2}
.mi-landing .ft-ig img{width:34px;height:34px;object-fit:contain}
.mi-landing .ft-stat{position:absolute;right:7%;top:22%;background:#fff;border-radius:16px;box-shadow:0 16px 34px rgba(0,0,0,.12);padding:12px 16px;font-size:12px;transform:rotate(3deg);display:flex;gap:10px;align-items:center;text-align:left;z-index:2}
.mi-landing .ft-stat b{font-size:14px}.ft-stat small{color:#777}
.mi-landing .ft-script{position:absolute;left:6%;bottom:14%;font-family:'Caveat',cursive;color:#7a8a9d;font-size:25px;transform:rotate(-6deg);line-height:1.1;z-index:2;text-align:left}
.mi-landing .ft-cols{max-width:1280px;margin:0 auto;display:grid;grid-template-columns:1.3fr .7fr .7fr .8fr 1.2fr;gap:32px;padding:10px 0 40px}
.mi-landing .ft-brand p{color:#5b6b7f;font-size:14px;margin:14px 0;line-height:1.65}
.mi-landing .ft-soc{display:flex;gap:10px;margin:18px 0}
.mi-landing .ft-soc a{width:38px;height:38px;border-radius:50%;background:#eef3f8;display:grid;place-items:center}
.mi-landing .ft-soc img{width:18px;height:18px;object-fit:contain}
.mi-landing .ft-cols h4{font-size:15px;margin-bottom:14px}
.mi-landing .ft-cols a.l{display:block;color:#44515f;font-size:13.5px;margin-bottom:11px;text-decoration:none}
.mi-landing .ft-cols a.l:hover{color:var(--blue)}
.mi-landing .hire{background:#dbeafe;color:#167dff;font-size:11px;font-weight:700;border-radius:99px;padding:3px 10px;margin-left:8px;white-space:nowrap}
.mi-landing .ft-news{display:flex;border:1px solid #e2e2e2;border-radius:12px;padding:5px;margin-top:14px;background:#fff}
.mi-landing .ft-news input{flex:1;border:0;outline:none;padding:10px 12px;font-size:13.5px;font-family:inherit;background:transparent;min-width:0}
.mi-landing .ft-news button{background:var(--blue);color:#fff;border:0;border-radius:9px;min-width:42px;cursor:pointer;font-size:16px}
.mi-landing .ft-consent{display:flex;gap:8px;font-size:12px;color:#666;margin-top:12px;align-items:flex-start;line-height:1.5}
.mi-landing .ft-bot{border-top:1px solid #e8e8e8;max-width:1280px;margin:0 auto;padding:18px 0 6px;display:flex;justify-content:space-between;align-items:center;font-size:12.5px;color:#6b7a8d;flex-wrap:wrap;gap:12px}
.mi-landing .ft-bot nav{display:flex;gap:22px}
@media(max-width:900px){.ft-cols{grid-template-columns:1fr 1fr}.ft-ig,.ft-script,.ft-stat{display:none}}
/* ---- HERO cinema video (peeks from bottom fold, expands on scroll) ---- */
.mi-landing .cinema-frame{position:absolute;left:50%;bottom:0;width:44vw;max-width:600px;aspect-ratio:16/9;background:#fff;border:1px solid #dcdcdc;border-radius:28px;padding:10px;box-shadow:0 30px 80px rgba(0,0,0,.22),inset 0 2px 10px rgba(0,0,0,.12);z-index:2;overflow:hidden;transform:translate(-50%,30%)}
.mi-landing .cinema-frame video{width:100%;height:100%;object-fit:cover;border-radius:20px;display:block;background:#000;margin:0;padding:0}
.mi-landing .cin-badge{position:absolute;z-index:7;background:#fff;border:1px solid #e2e2e2;border-radius:14px;box-shadow:0 14px 30px rgba(0,0,0,.14);padding:10px 14px;font-size:12px;font-weight:700;display:flex;align-items:center;gap:8px;white-space:nowrap}
.mi-landing .cin-badge small{font-weight:500;color:#666}
.mi-landing .cb1{top:-22px;left:-30px;transform:rotate(-4deg)}
.mi-landing .cb2{top:-20px;right:-24px;transform:rotate(4deg)}
.mi-landing .cb3{bottom:-22px;left:8%;transform:rotate(3deg)}
.mi-landing .cb4{bottom:-20px;right:6%;transform:rotate(-3deg)}
.mi-landing .cb-chart{display:flex;align-items:end;gap:3px;height:26px}
.mi-landing .cb-chart i{width:7px;border-radius:3px;background:linear-gradient(180deg,#29b6ff,#167dff);display:block}
@media(max-width:1024px){
.mi-landing .cinema-frame{width:88vw}
.mi-landing .cb1{left:-6px}.cb2{right:-6px}
}
@media(max-width:1024px){
.mi-landing .nav{padding:14px 18px}.nav-links{display:none}.hamb{display:block}
.mi-landing section.block, .mi-landing .footer{padding-left:18px;padding-right:18px}
.mi-landing .grid3{grid-template-columns:1fr 1fr}.dash{grid-template-columns:170px 1fr}
.mi-landing .introw{grid-template-columns:repeat(4,1fr)}.testi{grid-template-columns:1fr 1fr}.pgrid{grid-template-columns:1fr;max-width:540px}.foot-top{grid-template-columns:1fr}
.mi-landing .sticky{width:150px;font-size:15px}.paper,.paper2{display:none}
}
@media(max-width:640px){
.mi-landing .hero{padding:8px 8px 0}.hero-inner{padding-top:120px;height:calc(100vh - 8px);min-height:calc(100vh - 8px)}.cinema-frame{width:82vw;max-width:82vw}
.mi-landing .rem-stack{right:8px;width:172px}.tasks-hero{left:8px;width:250px}.integ-hero{right:8px;width:262px}
.mi-landing .sol-grid{grid-template-columns:1fr}.blue{padding:14px 10px 0}.dash{grid-template-columns:1fr}.side{display:none}.grid3{grid-template-columns:1fr}
.mi-landing .introw{grid-template-columns:repeat(2,1fr)}.testi{grid-template-columns:1fr}.fapp{width:62px;height:62px}.float20{display:none}
.mi-landing .arow{grid-template-columns:18px 1fr 90px}
}
@media(max-width:860px){
.mi-landing .fgrid, .mi-landing .fgrid2{grid-template-columns:1fr}
.mi-landing .top-row{flex-direction:column}
}

/* Reveal-on-scroll (replaces GSAP for the port). */
.mi-landing .mi-reveal{opacity:0;transform:translateY(26px);
transition:opacity .7s ease,transform .7s ease}
.mi-landing .mi-reveal.on{opacity:1;transform:none}
.mi-landing .avatars img{width:32px;height:32px;border-radius:50%;
object-fit:cover;border:2px solid #fff;margin-left:-8px}
.mi-landing .mchip img{width:120px;height:34px;object-fit:contain}
.mi-landing .fsoc img{width:22px;height:22px;object-fit:contain;
border-radius:6px}
.mi-landing .cal-photo{width:100%;height:120px;object-fit:cover;
border-radius:12px}`;
export default landingCss;
