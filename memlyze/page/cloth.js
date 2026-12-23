// Thread sewn on linen, lying on a table. The scene is drawn as a height map with colours, then lit once.
// Nothing is drawn while nothing changes, and only the strip that did change is drawn again.
function Cloth(canvas) {
  const gl = canvas.getContext('webgl2', {antialias: false, alpha: false, preserveDrawingBuffer: true});
  if (!gl) return null;
  const HMAX = 40;
  const NOISE = `
float h1(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float n2(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
float fb(vec2 p){float s=0.,a=.5;for(int i=0;i<4;i++){s+=a*n2(p);p=mat2(1.6,1.2,-1.2,1.6)*p+3.7;a*=.5;}return s/.9375;}
float fold(vec2 p,vec2 e){return (fb(p*.0055)-.5)*7.*smoothstep(0.,60.,e.x-p.x+30.)*smoothstep(0.,60.,e.y-p.y+30.);}
vec2 pk(float h){h=clamp(h/${HMAX}.,0.,.99999)*255.;return vec2(floor(h)/255.,fract(h));}
`;
  const HEAD = '#version 300 es\nprecision highp float;precision highp int;\n';
  const program = (vs, fs) => {
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, HEAD + vs], [gl.FRAGMENT_SHADER, HEAD + fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s)); gl.attachShader(p, s);
    }
    ['a0', 'a1', 'a2', 'a3'].forEach((n, i) => gl.bindAttribLocation(p, i, n)); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(p));
    const u = {}; for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const a = gl.getActiveUniform(p, i); u[a.name] = gl.getUniformLocation(p, a.name); }
    return {p, u};
  };
  const FULL = 'void main(){gl_Position=vec4(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.,0,1);}';

  // 1. linen on a table: height and colour
  const ground = program(FULL, NOISE + `
uniform vec2 S,edge;uniform float px;layout(location=0) out vec4 C;layout(location=1) out vec4 G;
const float P=2.9;
void yarn(float across,float along,float par,out float h,out vec2 id){float w=(n2(vec2(floor(across/P)*3.1,along*.013))-.5)*1.5;float q=across/P+w*.16;float i=floor(q),f=fract(q)-.5;
 float thick=.50+.16*(n2(vec2(i*7.3+par*31.,along*.035))-.35)+.05*(n2(vec2(i*3.3,along*.3))-.5);float r=clamp(1.-f*f/(thick*thick),0.,1.);
 float up=cos(3.14159*(along/P+i+par));h=sqrt(r)*1.35+up*.92;h+=(n2(vec2(f*9.+i*5.+along*.16,along*.42))-.5)*.62;if(r<=0.)h=-1.;id=vec2(i,par);}
void main(){vec2 p=gl_FragCoord.xy/px;p.y=S.y-p.y;float e=edge.x+(n2(vec2(2.,p.y*.012))-.5)*7.+(n2(vec2(5.,floor(p.y/P)))-.5)*1.6,eb=edge.y+(n2(vec2(p.x*.012,8.))-.5)*7.+(n2(vec2(floor(p.x/P),3.))-.5)*1.6;
 if(p.x<e&&p.y<eb){vec2 q=p+vec2((n2(p*.018)-.5)*5.,(n2(p*.016+9.)-.5)*5.);float a,b;vec2 ia,ib;yarn(q.x,q.y,0.,a,ia);yarn(q.y,q.x,1.,b,ib);float h=max(a,b);vec2 id=a>b?ia:ib;
  float lum=.93+.16*(h1(id*1.7+3.)-.5)+.10*(n2(vec2(id.x*3.,(a>b?q.y:q.x)*.05))-.5);vec3 c=vec3(.865,.825,.745)*mix(1.,lum,.7);c=mix(c,vec3(.55,.46,.33),smoothstep(.80,.93,n2(vec2(id.x*9.1+id.y*40.,(a>b?q.y:q.x)*.11)))*.12);
  c*=1.-.15*smoothstep(.2,-1.2,h);float z=3.4+.55*max(h,-1.4)+fold(p,edge);C=vec4(c,0.);G=vec4(pk(z),0,0);gl_FragDepth=1.-z/${HMAX}.;}
 else{C=vec4(1,1,1,1);G=vec4(pk(1.),0,1);gl_FragDepth=1.-1./${HMAX}.;}}`);

  // 2. thread: a real two-ply twist, as height
  const thread = program(`
in vec4 a0,a1,a2,a3;uniform vec2 S;uniform float sway;out vec4 v0,v1,v2,v3;
void main(){v0=a0;v1=a1;v2=a2;v3=a3;vec2 p=a0.xy;float t=max(a1.w-1.,0.);p.y+=sway*t*t*(14.+10.*sin(a2.w*9.));gl_Position=vec4(p.x/S.x*2.-1.,1.-p.y/S.y*2.,0,1);}`, NOISE + `
in vec4 v0,v1,v2,v3; // xy, side, along | radius, height, stitch 0-1 or -1, when | rgb, seed | angle, kind (0 twisted, 1 loose fibre, 2 satin)
uniform float now;uniform vec2 edge;layout(location=0) out vec4 C;layout(location=1) out vec4 G;
void main(){float when=v1.w<0.||v1.w>1.?v1.w:v1.w*.97+.03*h1(vec2(floor(v0.y/7.),3.));if(when>now)discard;float r=v1.x,sd=v2.w,s=v0.w,z=v1.y+fold(v0.xy,edge),a=v1.z;vec3 c=v2.rgb;
 if(v3.y>.5&&v3.y<1.5){float h=z+r*sqrt(max(0.,1.-v0.z*v0.z));C=vec4(c,v3.x);G=vec4(pk(h),.5,0);gl_FragDepth=1.-h/${HMAX}.;return;}
 float R=r;if(a>=0.){float k=pow(max(sin(3.14159*a),0.),.42);z+=(k-.62)*r*1.25;R=r*(.74+.26*k);}
 if(v3.y>1.5){float v=v0.z*1.12;if(abs(v)>1.)discard;float f=n2(vec2(v*5.+sd*60.,s*.09)),g=n2(vec2(v*11.+sd*20.,s*.3));float h=z+R*sqrt(1.-v*v)*.9+(f-.5)*r*.30+(g-.5)*r*.12;c*=.84+.30*f+.10*(sd-.5);
  C=vec4(c,v3.x);G=vec4(pk(h),1,0);gl_FragDepth=1.-clamp(h,0.,${HMAX}.)/${HMAX}.;return;}
 R*=.95+.10*n2(vec2(s*.05,sd*17.));float y=v0.z*r*1.12;float ph=s/(r*7.4)*6.28318+sd*40.;float best=-9.;float loc=0.,side=0.;
 for(int j=0;j<2;j++){float al=ph+float(j)*3.14159;float yc=cos(al)*R*.47,zc=sin(al)*R*.47,rp=R*.60,d=(y-yc)/rp;if(abs(d)<1.){float h=zc+rp*sqrt(1.-d*d);if(h>best){best=h;loc=d;side=float(j);}}}
 if(best<-8.)discard;
 float fib=n2(vec2(loc*5.2+side*9.+sd*70.+s*.05/r*2.,s*.10/r*2.6)),fin=n2(vec2(loc*13.+s*.2,s*.55+sd*90.));
 float h=z+best+(fib-.5)*r*.17+(fin-.5)*r*.09;
 c*=.86+.26*fib+.10*(fin-.5)+.10*(n2(vec2(s*.012,sd*33.))-.5);c*=1.-.30*smoothstep(.62,1.,abs(loc));if(a>=0.)c*=1.-.35*smoothstep(.10,.0,min(a,1.-a));
 C=vec4(c,v3.x);G=vec4(pk(h),1,0);gl_FragDepth=1.-clamp(h,0.,${HMAX}.)/${HMAX}.;}`);

  // 3. light: normals, soft shadow, contact shade, sheen, all from the height
  const light = program(FULL, NOISE + `
uniform sampler2D C,G;uniform vec2 S;uniform float px;uniform vec3 table;out vec4 O;
float H(vec2 p){vec4 g=texelFetch(G,clamp(ivec2(p),ivec2(0),textureSize(G,0)-1),0);return (floor(g.x*255.+.5)+g.y)/255.*${HMAX}.;}
void main(){vec2 f=gl_FragCoord.xy;vec4 al=texelFetch(C,ivec2(f),0);float h=H(f),yarnm;vec4 gt=texelFetch(G,ivec2(f),0);yarnm=gt.z;bool hair=yarnm>.3&&yarnm<.7;
 vec2 g=vec2(H(f+vec2(1,0))-H(f-vec2(1,0)),H(f+vec2(0,1))-H(f-vec2(0,1)))*.5*px;vec2 g2=vec2(H(f+vec2(2,0))-H(f-vec2(2,0)),H(f+vec2(0,2))-H(f-vec2(0,2)))*.25*px;g=mix(g,g2,.5);g=clamp(g,-3.2,3.2);
 vec3 n=normalize(vec3(-g*(hair?.12:.80),1.));vec3 L=normalize(vec3(-.60,.62,.60));
 float ig=fract(52.9829189*fract(dot(f,vec2(.06711056,.00583715))));
 float sh=1.,t=.7+ig*.9;vec2 dir=normalize(L.xy);float sl=L.z/length(L.xy);
 for(int i=0;i<22;i++){float d=H(f+dir*t*px)-(h+.25+t*sl);sh=min(sh,1.-clamp(d/(.35+t*.11),0.,1.));t+=.55+t*.13;}
 float ao=0.;for(int i=0;i<14;i++){float a=(float(i)+ig)*2.39996,r=1.3+float(i)*.95;float d=H(f+vec2(cos(a),sin(a))*r*px)-h;ao+=clamp(d/r-.05,0.,1.3);}ao=exp(-ao*(hair?.05:.17));
 if(gt.w>.5){float k=(.70*sh+.30)*(.45+.55*ao);O=vec4(table*mix(vec3(.74,.80,.88),vec3(1),k)*pow(k,.62)+(h1(f+7.)-.5)*.010,1);return;}
 vec3 c=pow(al.rgb,vec3(2.2));if(yarnm>.3)c=mix(vec3(dot(c,vec3(.3,.5,.2))),c,.93)*.56;float nl=dot(n,L);float dif=max(nl,0.)*.86+max(nl+.35,0.)*.14*yarnm;
 vec2 uv=vec2(f.x/px/S.x,1.-f.y/px/S.y);float pool=1.10-.36*smoothstep(.1,1.25,length((uv-vec2(.30,.24))*vec2(1.,.82)));
 vec3 key=vec3(1.0,.945,.86)*2.20*pool,sky=vec3(.66,.76,.90)*.58;
 vec3 col=c*(key*dif*sh+sky*ao*(.62+.38*n.y+.2*n.z)+key*.10*ao);
 if(yarnm>.5){float an=al.a*3.14159;vec3 T=normalize(vec3(cos(an),-sin(an),-(g.x*cos(an)-g.y*sin(an))*-.8));vec3 hv=normalize(L+vec3(0,0,1));float th=dot(T,hv);float sp=(hair?0.:1.)*pow(sqrt(max(0.,1.-th*th)),44.)*max(n.z,0.)*smoothstep(-.05,.45,nl);
  col+=key*sp*sh*(c*.42+.022);col+=c*c*key*.16*sh*max(0.,1.-n.z);}
 col*=.92;col=col*(2.51*col+.03)/(col*(2.43*col+.59)+.14);col=pow(clamp(col,0.,1.),vec3(1./2.2));col+=(h1(f+7.)-.5)*.012;O=vec4(col,1);}`);
  const copy = program(FULL, `uniform sampler2D C;uniform vec2 R;out vec4 O;void main(){O=vec4(texture(C,gl_FragCoord.xy/R).rgb,1);}`);

  const buf = gl.createBuffer(), vao = gl.createVertexArray(), none = gl.createVertexArray();
  gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  for (let i = 0; i < 4; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 64, i * 16); }
  let count = 0, w = 0, h = 0, ss = 2, T = null, edge = [0, 0], tone = [.7, .75, .75];
  const tex = (W, H, f) => { const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, W, H); for (const k of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, k, f); for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, k, gl.CLAMP_TO_EDGE); return t; };
  const alloc = () => {
    if (T) { [T.c, T.g, T.o].forEach(t => gl.deleteTexture(t)); [T.f, T.fo].forEach(f => gl.deleteFramebuffer(f)); gl.deleteRenderbuffer(T.d); }
    const W = Math.round(w * ss), H = Math.round(h * ss); T = {W, H, c: tex(W, H, gl.NEAREST), g: tex(W, H, gl.NEAREST), o: tex(W, H, gl.LINEAR), d: gl.createRenderbuffer(), f: gl.createFramebuffer(), fo: gl.createFramebuffer()};
    gl.bindRenderbuffer(gl.RENDERBUFFER, T.d); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, W, H);
    gl.bindFramebuffer(gl.FRAMEBUFFER, T.f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, T.c, 0); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT1, gl.TEXTURE_2D, T.g, 0); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, T.d); gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1]);
    gl.bindFramebuffer(gl.FRAMEBUFFER, T.fo); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, T.o, 0);
  };
  return {
    size(W, H, dpr, scale, at, colour) { w = W; h = H; edge = at; tone = colour; ss = Math.min(scale, 8192 / Math.max(W, H), gl.getParameter(gl.MAX_TEXTURE_SIZE) / Math.max(W, H)); canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr); alloc(); },
    load(data) { gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW); count = data.length / 16; },
    settle() { gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); },  // wait until everything asked for is on screen
    // now: 0 to 1 while sewing, 1 to 2 while the loose ends run out. x0, x1: the only part that changed.
    draw(now = 9, sway = 0, x0 = 0, x1 = w) {
      const a = Math.max(0, Math.floor(x0 * ss)), n = Math.min(T.W, Math.ceil(x1 * ss)) - a; if (n <= 0) return;
      gl.enable(gl.SCISSOR_TEST); gl.scissor(a, 0, n, T.H);
      gl.bindFramebuffer(gl.FRAMEBUFFER, T.f); gl.viewport(0, 0, T.W, T.H); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.clear(gl.DEPTH_BUFFER_BIT);
      gl.useProgram(ground.p); gl.bindVertexArray(none); gl.uniform2f(ground.u.S, w, h); gl.uniform1f(ground.u.px, ss); gl.uniform2f(ground.u.edge, ...edge); gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.useProgram(thread.p); gl.bindVertexArray(vao); gl.uniform2f(thread.u.S, w, h); gl.uniform1f(thread.u.now, now); gl.uniform1f(thread.u.sway, sway); gl.uniform2f(thread.u.edge, ...edge); gl.drawArrays(gl.TRIANGLES, 0, count);
      gl.disable(gl.DEPTH_TEST); gl.bindVertexArray(none); gl.bindFramebuffer(gl.FRAMEBUFFER, T.fo); gl.useProgram(light.p);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, T.c); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, T.g); gl.uniform1i(light.u.C, 0); gl.uniform1i(light.u.G, 1); gl.uniform2f(light.u.S, w, h); gl.uniform1f(light.u.px, ss); gl.uniform3f(light.u.table, ...tone); gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.disable(gl.SCISSOR_TEST); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, canvas.width, canvas.height); gl.useProgram(copy.p); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, T.o); gl.uniform1i(copy.u.C, 0); gl.uniform2f(copy.u.R, canvas.width, canvas.height); gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
  };
}

