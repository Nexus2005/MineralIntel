/** login.html theme CSS, scoped under .mi-login (generated). */
const loginCss = `
*{margin:0;padding:0;box-sizing:border-box}
.mi-login{font-family:'Inter',-apple-system,'Segoe UI',Roboto,Arial,sans-serif;background:#eef4fb;color:#111;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:28px;flex-direction:column}
.mi-login .login-wrap{width:100%;max-width:1280px;display:grid;grid-template-columns:1.05fr .95fr;gap:0;background:#fff;border-radius:28px;overflow:hidden;box-shadow:0 40px 100px rgba(20,60,120,.16);min-height:640px}
/* LEFT water panel */
.mi-login .water-col{position:relative;overflow:hidden;background:#0b3b66;padding:56px 48px;display:flex;flex-direction:column;justify-content:center;min-height:640px}
.mi-login #mi-water{position:absolute;inset:0;width:100%;height:100%;display:block}
.mi-login .water-inner{position:relative;z-index:3}
.mi-login .eyebrow{display:inline-block;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.35);color:#eaf4ff;font-size:12.5px;font-weight:600;border-radius:99px;padding:7px 16px;backdrop-filter:blur(6px)}
.mi-login .water-inner h1{color:#fff;font-size:clamp(34px,3.6vw,54px);line-height:1.06;letter-spacing:-.03em;margin-top:20px}
.mi-login .water-inner h1 span{color:#7cc4ff}
.mi-login .water-inner p{color:#cfe3f7;font-size:15.5px;margin-top:16px;max-width:420px;line-height:1.6}
.mi-login .script{font-family:'Caveat',cursive;color:#fff;font-size:26px;opacity:.9;margin-top:34px;line-height:1.1}
.mi-login .script span{color:#7cc4ff}
.mi-login .quote{font-family:'Caveat',cursive;color:#dceeff;font-size:19px;opacity:.85;margin-top:14px;line-height:1.25;max-width:380px}
/* floating popups on water */
.mi-login .pop{position:absolute;z-index:4;background:rgba(255,255,255,.94);border-radius:16px;box-shadow:0 18px 44px rgba(0,20,50,.35);padding:12px 16px;display:flex;gap:12px;align-items:center;animation:bob 5s ease-in-out infinite}
.mi-login .pop small{color:#777;font-size:11px}.pop b{font-size:14px}
.mi-login .pop img{width:34px;height:34px;object-fit:contain}
.mi-login .pop .up{background:#e6f9ec;color:#16a34a;font-weight:800;border-radius:8px;padding:3px 8px;font-size:12px}
@keyframes bob{0%,100%{transform:translateY(0) rotate(var(--r,0deg))}50%{transform:translateY(-12px) rotate(var(--r,0deg))}}
.mi-login .pop1{top:64px;right:44px;--r:4deg}
.mi-login .pop2{top:46%;left:36px;--r:-5deg;animation-delay:1.2s}
.mi-login .pop3{bottom:70px;right:60px;--r:3deg;animation-delay:2.1s}
.mi-login .hint{position:absolute;bottom:18px;left:0;right:0;text-align:center;color:rgba(255,255,255,.75);font-size:12px;z-index:3}
/* RIGHT form card */
.mi-login .form-col{background:#fff;padding:56px 60px;display:flex;flex-direction:column;justify-content:center}
.mi-login .form-col h2{font-size:30px;letter-spacing:-.02em;text-align:center}
.mi-login .form-col .sub{color:#777;text-align:center;margin:8px 0 26px;font-size:14.5px}
.mi-login .soc{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.mi-login .soc button{display:flex;align-items:center;justify-content:center;gap:10px;border:1px solid #e3e3e3;background:#fff;border-radius:12px;padding:12px;font-size:14px;font-weight:500;cursor:pointer}
.mi-login .soc button:hover{background:#f7f9fc}
.mi-login .soc img{width:20px;height:20px;object-fit:contain}
.mi-login .meta-mark{font-size:20px;color:#167dff;font-weight:800}
.mi-login .or{display:flex;align-items:center;gap:12px;color:#999;font-size:13px;margin:22px 0}
.mi-login .or::before, .mi-login .or::after{content:'';flex:1;height:1px;background:#e8e8e8}
.mi-login label.f{display:block;margin-bottom:16px;font-size:13.5px;font-weight:600}
.mi-login label.f input{width:100%;margin-top:8px;border:1px solid #e3e3e3;border-radius:12px;padding:13px 14px;font-size:14px;font-family:inherit;outline:none}
.mi-login label.f input:focus{border-color:#167dff;box-shadow:0 0 0 3px rgba(22,125,255,.12)}
.mi-login .pw-wrap{position:relative}
.mi-login .pw-wrap button{position:absolute;right:12px;top:50%;transform:translateY(-50%);border:0;background:none;cursor:pointer;color:#888;font-size:16px}
.mi-login .forgot{text-align:right;margin:-6px 0 16px}
.mi-login .forgot a{color:#167dff;font-size:13.5px;text-decoration:none}
.mi-login .signbtn{width:100%;background:#167dff;color:#fff;border:0;border-radius:12px;padding:15px;font-size:16px;font-weight:600;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:10px}
.mi-login .signbtn:hover{background:#0f64d6}
.mi-login .err{color:#dc2626;font-size:13.5px;margin:0 0 12px}.mi-login .rem{display:flex;align-items:center;gap:8px;font-size:13.5px;color:#555;margin-top:14px}
.mi-login .new{border-top:1px solid #eee;margin-top:22px;padding-top:18px;text-align:center;color:#777;font-size:13.5px}
.mi-login .createbtn{display:block;text-align:center;margin-top:12px;background:#f1f6fd;color:#167dff;font-weight:600;border-radius:12px;padding:13px;text-decoration:none;font-size:14.5px}
.mi-login .rule{border:0;border-top:1px solid #eee;margin:18px 0}
.mi-login .linklike{background:none;border:0;color:#167dff;cursor:pointer;font-size:13.5px;font-family:inherit}
.mi-login .swap{text-align:center;font-size:13.5px;color:#555;margin-top:12px}
.mi-login .legal{font-size:12px;color:#888;text-align:center;margin-top:22px;line-height:1.6}
.mi-login .legal a{color:#555}
.mi-login .legal span{color:#cfe3f7;text-decoration:underline}
.mi-login .login-wrap{position:relative}
.mi-login .backbtn{position:fixed;top:20px;left:20px;z-index:50;display:inline-flex;align-items:center;gap:8px;padding:7px 7px 7px 18px;font-size:16px;font-weight:600;background:rgba(249,250,251,.88);backdrop-filter:blur(8px);border:2px solid #eef2f6;border-radius:99px;color:#111;text-decoration:none;overflow:hidden;isolation:isolate;box-shadow:0 10px 25px rgba(0,0,0,.18)}
.mi-login .backbtn::before{content:'';position:absolute;left:-18%;top:50%;translate:0 -50%;width:42px;height:42px;border-radius:50%;background:#167dff;transition:all .7s ease;z-index:-1}
.mi-login .backbtn:hover{color:#f9fafb}
.mi-login .backbtn:hover::before{left:0;width:130%;height:320%}
.mi-login .backbtn svg{width:30px;height:30px;padding:6px;border:1px solid #4b5563;border-radius:50%;transform:rotate(-45deg);transition:all .3s linear}
.mi-login .backbtn:hover svg{transform:rotate(-135deg);background:#f9fafb;border-color:transparent}
.mi-login .hidden{display:none !important}
@media(max-width:900px){.mi-login .login-wrap{grid-template-columns:1fr}.mi-login .water-col{min-height:460px;padding:40px 28px}.mi-login .form-col{padding:40px 28px}.mi-login .pop2{left:16px}.mi-login .pop1{right:16px}.mi-login .pop3{right:20px}}`;
export default loginCss;
