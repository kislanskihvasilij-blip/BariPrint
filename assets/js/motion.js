// BariPrint motion: hero paint (WebGL), liquid-metal CTAs (vendored Paper Shaders, lazy), MAX paint flood.
// Page transitions are CSS only (src/css/motion.css). Paired with motion.css; no dependencies.
(() => {
  const html = document.documentElement;
  const $$ = (s) => [...document.querySelectorAll(s)];
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const report = (e) => setTimeout(() => { throw e; });

  /* ---------- hero paint: domain-warped noise makes the paint flow, a swirl follows the pointer ---------- */
  const VS = 'attribute vec2 a;varying vec2 v;void main(){v=a*.5+.5;gl_Position=vec4(a,0,1);}';
  const FS = `precision mediump float;uniform sampler2D t;uniform vec2 r,k;uniform vec3 m;uniform float T;varying vec2 v;
float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f*=f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+1.),f.x),f.y);}
float b(vec2 p){return n(p)*.5+n(p*2.03+7.)*.25+n(p*4.01-3.)*.125;}
void main(){vec2 p=v,q=vec2(b(p*3.+T*.05),b(p*3.+vec2(5.2,1.3)-T*.04));
vec2 w=vec2(b(p*3.+4.*q+vec2(1.7,9.2)+T*.03),b(p*3.+4.*q+vec2(8.3,2.8)-T*.035));p+=(w-.5)*.04;
vec2 d=p-m.xy;d.x*=r.x/r.y;float a=m.z*1.6*exp(-dot(d,d)*14.),s=sin(a),c=cos(a);d=mat2(c,-s,s,c)*d;d.x*=r.y/r.x;p=m.xy+d;
gl_FragColor=texture2D(t,(p-.5)*k+.5);}`;

  function heroPaint() {
    const img = document.querySelector('.hero__frame img');
    if (!img || reduce || !('IntersectionObserver' in window)) return;
    const cv = document.createElement('canvas');
    const gl = cv.getContext('webgl', { alpha: false, antialias: false, depth: false, stencil: false });
    if (!gl) return;
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
    const pr = gl.createProgram();
    gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS));
    gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(pr);
    if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) return; // unsupported: the plain image stays
    gl.useProgram(pr);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    const U = (n) => gl.getUniformLocation(pr, n);
    const [uR, uK, uM, uT] = ['r', 'k', 'm', 'T'].map(U);
    const box = img.parentNode;
    const mouse = { x: 0.5, y: 0.5, z: 0, tx: 0.5, ty: 0.5, tz: 0 };
    let on = false, shown = false, raf = 0, t0 = performance.now(), seen = false;

    function size() {
      const dpr = Math.min(devicePixelRatio || 1, 1.5);
      const w = Math.round(box.clientWidth * dpr), h = Math.round(box.clientHeight * dpr);
      if (!w || !h) return;
      cv.width = w; cv.height = h;
      gl.viewport(0, 0, w, h);
      gl.uniform2f(uR, w, h);
      // object-fit: cover, zoomed 4% so the flowing edge never shows clamped pixels
      const ca = w / h, ia = img.naturalWidth / img.naturalHeight;
      gl.uniform2f(uK, (ca < ia ? ca / ia : 1) * 0.96, (ca < ia ? 1 : ia / ca) * 0.96);
      // resizing clears the buffer: draw now so no black frame is painted before the next rAF
      if (on) { cancelAnimationFrame(raf); frame(performance.now()); }
    }
    function frame(now) {
      raf = 0;
      if (!on) return;
      mouse.x += (mouse.tx - mouse.x) * 0.08; mouse.y += (mouse.ty - mouse.y) * 0.08; mouse.z += (mouse.tz - mouse.z) * 0.05;
      gl.uniform3f(uM, mouse.x, mouse.y, mouse.z);
      gl.uniform1f(uT, (now - t0) / 1000);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      // fade in only once the intro has revealed the photo
      if (!shown && !html.classList.contains('bp-intro') && !html.classList.contains('hero-wait')) { shown = true; cv.classList.add('is-on'); }
      raf = requestAnimationFrame(frame);
    }
    const run = () => { on = seen && !document.hidden; if (on && !raf) raf = requestAnimationFrame(frame); };

    function start() {
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR],
        [gl.TEXTURE_MAG_FILTER, gl.LINEAR]].forEach(([k, v]) => gl.texParameteri(gl.TEXTURE_2D, k, v));
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, img);
      cv.className = 'hero__paint';
      cv.setAttribute('aria-hidden', 'true');
      box.appendChild(cv);
      size();
      new ResizeObserver(size).observe(box);
      new IntersectionObserver(([en]) => { seen = en.isIntersecting; run(); }).observe(box);
      document.addEventListener('visibilitychange', run);
      cv.addEventListener('webglcontextlost', () => { on = false; seen = false; cv.remove(); });
      addEventListener('pointermove', (e) => {
        const r = box.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width, y = 1 - (e.clientY - r.top) / r.height;
        const inside = x > -0.1 && x < 1.1 && y > -0.1 && y < 1.1;
        mouse.tz = inside ? 1 : 0;
        if (inside) { mouse.tx = x; mouse.ty = y; }
      }, { passive: true });
    }
    // the <img> stays the LCP element; the canvas only joins once the photo is decoded
    const ready = () => img.decode().catch(() => {}).then(() => { if (img.naturalWidth) start(); });
    if (img.complete) ready(); else img.addEventListener('load', ready, { once: true });
  }

  /* ---------- liquid-metal buttons: Paper Shaders ring under a dark pill; CSS chrome until the shader is live ---------- */
  const VENDOR = '/assets/vendor/paper-shaders-0.0.82/';
  // the owner's reference values, except u_shape: in 0.0.82 the circle (1) leaves the 2px ring almost flat grey,
  // the full-fill shape (0) bends the chrome bands along the border
  const METAL = {
    u_repetition: 4, u_softness: 0.5, u_shiftRed: 0.3, u_shiftBlue: 0.3, u_distortion: 0, u_contour: 0, u_angle: 45,
    u_scale: 8, u_shape: 0, u_offsetX: 0.1, u_offsetY: -0.1,
  };
  const MAX_CONTEXTS = 3;

  function metal() {
    const btns = $$('.metal');
    if (reduce || !btns.length || !('IntersectionObserver' in window)) return;
    let mods = null, live = 0;
    const io = new IntersectionObserver((entries) => entries.forEach((en) => {
      if (!en.isIntersecting || live >= MAX_CONTEXTS) return;
      io.unobserve(en.target);
      live += 1;
      mount(en.target);
    }), { rootMargin: '100px' });
    btns.forEach((b) => io.observe(b));

    async function mount(b) {
      const ring = document.createElement('span');
      ring.className = 'metal__ring';
      ring.setAttribute('aria-hidden', 'true');
      try {
        mods = mods || Promise.all([import(`${VENDOR}shader-mount.js`), import(`${VENDOR}shaders/liquid-metal.js`)]);
        const [{ ShaderMount }, { liquidMetalFragmentShader }] = await mods;
        b.prepend(ring);
        const sm = new ShaderMount(ring, liquidMetalFragmentShader, METAL, undefined, 0.6);
        b.classList.add('is-live');
        let base = 0.6, tm = 0;
        b.addEventListener('pointerenter', () => { base = 1; sm.setSpeed(1); });
        b.addEventListener('pointerleave', () => { base = 0.6; sm.setSpeed(0.6); });
        b.addEventListener('click', () => {
          sm.setSpeed(2.4);
          clearTimeout(tm);
          tm = setTimeout(() => sm.setSpeed(base), 700);
        });
      } catch (e) {
        ring.remove(); // no WebGL2 or the module failed: the CSS chrome ring stays
        live -= 1;
      }
    }
  }

  /* ---------- MAX paint flood: CMYK + brand-blue blobs spread from the click point, then same-tab navigation ---------- */
  const FLOOD_MS = 700;
  const INKS = ['y', 'm', 'c', 'b'];

  function flood() {
    let busy = false;
    // registered after site.js, whose document click listener fires the Metrika goal first
    document.addEventListener('click', (e) => {
      const a = e.target.closest && e.target.closest('a[data-max]');
      if (!a || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      if (busy) return;
      const go = () => { location.href = a.href; };
      if (reduce) { go(); return; }
      busy = true;
      let x = e.clientX, y = e.clientY;
      if (!e.detail) { // keyboard: spread from the link itself
        const r = a.getBoundingClientRect();
        x = r.left + r.width / 2; y = r.top + r.height / 2;
      }
      const R = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)) * 2.6;
      const box = document.createElement('div');
      box.className = 'flood';
      box.setAttribute('aria-hidden', 'true');
      const off = Math.min(innerWidth, innerHeight) * 0.09;
      INKS.forEach((ink, i) => {
        const s = R * (0.82 + i * 0.06);
        // the inks start off-centre so they spread as overlapping splashes, not rings; the last (brand blue) covers all
        const [dx, dy] = [[-1, 0.6], [0.8, -0.7], [-0.4, -1], [0, 0]][i];
        const blob = document.createElement('i');
        blob.className = `flood__${ink}`;
        Object.assign(blob.style, { left: `${x + dx * off - s / 2}px`, top: `${y + dy * off - s / 2}px`, width: `${s}px`, height: `${s}px` });
        blob.animate([{ transform: `scale(0) rotate(${i * 50}deg)` }, { transform: `scale(1) rotate(${i * 50 + 90}deg)` }],
          { duration: FLOOD_MS - 160, delay: i * 50, easing: 'cubic-bezier(.55,0,.25,1)', fill: 'both' });
        box.appendChild(blob);
      });
      document.body.appendChild(box);
      // a manual popover sits in the top layer, above an open contact sheet or lead dialog
      if (box.showPopover) { box.popover = 'manual'; box.showPopover(); }
      setTimeout(go, FLOOD_MS);
    });
    addEventListener('pageshow', () => { busy = false; $$('.flood').forEach((n) => n.remove()); });
  }

  const safe = (f) => { try { f(); } catch (e) { report(e); } };
  [heroPaint, metal, flood].forEach(safe);
})();
