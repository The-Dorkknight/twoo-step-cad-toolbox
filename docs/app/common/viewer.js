/* Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
   Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
   The 3D preview: the desktop page's tiny WebGL viewer, as one object. Drag to turn, right-drag or shift-drag
   (or two fingers) to move, wheel or pinch to zoom, double-click to reset. Colours come from tostep/core/preview3d.py. */
"use strict";
function TwooViewer(cv) {
  const V = { gl: null, prog: null, buf: null, n: 0, rx: -0.9, ry: 0.6, dist: 2.6, pan: [0, 0], c: [0, 0, 0], r: 1 };
  const b64f = (s) => { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return new Float32Array(u.buffer); };
  const gl = cv.getContext("webgl", { antialias: true, preserveDrawingBuffer: true });
  if (!gl) return { ok: false, load() {}, draw() {} };
  V.gl = gl;
  const sh = (t, src) => { const s = gl.createShader(t); gl.shaderSource(s, src); gl.compileShader(s); return s; };
  const p = gl.createProgram();
  gl.attachShader(p, sh(gl.VERTEX_SHADER, "attribute vec3 p;attribute vec3 n;attribute vec3 c;uniform mat4 m;uniform mat3 r;varying vec3 vc;varying vec3 vn;void main(){gl_Position=m*vec4(p,1.0);vn=r*n;vc=c;}"));
  gl.attachShader(p, sh(gl.FRAGMENT_SHADER, "precision mediump float;varying vec3 vc;varying vec3 vn;void main(){vec3 N=normalize(vn);float d=abs(N.z)*0.65+max(dot(N,normalize(vec3(0.4,0.6,0.7))),0.0)*0.35;gl_FragColor=vec4(vc*(0.28+0.72*d),1.0);}"));
  gl.linkProgram(p); V.prog = p;
  const pts = new Map(); let pinch = null;
  cv.onpointerdown = (e) => { pts.set(e.pointerId, { x: e.clientX, y: e.clientY, pan: e.button === 2 || e.shiftKey }); cv.setPointerCapture(e.pointerId); };
  cv.onpointermove = (e) => {
    const d = pts.get(e.pointerId); if (!d) return;
    const dx = e.clientX - d.x, dy = e.clientY - d.y; d.x = e.clientX; d.y = e.clientY;
    if (pts.size === 2) {                                         // two fingers: pinch to zoom, drag to move
      const [a, b] = [...pts.values()], dist = Math.hypot(a.x - b.x, a.y - b.y);
      if (pinch) V.dist *= pinch / Math.max(1, dist); pinch = dist;
      V.pan[0] += dx / cv.clientHeight * V.dist / 2; V.pan[1] -= dy / cv.clientHeight * V.dist / 2;
    } else if (d.pan) { V.pan[0] += dx / cv.clientHeight * V.dist; V.pan[1] -= dy / cv.clientHeight * V.dist; }
    else { V.ry += dx * 0.01; V.rx += dy * 0.01; }
    draw();
  };
  cv.onpointerup = cv.onpointercancel = (e) => { pts.delete(e.pointerId); if (pts.size < 2) pinch = null; };
  cv.oncontextmenu = (e) => e.preventDefault();
  cv.onwheel = (e) => { e.preventDefault(); V.dist *= Math.exp(e.deltaY * 0.001); draw(); };
  cv.ondblclick = () => { V.rx = -0.9; V.ry = 0.6; V.dist = 2.6; V.pan = [0, 0]; draw(); };
  cv.style.touchAction = "none";
  window.addEventListener("resize", () => draw());
  function load(d) {
    const P = b64f(d.pos), C = b64f(d.col), n = P.length / 3, N = new Float32Array(P.length);
    const mn = [1e30, 1e30, 1e30], mx = [-1e30, -1e30, -1e30];
    for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) { const v = P[3 * i + k]; if (v < mn[k]) mn[k] = v; if (v > mx[k]) mx[k] = v; }
    for (let a = 0; a < P.length; a += 9) {
      const ax = P[a], ay = P[a + 1], az = P[a + 2], ux = P[a + 3] - ax, uy = P[a + 4] - ay, uz = P[a + 5] - az, vx = P[a + 6] - ax, vy = P[a + 7] - ay, vz = P[a + 8] - az;
      let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; const l = Math.hypot(nx, ny, nz) || 1; nx /= l; ny /= l; nz /= l;
      for (let k = 0; k < 3; k++) { N[a + 3 * k] = nx; N[a + 3 * k + 1] = ny; N[a + 3 * k + 2] = nz; }
    }
    V.c = [0, 1, 2].map((k) => (mn[k] + mx[k]) / 2); V.r = Math.max(1e-9, Math.hypot(mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]) / 2);
    const mk = (a) => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, a, gl.STATIC_DRAW); return b; };
    V.buf = { p: mk(P), n: mk(N), c: mk(C) }; V.n = n; draw();
  }
  function mul(a, b) { const o = new Array(16).fill(0); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) for (let k = 0; k < 4; k++) o[j * 4 + i] += a[k * 4 + i] * b[j * 4 + k]; return o; }
  function draw() {
    if (!V.buf) return;
    const w = cv.clientWidth, h = cv.clientHeight; if (!w || !h) return;
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    gl.viewport(0, 0, w, h); gl.clearColor(0.125, 0.14, 0.17, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST); gl.useProgram(V.prog);
    const s = 1 / V.r, cx = Math.cos(V.rx), sx = Math.sin(V.rx), cy = Math.cos(V.ry), sy = Math.sin(V.ry);
    const R = [cy, sx * sy, -cx * sy, 0, 0, cx, sx, 0, sy, -sx * cy, cx * cy, 0, 0, 0, 0, 1];
    const T = [s, 0, 0, 0, 0, s, 0, 0, 0, 0, s, 0, -V.c[0] * s, -V.c[1] * s, -V.c[2] * s, 1];
    const Vw = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, V.pan[0], V.pan[1], -V.dist, 1];
    const f = 1 / Math.tan(0.45), a = w / h, near = 0.01, far = 100;
    const Pm = [f / a, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, 2 * far * near / (near - far), 0];
    const M = mul(Pm, mul(Vw, mul(R, T)));
    gl.uniformMatrix4fv(gl.getUniformLocation(V.prog, "m"), false, new Float32Array(M));
    gl.uniformMatrix3fv(gl.getUniformLocation(V.prog, "r"), false, new Float32Array([R[0], R[1], R[2], R[4], R[5], R[6], R[8], R[9], R[10]]));
    for (const [nm, b] of [["p", V.buf.p], ["n", V.buf.n], ["c", V.buf.c]]) { const l = gl.getAttribLocation(V.prog, nm); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, 3, gl.FLOAT, false, 0, 0); }
    gl.drawArrays(gl.TRIANGLES, 0, V.n);
  }
  return { ok: true, load, draw, get triangles() { return V.n / 3; } };
}
