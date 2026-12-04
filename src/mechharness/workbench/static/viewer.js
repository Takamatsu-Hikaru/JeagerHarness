// Scene-package viewer: binary STL pieces, per-frame rigid matrices, no dependencies.
// Units are millimetres, Z is up, the front of the model faces -Y.
"use strict";
(() => {
  const VERT = `
    attribute vec3 aPos; attribute vec3 aNor;
    uniform mat4 uModel, uView, uProj; uniform mat3 uNormal;
    varying vec3 vN; varying vec3 vP;
    void main() { vec4 v = uView * (uModel * vec4(aPos, 1.0)); vP = v.xyz; vN = uNormal * aNor; gl_Position = uProj * v; }`;
  const FRAG = `
    precision mediump float;
    varying vec3 vN; varying vec3 vP;
    uniform vec3 uColor, uTint; uniform float uRough, uMetal, uTintAmount, uGlow;
    void main() {
      vec3 n = normalize(vN), v = normalize(-vP);
      if (dot(n, v) < 0.0) n = -n;
      vec3 key = normalize(vec3(-0.45, 0.65, 0.62)), fill = normalize(vec3(0.7, 0.15, 0.5));
      float d1 = max(dot(n, key), 0.0), d2 = max(dot(n, fill), 0.0), hemi = 0.5 + 0.5 * n.y;
      vec3 diffuse = uColor * (0.20 + 0.16 * hemi + 0.78 * d1 + 0.22 * d2) * (1.0 - 0.6 * uMetal);
      vec3 specColor = mix(vec3(0.04), uColor, uMetal);
      float shine = pow(max(dot(n, normalize(key + v)), 0.0), mix(90.0, 12.0, uRough));
      vec3 mirror = reflect(-v, n);
      vec3 env = specColor * mix(0.25, 1.0, 0.5 + 0.5 * mirror.y) * uMetal * 0.9;
      float rim = pow(1.0 - max(dot(n, v), 0.0), 3.0);
      vec3 color = diffuse + specColor * shine * mix(1.6, 0.35, uRough) + env + rim * 0.10 * (vec3(1.0) + uColor);
      color = pow(color, vec3(1.0 / 2.2));
      color = mix(color, uTint, uTintAmount) + uGlow * vec3(0.30, 0.16, 0.05);
      gl_FragColor = vec4(color, 1.0);
    }`;
  const FLAT_VERT = `
    attribute vec3 aPos; uniform mat4 uModel, uView, uProj;
    void main() { gl_Position = uProj * (uView * (uModel * vec4(aPos, 1.0))); }`;
  const FLAT_FRAG = `precision mediump float; uniform vec4 uFlat; void main() { gl_FragColor = uFlat; }`;
  const IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0];

  // ---- 3x4 row-major rigid matrices
  function mul34(a, b) {
    const o = new Array(12);
    for (let r = 0; r < 3; r++) {
      const a0 = a[r * 4], a1 = a[r * 4 + 1], a2 = a[r * 4 + 2];
      o[r * 4] = a0 * b[0] + a1 * b[4] + a2 * b[8];
      o[r * 4 + 1] = a0 * b[1] + a1 * b[5] + a2 * b[9];
      o[r * 4 + 2] = a0 * b[2] + a1 * b[6] + a2 * b[10];
      o[r * 4 + 3] = a0 * b[3] + a1 * b[7] + a2 * b[11] + a[r * 4 + 3];
    }
    return o;
  }
  function inverse34(m) {                     // general affine inverse: a carrier may be scaled or mirrored
    const [a, b, c, , d, e, f, , g, h, i] = m;
    const A = e * i - f * h, D = f * g - d * i, G = d * h - e * g, det = a * A + b * D + c * G || 1;
    const o = [A / det, (c * h - b * i) / det, (b * f - c * e) / det, 0, D / det, (a * i - c * g) / det, (c * d - a * f) / det, 0,
      G / det, (b * g - a * h) / det, (a * e - b * d) / det, 0];
    for (let r = 0; r < 3; r++) o[r * 4 + 3] = -(o[r * 4] * m[3] + o[r * 4 + 1] * m[7] + o[r * 4 + 2] * m[11]);
    return o;
  }
  const apply34 = (m, p) => [m[0] * p[0] + m[1] * p[1] + m[2] * p[2] + m[3],
    m[4] * p[0] + m[5] * p[1] + m[6] * p[2] + m[7], m[8] * p[0] + m[9] * p[1] + m[10] * p[2] + m[11]];
  const columns = m => new Float32Array([m[0], m[4], m[8], 0, m[1], m[5], m[9], 0, m[2], m[6], m[10], 0, m[3], m[7], m[11], 1]);

  function parseStl(buffer) {
    const view = new DataView(buffer);
    const count = buffer.byteLength >= 84 ? view.getUint32(80, true) : 0;
    if (buffer.byteLength === 84 + count * 50) {
      const positions = new Float32Array(count * 9);
      for (let i = 0, offset = 96; i < count; i++, offset += 50) {
        for (let k = 0; k < 9; k++) positions[i * 9 + k] = view.getFloat32(offset + k * 4, true);
      }
      return positions;
    }
    const numbers = [];
    const pattern = /vertex\s+(\S+)\s+(\S+)\s+(\S+)/g;
    const text = new TextDecoder().decode(buffer);
    for (let match; (match = pattern.exec(text));) numbers.push(+match[1], +match[2], +match[3]);
    return new Float32Array(numbers);
  }

  // Corners that share a position share a normal unless their faces meet at a crease.
  function smoothNormals(positions, creaseCos = 0.72) {
    const count = positions.length / 3;
    const face = new Float32Array(positions.length);
    for (let i = 0; i < positions.length; i += 9) {
      const ax = positions[i + 3] - positions[i], ay = positions[i + 4] - positions[i + 1], az = positions[i + 5] - positions[i + 2];
      const bx = positions[i + 6] - positions[i], by = positions[i + 7] - positions[i + 1], bz = positions[i + 8] - positions[i + 2];
      const nx = ay * bz - az * by, ny = az * bx - ax * bz, nz = ax * by - ay * bx;
      for (let k = 0; k < 9; k += 3) { face[i + k] = nx; face[i + k + 1] = ny; face[i + k + 2] = nz; }
    }
    const order = new Uint32Array(count);
    for (let i = 0; i < count; i++) order[i] = i;
    order.sort((a, b) => positions[a * 3] - positions[b * 3] || positions[a * 3 + 1] - positions[b * 3 + 1] ||
      positions[a * 3 + 2] - positions[b * 3 + 2]);
    const length = new Float32Array(count);
    for (let i = 0; i < count; i++) length[i] = Math.hypot(face[i * 3], face[i * 3 + 1], face[i * 3 + 2]) || 1;
    const normals = new Float32Array(positions.length);
    for (let start = 0; start < count;) {
      const first = order[start] * 3;
      let end = start + 1;
      while (end < count && positions[order[end] * 3] === positions[first] &&
        positions[order[end] * 3 + 1] === positions[first + 1] && positions[order[end] * 3 + 2] === positions[first + 2]) end++;
      for (let i = start; i < end; i++) {
        const a = order[i], a3 = a * 3;
        let x = 0, y = 0, z = 0;
        const near = end - start > 48;                     // fan centres: skip the quadratic pass
        for (let j = near ? i : start; j < (near ? i + 1 : end); j++) {
          const b = order[j], b3 = b * 3;
          const dot = (face[a3] * face[b3] + face[a3 + 1] * face[b3 + 1] + face[a3 + 2] * face[b3 + 2]) / (length[a] * length[b]);
          if (dot >= creaseCos) { x += face[b3]; y += face[b3 + 1]; z += face[b3 + 2]; }
        }
        const size = Math.hypot(x, y, z) || 1;
        normals[a3] = x / size; normals[a3 + 1] = y / size; normals[a3 + 2] = z / size;
      }
      start = end;
    }
    return normals;
  }

  function program(gl, vertex, fragment) {
    const result = gl.createProgram();
    for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
      gl.attachShader(result, shader);
    }
    gl.linkProgram(result);
    if (!gl.getProgramParameter(result, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(result));
    const uniforms = {};
    for (let i = 0; i < gl.getProgramParameter(result, gl.ACTIVE_UNIFORMS); i++) {
      const name = gl.getActiveUniform(result, i).name;
      uniforms[name] = gl.getUniformLocation(result, name);
    }
    return {id: result, uniforms, pos: gl.getAttribLocation(result, "aPos"), nor: gl.getAttribLocation(result, "aNor")};
  }

  class MechViewer {
    constructor(canvas, hooks = {}) {
      this.canvas = canvas;
      this.hooks = hooks;
      const gl = canvas.getContext("webgl", {antialias: true, alpha: true, preserveDrawingBuffer: true});
      if (!gl) throw new Error("这个浏览器没有开启 WebGL，无法显示三维模型。");
      this.gl = gl;
      this.lit = program(gl, VERT, FRAG);
      this.flat = program(gl, FLAT_VERT, FLAT_FRAG);
      this.parts = [];
      this.meta = null;
      this.frames = null;
      this.frame = 0;
      this.playing = false;
      this.speed = 1;
      this.explode = 0;
      this.anchor = null;
      this.selected = null;
      this.focus = null;          // ids that keep their colours while the rest are greyed
      this.grid = true;
      this.camera = {yaw: -0.6, pitch: 0.28, distance: 600, target: [0, 0, 80]};
      this.ghost = [0.5, 0.5, 0.5];
      this.dirty = true;
      this.alive = true;
      this.abort = new AbortController();
      this.gridBuffer = null;
      this._pointer();
      this.observer = new ResizeObserver(() => { this.dirty = true; });
      this.observer.observe(canvas);
      const tick = time => {
        if (!this.alive) return;
        if (this.playing && this.frames) {
          const step = (time - (this.last ?? time)) / 1000 * (this.meta.fps || 30) * this.speed;
          this.last = time;
          let next = this.frame + step;
          if (next >= this.meta.frame_count - 1) { next = this.meta.frame_count - 1; this.playing = false; this.hooks.onPlay?.(false); }
          this.setFrame(next);
        }
        if (this.dirty) { this.dirty = false; this.draw(); }
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }

    dispose() {
      this.alive = false;
      this.abort.abort();
      this.observer.disconnect();
      const lose = this.gl.getExtension("WEBGL_lose_context");
      if (lose) lose.loseContext();
    }

    async load(project, scene, {parts = null} = {}) {
      const signal = this.abort.signal;
      const query = new URLSearchParams({project, scene});
      const response = await fetch("/api/scene?" + query, {signal});
      const meta = await response.json();
      if (!response.ok) throw new Error(meta.error);
      this.meta = meta;
      const wanted = parts && parts.length ? new Set(parts) : null;
      this.parts = meta.parts.map((part, index) => ({
        id: part.id, index, pieces: [], visible: !part.hidden, startsHidden: !!part.hidden, group: part.group || "",
        loaded: !wanted || wanted.has(part.id),
        min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity], rest: part.matrix || IDENTITY,
        source: part.pieces,
      })).filter(part => part.loaded);
      this.hooks.onMeta?.(meta, this.parts);
      const jobs = this.parts.flatMap(part => part.source.map(piece => ({part, piece})));
      const total = jobs.reduce((sum, job) => sum + job.piece.size, 0) || 1;
      let done = 0;
      const animation = meta.frame_count ? fetch("/scene/animation?" + new URLSearchParams({project, scene, v: meta.version}), {signal})
        .then(result => result.ok ? result.arrayBuffer() : null).then(buffer => {
          if (buffer) { this.frames = new Float32Array(buffer); this.dirty = true; }
        }) : Promise.resolve();
      const worker = async () => {
        for (let job; (job = jobs.shift());) {
          const address = "/scene/mesh?" + new URLSearchParams({project, scene, mesh: job.piece.mesh, v: meta.version});
          let buffer = null;
          for (let attempt = 0; buffer === null; attempt++) {          // a busy machine can refuse a request
            try {
              const result = await fetch(address, {signal});
              if (!result.ok) throw new Error("读取网格失败：" + job.piece.mesh);
              buffer = await result.arrayBuffer();
            } catch (error) {
              if (error.name === "AbortError" || attempt >= 3) throw error;
              await new Promise(resolve => setTimeout(resolve, 400 * (attempt + 1)));
            }
          }
          if (!this.alive) return;
          this._addPiece(job.part, job.piece, parseStl(buffer));
          done += job.piece.size;
          this.hooks.onProgress?.(done / total);
          await new Promise(resolve => setTimeout(resolve));           // let the page breathe between pieces
        }
      };
      await animation;
      await Promise.all(Array.from({length: 4}, worker));
      this.fit();
      this.hooks.onProgress?.(1);
      this.hooks.onReady?.();
    }

    _addPiece(part, piece, positions) {
      const gl = this.gl;
      const normals = smoothNormals(positions);
      const data = new Float32Array(positions.length * 2);
      for (let i = 0, o = 0; i < positions.length; i += 3, o += 6) {
        data[o] = positions[i]; data[o + 1] = positions[i + 1]; data[o + 2] = positions[i + 2];
        data[o + 3] = normals[i]; data[o + 4] = normals[i + 1]; data[o + 5] = normals[i + 2];
        for (let k = 0; k < 3; k++) {
          if (positions[i + k] < part.min[k]) part.min[k] = positions[i + k];
          if (positions[i + k] > part.max[k]) part.max[k] = positions[i + k];
        }
      }
      const buffer = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
      gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      const material = this.meta.materials[piece.material] || {};
      part.pieces.push({buffer, count: positions.length / 3, color: material.color || [0.6, 0.6, 0.62],
        rough: material.roughness ?? 0.5, metal: material.metallic ?? 0, name: piece.name, material: piece.material});
      this.dirty = true;
    }

    // ---- state
    setFrame(frame) {
      const last = Math.max((this.meta?.frame_count || 1) - 1, 0);
      this.frame = Math.min(Math.max(frame, 0), last);
      this.dirty = true;
      this.hooks.onFrame?.(Math.round(this.frame));
    }
    play(on = !this.playing) {
      if (on && this.meta && this.frame >= this.meta.frame_count - 1) this.frame = 0;
      this.playing = on; this.last = undefined; this.hooks.onPlay?.(on);
    }
    set(option, value) { this[option] = value; this.dirty = true; }
    show(id, visible) { for (const part of this.parts) if (part.id === id) part.visible = visible; this.dirty = true; }
    showOnly(ids) {
      const keep = ids && new Set(ids);
      for (const part of this.parts) part.visible = keep ? keep.has(part.id) : !part.startsHidden;
      this.dirty = true;
    }
    showGroup(group, visible) { for (const part of this.parts) if (part.group === group) part.visible = visible; this.dirty = true; }
    // A film can take a part away for some frames (a removed fist); those frames are listed per part.
    gone(part, frame) {
      const spans = this.meta?.hidden_frames?.[part.id];
      return !!spans && spans.some(([first, last]) => frame >= first && frame <= last);
    }

    matrix(part, frame = Math.round(this.frame)) {
      if (!this.frames) return part.rest;
      const stride = this.meta.parts.length * 12, offset = Math.min(frame, this.meta.frame_count - 1) * stride + part.index * 12;
      return Array.from(this.frames.subarray(offset, offset + 12));
    }
    world(frame = Math.round(this.frame)) {
      const anchor = this.anchor != null && this.meta ? this.meta.parts.findIndex(part => part.id === this.anchor) : -1;
      const base = anchor >= 0 ? inverse34(this.matrix({index: anchor, rest: IDENTITY}, frame)) : null;
      const placed = this.parts.filter(part => part.pieces.length && !this.gone(part, frame)).map(part => {
        const matrix = base ? mul34(base, this.matrix(part, frame)) : this.matrix(part, frame);
        const centre = apply34(matrix, part.min.map((low, k) => (low + part.max[k]) / 2));
        return {part, matrix, centre};
      });
      if (this.explode > 0) {
        const shown = this._near(placed);
        const middle = [0, 1, 2].map(k => shown.reduce((sum, item) => sum + item.centre[k], 0) / (shown.length || 1));
        for (const item of shown) {
          item.matrix = item.matrix.slice();
          for (let k = 0; k < 3; k++) {
            const shift = (item.centre[k] - middle[k]) * this.explode;
            item.matrix[k * 4 + 3] += shift; item.centre[k] += shift;
          }
        }
      }
      return placed;
    }
    // Visible parts that sit with the rest. A film may park a removed part far away; framing ignores it.
    _near(placed) {
      const shown = placed.filter(item => item.part.visible);
      if (shown.length < 3) return shown;
      const median = values => values.slice().sort((a, b) => a - b)[values.length >> 1];
      const middle = [0, 1, 2].map(k => median(shown.map(item => item.centre[k])));
      const distance = shown.map(item => Math.hypot(...item.centre.map((value, k) => value - middle[k])));
      const limit = Math.max(median(distance) * 8, 100);
      return shown.filter((item, index) => distance[index] <= limit);
    }
    bounds(placed = this.world()) {
      const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
      const near = this._near(placed);
      this.hooks.onFar?.(placed.filter(item => item.part.visible && !near.includes(item)).map(item => item.part.id));
      for (const {part, matrix} of near) {
        for (let corner = 0; corner < 8; corner++) {
          const point = apply34(matrix, [0, 1, 2].map(k => (corner >> k & 1 ? part.max : part.min)[k]));
          for (let k = 0; k < 3; k++) { low[k] = Math.min(low[k], point[k]); high[k] = Math.max(high[k], point[k]); }
        }
      }
      return Number.isFinite(low[0]) ? {low, high} : null;
    }
    fit() {
      const box = this.bounds();
      if (!box) return;
      const radius = Math.hypot(...box.high.map((value, k) => value - box.low[k])) / 2 || 1;
      this.camera.target = box.low.map((value, k) => (value + box.high[k]) / 2);
      this.camera.distance = radius / Math.sin(0.26) * 1.02;
      this.dirty = true;
    }
    view(name) {
      const presets = {front: [0, 0.05], back: [Math.PI, 0.05], left: [Math.PI / 2, 0.05], right: [-Math.PI / 2, 0.05],
        top: [0, 1.5], iso: [-0.6, 0.28]};
      [this.camera.yaw, this.camera.pitch] = presets[name] || presets.iso;
      this.fit();
    }

    // ---- camera
    _matrices() {
      const {yaw, pitch, distance, target} = this.camera;
      const canvas = this.canvas, aspect = canvas.width / Math.max(canvas.height, 1);
      // yaw 0 looks from the front (-Y) towards +Y
      const eye = [target[0] + distance * Math.cos(pitch) * Math.sin(yaw), target[1] - distance * Math.cos(pitch) * Math.cos(yaw),
        target[2] + distance * Math.sin(pitch)];
      const forward = [0, 1, 2].map(k => (target[k] - eye[k]) / distance);
      let right = [forward[1], -forward[0], 0];                                   // forward x up(0,0,1)
      const size = Math.hypot(right[0], right[1]) || 1;
      right = [right[0] / size, right[1] / size, 0];
      const up = [right[1] * forward[2] - right[2] * forward[1], right[2] * forward[0] - right[0] * forward[2],
        right[0] * forward[1] - right[1] * forward[0]];
      const view = new Float32Array([right[0], up[0], -forward[0], 0, right[1], up[1], -forward[1], 0, right[2], up[2], -forward[2], 0,
        -(right[0] * eye[0] + right[1] * eye[1] + right[2] * eye[2]), -(up[0] * eye[0] + up[1] * eye[1] + up[2] * eye[2]),
        forward[0] * eye[0] + forward[1] * eye[1] + forward[2] * eye[2], 1]);
      const f = 1 / Math.tan(0.26), near = Math.max(distance / 200, 0.5), far = distance * 40;
      const projection = new Float32Array([f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1,
        0, 0, 2 * far * near / (near - far), 0]);
      return {view, projection, right, up};
    }
    _pointer() {
      const canvas = this.canvas;
      let drag = null;
      canvas.addEventListener("contextmenu", event => event.preventDefault());
      canvas.addEventListener("pointerdown", event => {
        canvas.setPointerCapture(event.pointerId);
        drag = {x: event.clientX, y: event.clientY, pan: event.button !== 0 || event.shiftKey, moved: 0};
      });
      canvas.addEventListener("pointermove", event => {
        if (!drag) return;
        const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
        drag.x = event.clientX; drag.y = event.clientY; drag.moved += Math.abs(dx) + Math.abs(dy);
        const camera = this.camera;
        if (drag.pan) {
          const {right, up} = this._matrices(), scale = camera.distance * Math.tan(0.26) * 2 / canvas.clientHeight;
          for (let k = 0; k < 3; k++) camera.target[k] += (-dx * right[k] + dy * up[k]) * scale;
        } else {
          camera.yaw -= dx * 0.008;
          camera.pitch = Math.min(Math.max(camera.pitch + dy * 0.008, -1.5), 1.5);
        }
        this.dirty = true;
      });
      canvas.addEventListener("pointerup", event => {
        if (drag && drag.moved < 4 && event.button === 0) this._pick(event);
        drag = null;
      });
      canvas.addEventListener("wheel", event => {
        event.preventDefault();
        this.camera.distance *= Math.exp(event.deltaY * 0.0012);
        this.dirty = true;
      }, {passive: false});
      canvas.addEventListener("dblclick", () => this.fit());
    }

    // ---- drawing
    _resize() {
      const canvas = this.canvas, ratio = Math.min(window.devicePixelRatio || 1, 2);
      const width = Math.max(Math.round(canvas.clientWidth * ratio), 2), height = Math.max(Math.round(canvas.clientHeight * ratio), 2);
      if (canvas.width !== width || canvas.height !== height) { canvas.width = width; canvas.height = height; }
    }
    _bind(shader, piece) {
      const gl = this.gl;
      gl.bindBuffer(gl.ARRAY_BUFFER, piece.buffer);
      gl.enableVertexAttribArray(shader.pos);
      gl.vertexAttribPointer(shader.pos, 3, gl.FLOAT, false, 24, 0);
      if (shader.nor >= 0) { gl.enableVertexAttribArray(shader.nor); gl.vertexAttribPointer(shader.nor, 3, gl.FLOAT, false, 24, 12); }
    }
    draw() {
      const gl = this.gl;
      this._resize();
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, this.canvas.width, this.canvas.height);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);
      gl.disable(gl.BLEND);
      const {view, projection} = this._matrices();
      const placed = this.world();
      const lit = this.lit;
      gl.useProgram(lit.id);
      gl.uniformMatrix4fv(lit.uniforms.uView, false, view);
      gl.uniformMatrix4fv(lit.uniforms.uProj, false, projection);
      gl.uniform3fv(lit.uniforms.uTint, this.ghost);
      for (const {part, matrix} of placed) {
        if (!part.visible) continue;
        gl.uniformMatrix4fv(lit.uniforms.uModel, false, columns(matrix));
        // view rotation x model rotation, column-major
        const n = new Float32Array(9);
        for (let column = 0; column < 3; column++) for (let row = 0; row < 3; row++) {
          n[column * 3 + row] = view[row] * matrix[column] + view[4 + row] * matrix[4 + column] + view[8 + row] * matrix[8 + column];
        }
        gl.uniformMatrix3fv(lit.uniforms.uNormal, false, n);
        const chosen = this.selected === part.id;
        const greyed = this.selected ? !chosen : this.focus != null && !this.focus.has(part.id);
        gl.uniform1f(lit.uniforms.uTintAmount, greyed ? 0.72 : 0);
        gl.uniform1f(lit.uniforms.uGlow, chosen ? 1 : 0);
        for (const piece of part.pieces) {
          gl.uniform3fv(lit.uniforms.uColor, piece.color);
          gl.uniform1f(lit.uniforms.uRough, piece.rough);
          gl.uniform1f(lit.uniforms.uMetal, piece.metal);
          this._bind(lit, piece);
          gl.drawArrays(gl.TRIANGLES, 0, piece.count);
        }
      }
      if (this.grid && this.anchor == null && !this.explode) this._grid(view, projection);
    }
    _grid(view, projection) {
      const gl = this.gl, flat = this.flat, half = 400, step = 50;
      if (!this.gridBuffer) {
        const lines = [];
        for (let value = -half; value <= half; value += step) lines.push(value, -half, 0, value, half, 0, -half, value, 0, half, value, 0);
        this.gridBuffer = {buffer: gl.createBuffer(), count: lines.length / 3};
        gl.bindBuffer(gl.ARRAY_BUFFER, this.gridBuffer.buffer);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(lines), gl.STATIC_DRAW);
      }
      gl.useProgram(flat.id);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      gl.uniformMatrix4fv(flat.uniforms.uView, false, view);
      gl.uniformMatrix4fv(flat.uniforms.uProj, false, projection);
      gl.uniformMatrix4fv(flat.uniforms.uModel, false, columns(IDENTITY));
      gl.uniform4f(flat.uniforms.uFlat, 0.5, 0.5, 0.5, 0.28);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.gridBuffer.buffer);
      gl.enableVertexAttribArray(flat.pos);
      gl.vertexAttribPointer(flat.pos, 3, gl.FLOAT, false, 12, 0);
      gl.drawArrays(gl.LINES, 0, this.gridBuffer.count);
      gl.disable(gl.BLEND);
    }
    _pick(event) {
      const gl = this.gl, flat = this.flat, canvas = this.canvas;
      const box = canvas.getBoundingClientRect();
      const x = Math.round((event.clientX - box.left) / box.width * canvas.width);
      const y = Math.round((1 - (event.clientY - box.top) / box.height) * canvas.height);
      const {view, projection} = this._matrices();
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.useProgram(flat.id);
      gl.uniformMatrix4fv(flat.uniforms.uView, false, view);
      gl.uniformMatrix4fv(flat.uniforms.uProj, false, projection);
      const placed = this.world();
      placed.forEach(({part, matrix}, index) => {
        if (!part.visible) return;
        gl.uniformMatrix4fv(flat.uniforms.uModel, false, columns(matrix));
        gl.uniform4f(flat.uniforms.uFlat, ((index + 1) & 255) / 255, ((index + 1) >> 8) / 255, 0, 1);
        for (const piece of part.pieces) {
          gl.bindBuffer(gl.ARRAY_BUFFER, piece.buffer);
          gl.enableVertexAttribArray(flat.pos);
          gl.vertexAttribPointer(flat.pos, 3, gl.FLOAT, false, 24, 0);
          gl.drawArrays(gl.TRIANGLES, 0, piece.count);
        }
      });
      const pixel = new Uint8Array(4);
      gl.readPixels(x, y, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
      const hit = pixel[3] === 255 ? placed[pixel[0] + pixel[1] * 256 - 1]?.part.id : null;   // blended edge pixels are misses
      this.selected = hit === this.selected ? null : hit ?? null;
      this.dirty = true;
      this.draw();
      this.hooks.onSelect?.(this.selected);
    }
  }
  window.MechViewer = MechViewer;
})();
