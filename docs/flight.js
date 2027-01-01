// Rocket-ship flight into a galaxy photo. The photo's real stars get made-up depths; the camera flies straight in.
// u = how many times the view has doubled (0 = whole photo, 2 = 4x closer, and so on). Camera position p = 1 - 2^-u; the galaxy sits at 1.
class Flight {
  static IN = 10; static HOME = 6;
  constructor(canvas, img) { this.c = canvas; this.img = img; this.u = 0; }
  // Share of the trip done at time s (0 to 1): the first stretch in 3 seconds, then a slower cruise and a soft stop.
  into(s) {
    if (!this.T) { const k = (a, b, t) => { t = Math.min(1, Math.max(0, (t - a) / (b - a))); return t * t * (3 - 2 * t); }, N = 1000;
      const rush = t => k(0, 1.3, t) * (1 - k(1.8, 4.6, t)), cruise = t => k(1.8, 4.6, t) * (1 - k(7, 10, t)), A = [0], C = [0];
      for (let i = 1; i <= N; i++) { const t = (i - .5) / N * 10; A[i] = A[i - 1] + rush(t); C[i] = C[i - 1] + cruise(t); }
      const a3 = A[300], c3 = C[300], a7 = A[N] - a3, c7 = C[N] - c3, det = a3 * c7 - a7 * c3, m = Math.log2(this.d.mid) / this.end,
        x = (m * c7 - (1 - m) * c3) / det, y = ((1 - m) * a3 - m * a7) / det;
      this.T = A.map((v, i) => v * x + C[i] * y); }
    const f = Math.min(1, Math.max(0, s)) * 1000, i = Math.min(999, f | 0); return this.T[i] + (this.T[i + 1] - this.T[i]) * (f - i); }
  async load(dir) {
    const gl = this.gl = this.c.getContext('webgl2', { alpha: false, antialias: false });
    if (!gl) throw new Error('no webgl2');
    const pic = async f => { const i = new Image(); i.src = dir + f; await i.decode(); return i; };
    const [base, sheet, d] = await Promise.all([pic('base.jpg'), pic('stars.jpg'), fetch(dir + 'stars.json').then(r => r.json())]);
    this.d = d; this.end = Math.log2(d.end);
    this.tb = this.tex(base); this.ts = this.tex(sheet);
    this.pb = this.prog(`#version 300 es
      in vec2 q; uniform vec2 res,mid,size,ctr; uniform float s; out vec2 uv;
      void main(){ uv=q; vec2 P=mid+(q*size-ctr)*s; gl_Position=vec4(P/res*2.-1.,0,1); gl_Position.y*=-1.; }`, `#version 300 es
      precision highp float; in vec2 uv; uniform sampler2D t; uniform vec2 size; uniform float f; uniform vec3 sky; out vec4 o;
      vec3 cub(vec2 p){ p=p*size-.5; vec2 i=floor(p),x=p-i,w0=(1.-x)*(1.-x)*(1.-x)/6.,w1=(4.-6.*x*x+3.*x*x*x)/6.,w3=x*x*x/6.,w2=1.-w0-w1-w3,
        a=w0+w1,b=w2+w3,A=(i-.5+w1/a)/size,B=(i+1.5+w3/b)/size;
        return (texture(t,A).rgb*a.x+texture(t,vec2(B.x,A.y)).rgb*b.x)*a.y+(texture(t,vec2(A.x,B.y)).rgb*a.x+texture(t,B).rgb*b.x)*b.y; }
      void main(){ vec2 e=min(uv,1.-uv)*vec2(size.x/size.y,1.); float v=f>0.?smoothstep(0.,f,min(e.x,e.y)):1.;
        o=vec4(mix(sky,mix(texture(t,uv).rgb,cub(uv),min(1.,f*8.)),v),1); }`);
    this.ps = this.prog(`#version 300 es
      in vec2 q; in vec4 a; in vec4 b; in vec4 col; uniform vec2 res,mid,sheet; uniform float s,p; out vec2 uv,k; out vec4 g; out float al;
      // a = x,y from the galaxy centre, radius, depth; b = sheet x,y, growth, amount of glow
      void main(){ float z=a.w-p, m=a.w/max(z,1e-3), gr=min(pow(m,b.z),9.); k=q*2.-1.; float n=a.z+.5;
        float soft=b.w*smoothstep(2.2,10.,gr); uv=(b.xy+.0+q*2.*n)/sheet; g=vec4(col.rgb,soft);
        al=smoothstep(.004,.05,z)/pow(gr,.35);
        vec2 P=mid+a.xy*m*s+k*n*s*gr*(1.+soft*.6); gl_Position=z<=.004?vec4(9,9,9,1):vec4(P/res*2.-1.,0,1); gl_Position.y*=-1.; }`, `#version 300 es
      precision highp float; in vec2 uv,k; in vec4 g; in float al; uniform sampler2D t; out vec4 o;
      void main(){ float r=min(1.,length(k)), h=(1.-r*r); vec3 glow=(mix(g.rgb,vec3(1),.3)*(.6*h*h*h+.35*exp(-r*r*18.))+vec3(.7)*exp(-r*r*90.));
        o=vec4(mix(texture(t,uv).rgb,glow,g.a)*al,1); }`);
    const quad = this.buf(new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]));
    this.vb = gl.createVertexArray(); gl.bindVertexArray(this.vb); this.attr(this.pb, 'q', quad, 2, 0, 0, 0);
    this.vs = gl.createVertexArray(); gl.bindVertexArray(this.vs); this.attr(this.ps, 'q', quad, 2, 0, 0, 0);
    this.sb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.sb);
    ['a', 'b', 'col'].forEach((n, i) => this.attr(this.ps, n, this.sb, 4, 48, i * 16, 1));
    this.ready = true;
  }
  tex(im) { const g = this.gl, t = g.createTexture(); g.bindTexture(g.TEXTURE_2D, t); g.pixelStorei(g.UNPACK_COLORSPACE_CONVERSION_WEBGL, g.NONE);
    g.texImage2D(g.TEXTURE_2D, 0, g.RGB8, g.RGB, g.UNSIGNED_BYTE, im);
    for (const k of [g.TEXTURE_WRAP_S, g.TEXTURE_WRAP_T]) g.texParameteri(g.TEXTURE_2D, k, g.CLAMP_TO_EDGE);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR); return t; }
  prog(v, f) { const g = this.gl, p = g.createProgram();
    for (const [k, src] of [[g.VERTEX_SHADER, v], [g.FRAGMENT_SHADER, f]]) { const s = g.createShader(k); g.shaderSource(s, src); g.compileShader(s);
      if (!g.getShaderParameter(s, g.COMPILE_STATUS)) throw new Error(g.getShaderInfoLog(s)); g.attachShader(p, s); }
    g.linkProgram(p); return p; }
  buf(a) { const g = this.gl, b = g.createBuffer(); g.bindBuffer(g.ARRAY_BUFFER, b); g.bufferData(g.ARRAY_BUFFER, a, g.STATIC_DRAW); return b; }
  attr(p, n, b, size, stride, off, div) { const g = this.gl, l = g.getAttribLocation(p, n); g.bindBuffer(g.ARRAY_BUFFER, b);
    g.enableVertexAttribArray(l); g.vertexAttribPointer(l, size, g.FLOAT, false, stride, off); g.vertexAttribDivisor(l, div); }
  // Give each star a depth so that stars keep leaving the screen all through the trip, whatever the screen's shape.
  fit() {
    const r = Math.min(devicePixelRatio || 1, 2), W = Math.round(this.c.clientWidth * r), H = Math.round(this.c.clientHeight * r), d = this.d;
    if (!W || (W === this.W && H === this.H)) return;
    this.c.width = this.W = W; this.c.height = this.H = H; this.s = Math.min(W / d.w, H / d.h);
    const hx = W / 2 / this.s, hy = H / 2 / this.s, a = new Float32Array(d.stars.length * 12);
    const edge = ([x, y]) => Math.min(.98, Math.max(Math.abs(x - d.cx) / hx, Math.abs(y - d.cy) / hy));
    const heroes = new Map(d.stars.map((q, i) => [i, q[5] * q[2], edge(q), q[7]]).filter(q => !q[3] && q[2] > .03 && q[2] < .5)
      .sort((a, b) => b[1] - a[1]).slice(0, Math.min(160, d.stars.length * .11)).map((q, n) => [q[0], n]));       // the brightest middle stars pass closest
    let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    d.stars.forEach(([x, y, rad, X, Y, amp, zone, stay, R, G, B], i) => {
      const dx = x - d.cx, dy = y - d.cy, e = edge([x, y]), hero = heroes.get(i);
      const t = hero === undefined ? .6 + rnd() * 8 : 1 + (hero * .618 % 1) * 7.6, near = rnd(), p = 1 - Math.pow(2, -this.end * this.into(t / Flight.IN));
      const swell = Math.min(1.4, Math.log(3.6 + 3 * near * near) / -Math.log(e));   // up to 4x to 7x its size by the time it leaves
      const bright = amp > 110 || (amp > 60 && near > .9);
      const depth = stay ? 1 : Math.min(.94, Math.max(.07, p / (1 - e)));
      a.set([dx, dy, rad, depth, X, Y, stay ? .5 : hero !== undefined ? swell : bright ? Math.min(.6, 1.1 / -Math.log(e)) : Math.min(.32, .6 / -Math.log(e)), hero !== undefined ? 1 : !stay && bright ? .5 : 0, R / 255, G / 255, B / 255, 1], i * 12);
    });
    this.gl.bindBuffer(this.gl.ARRAY_BUFFER, this.sb); this.gl.bufferData(this.gl.ARRAY_BUFFER, a, this.gl.STATIC_DRAW);
  }
  draw(u) {
    this.u = u; this.fit(); const g = this.gl, d = this.d, Z = Math.pow(2, u), p = 1 - 1 / Z, s = this.s, U = (P, n, ...v) => g['uniform' + v.length + 'f'](g.getUniformLocation(P, n), ...v);
    const mx = this.W / 2 + (d.cx - d.w / 2) * s / Z, my = this.H / 2 + (d.cy - d.h / 2) * s / Z;   // the galaxy's heart eases to the middle
    g.viewport(0, 0, this.W, this.H); const sky = d.sky.map(v => v / 255 * Math.min(1, u / .5)); g.clearColor(...sky, 1);   // bars beside the photo ease into its own sky color
    g.clear(g.COLOR_BUFFER_BIT);
    g.disable(g.BLEND); g.useProgram(this.pb); g.bindVertexArray(this.vb); g.bindTexture(g.TEXTURE_2D, this.tb);
    U(this.pb, 'res', this.W, this.H); U(this.pb, 'mid', mx, my); U(this.pb, 'size', d.w, d.h); U(this.pb, 'ctr', d.cx, d.cy); U(this.pb, 's', s * Z); U(this.pb, 'sky', ...sky);
    U(this.pb, 'f', Math.min(1, u / .5) * .22); g.drawArrays(g.TRIANGLE_STRIP, 0, 4);
    g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE); g.useProgram(this.ps); g.bindVertexArray(this.vs); g.bindTexture(g.TEXTURE_2D, this.ts);
    U(this.ps, 'res', this.W, this.H); U(this.ps, 'mid', mx, my); U(this.ps, 'sheet', d.sw, d.sh); U(this.ps, 's', s); U(this.ps, 'p', p);
    g.drawArraysInstanced(g.TRIANGLE_STRIP, 0, 4, d.stars.length);
  }
  fly(home) { return new Promise(done => {
    const from = this.u, T = home ? Flight.HOME : Flight.IN; let t = 0, last = 0; cancelAnimationFrame(this.raf);
    const step = now => { t += last ? Math.min(50, now - last) / 1000 : 0; last = now; const s = Math.min(1, t / T);
      this.draw(home ? from * (1 - s * s * s * (s * (6 * s - 15) + 10)) : this.end * this.into(s));
      if (s < 1) this.raf = requestAnimationFrame(step); else done(); };
    this.raf = requestAnimationFrame(step); }); }
  stop() { cancelAnimationFrame(this.raf); this.u = 0; }
}