// Turns paths into triangles for the thread shader.
function Sewing() {
  const out = [], plain = []; let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  // path: [x, y, height, when, stitch] points
  const strip = (pts, r, col, {kind = 0, sd = rnd()} = {}) => {
    if (kind != 1) plain.push([pts, r, col]);
    let s = 0, prev = null; const wide = kind == 1 ? 1 : 1.12;
    for (let i = 0; i < pts.length; i++) {
      const p = pts[i], a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)]; const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1, nx = -dy / l, ny = dx / l;
      if (i) s += Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]); let an = Math.atan2(dy, dx) / Math.PI; an = (an + 2) % 1;
      const v = k => [p[0] + nx * r * wide * k, p[1] + ny * r * wide * k, k, s, r, p[2], p[4] ?? -1, p[3], ...col, sd, an, kind, 0, 0]; const q = [v(-1), v(1)];
      if (prev) out.push(...prev[0], ...prev[1], ...q[0], ...q[0], ...prev[1], ...q[1]); prev = q;
    }
  };
  const fuzz = (x, y, z, k, r, col, dir) => { // one stray fibre
    const a = dir + (rnd() - .5) * 1.5, len = r * (1.2 + rnd() * 2.6), c = (rnd() - .5) * 2.2, pts = []; let X = x + (rnd() - .5) * r, Y = y + (rnd() - .5) * r * 1.6, A = a;
    for (let i = 0; i <= 4; i++) { pts.push([X, Y, z + r * .55 + i * .25, k]); X += Math.cos(A) * len / 4; Y += Math.sin(A) * len / 4; A += c / 4; } strip(pts, .27, col.map(v => Math.min(1, v * 1.12 + .05)), {kind: 1});
  };
  return {out, plain, rnd, strip, fuzz};
}
