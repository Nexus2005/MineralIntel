/** login.html WebGL water-ripple engine (runs against #mi-water). */
export const loginRippleJs = `
function show(id){['v-signin','v-signup','v-reset'].forEach(v=>document.getElementById(v).classList.toggle('hidden',v!==id))}
if(new URLSearchParams(location.search).get('mode')==='signup')show('v-signup');
// ---- water ripple (same engine as UI reference, water-blue palette) ----
(function(){
const canvas=document.getElementById('water'),host=document.getElementById('waterHost');
const gl=canvas.getContext('webgl',{antialias:false,alpha:false});
if(!gl)return;
const VS='attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}';
const FS='precision highp float;uniform vec2 u_res;uniform float u_time;uniform vec4 u_r[12];uniform int u_n;'
+'float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}'
+'float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}'
+'float fbm(vec2 p){float v=0.,a=.5;for(int i=0;i<5;i++){v+=a*noise(p);p*=2.03;a*=.5;}return v;}'
+'void main(){vec2 uv=gl_FragCoord.xy/u_res;vec2 st=uv*vec2(u_res.x/u_res.y,1.)*2.2;float t=u_time*.25;'
+'vec2 w=vec2(fbm(st+t),fbm(st-t*1.3));float rip=0.;'
+'for(int i=0;i<12;i++){if(i>=u_n)break;vec4 R=u_r[i];vec2 rp=R.xy*vec2(u_res.x/u_res.y,1.)*2.2;float age=u_time-R.z;if(age<0.||age>4.)continue;'
+'float d=distance(st+w*.6,rp);rip+=sin(d*28.-age*9.)*exp(-d*4.5)*exp(-age*1.8)*R.w;}'
+'vec2 duv=st+w*.9+rip*.9;float m=fbm(duv+t*.6);float m2=fbm(duv*1.7-t*.4);'
+'vec3 deep=vec3(.02,.13,.27),mid=vec3(.08,.45,.85),foam=vec3(.55,.85,1.),mist=vec3(.85,.95,1.);'
+'vec3 col=mix(deep,mid,smoothstep(.2,.75,m));col=mix(col,foam,smoothstep(.55,.95,m2)*.55);'
+'col+=mist*pow(max(rip,0.),2.)*.9;col+=vec3(.3,.7,1.)*exp(-abs(m-.5)*8.)*.12;'
+'vec2 g=fract(gl_FragCoord.xy/26.)-.5;float dot_=smoothstep(.28,.1,length(g))*(.25+.5*m2);col+=vec3(.5,.8,1.)*dot_*.35;'
+'vec2 vc=uv-.5;col*=1.-dot(vc,vc)*1.1;gl_FragColor=vec4(col,1.);}';
function sh(tp,src){const s=gl.createShader(tp);gl.shaderSource(s,src);gl.compileShader(s);return s}
const pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,VS));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,FS));gl.linkProgram(pr);gl.useProgram(pr);
const bf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,bf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
const lc=gl.getAttribLocation(pr,'p');gl.enableVertexAttribArray(lc);gl.vertexAttribPointer(lc,2,gl.FLOAT,false,0,0);
const uR=gl.getUniformLocation(pr,'u_res'),uT=gl.getUniformLocation(pr,'u_time'),uN=gl.getUniformLocation(pr,'u_n'),uV=gl.getUniformLocation(pr,'u_r[0]');
const MX=12;let rp_=[];
function rs(){const r=host.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2);canvas.width=Math.max(2,r.width*d);canvas.height=Math.max(2,r.height*d);gl.viewport(0,0,canvas.width,canvas.height)}
addEventListener('resize',rs);rs();
function push(x,y,s){const r=canvas.getBoundingClientRect();rp_.push({x:(x-r.left)/r.width,y:1-(y-r.top)/r.height,t:perf(),s:s||1});if(rp_.length>MX)rp_.shift()}
let last=0;host.addEventListener('pointermove',function(e){const n=performance.now();if(n-last<28)return;last=n;const dx=e.movementX||0,dy=e.movementY||0;push(e.clientX,e.clientY,Math.min(1.6,.5+Math.hypot(dx,dy)/22))},{passive:true});
host.addEventListener('pointerdown',function(e){push(e.clientX,e.clientY,1.6)});
setInterval(function(){const r=canvas.getBoundingClientRect();push(r.left+r.width*(.2+Math.random()*.6),r.top+r.height*(.2+Math.random()*.6),.5)},2600);
const st=performance.now(),perf=function(){return (performance.now()-st)/1000};
(function fr(){requestAnimationFrame(fr);const t=perf();rp_=rp_.filter(function(R){return t-R.t<4});const a=new Float32Array(MX*4);rp_.forEach(function(R,i){a.set([R.x,R.y,R.t,R.s],i*4)});gl.uniform2f(uR,canvas.width,canvas.height);gl.uniform1f(uT,t);gl.uniform1i(uN,rp_.length);gl.uniform4fv(uV,a);gl.drawArrays(gl.TRIANGLES,0,3)})();
})();
`;
