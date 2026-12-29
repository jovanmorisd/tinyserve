import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

export const COLS = 30; // tiles visible per row. Longer rows slide along like a conveyor.
const LANE = 1.42;
const COLORS = ["#e8412b", "#f6a81c", "#12936a", "#2447d8", "#f07fb2", "#7b2c8f", "#2f9fe0"];
const MINE = "#15151c";

const clamp = (x) => Math.min(1, Math.max(0, x));
const easeOut = (x) => 1 - (1 - x) ** 3;
// Moves a value towards its target at the same pace on fast and slow screens.
const follow = (from, to, dt, speed) => to + (from - to) * Math.exp(-dt * speed);

function paint(row, taken) {
  // Start from the id so a row keeps its colour, but never match the row next to it.
  const free = COLORS.map((_, i) => COLORS[(row.id + i) % COLORS.length]).find((c) => !taken.includes(c));
  const name = row.mine ? MINE : free;
  const color = new THREE.Color(name);
  return { name, answer: color, question: color.clone().lerp(new THREE.Color("#ffffff"), 0.5) };
}

/** Draws rows of tiles. Call show(rows, lanes) whenever the engine has taken a step. */
export function createScene(canvas, { still = false } = {}) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  scene.environment = pmrem.fromScene(room, 0.04).texture;
  scene.environmentIntensity = 0.5;
  room.dispose();
  pmrem.dispose();

  const sun = new THREE.DirectionalLight("#fff1dc", 3.1);
  sun.position.set(-20, 24, -9);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.12;
  sun.shadow.radius = 3;
  Object.assign(sun.shadow.camera, { left: -22, right: 22, top: 20, bottom: -20, near: 1, far: 70 });
  scene.add(sun);

  const box = (w, h, d, r) => new RoundedBoxGeometry(w, h, d, 4, r);
  const tray = new THREE.Mesh(
    new THREE.BoxGeometry(1, 1, 1),
    new THREE.MeshStandardMaterial({ color: "#5a6ddb", roughness: 0.45 }),
  );
  tray.receiveShadow = tray.castShadow = true;
  scene.add(tray);

  const table = new THREE.Mesh(
    new THREE.PlaneGeometry(300, 300),
    new THREE.ShadowMaterial({ color: "#2b3a8c", opacity: 0.34 }),
  );
  table.rotation.x = -Math.PI / 2;
  table.position.y = -1.7;
  table.receiveShadow = true;
  scene.add(table);

  const MAX_LANES = 16;
  const grooves = new THREE.InstancedMesh(
    box(COLS + 0.7, 0.3, LANE * 0.84, 0.14),
    new THREE.MeshStandardMaterial({ color: "#d5dcfb", roughness: 0.6 }),
    MAX_LANES,
  );
  grooves.receiveShadow = true;
  scene.add(grooves);

  const tiles = new THREE.InstancedMesh(
    box(0.9, 0.86, 1.06, 0.2),
    new THREE.MeshStandardMaterial({ roughness: 0.16 }),
    MAX_LANES * (COLS + 2) * 2, // twice over, for rows still flying off
  );
  tiles.castShadow = tiles.receiveShadow = true;
  tiles.frustumCulled = false;
  tiles.setColorAt(0, new THREE.Color());
  scene.add(tiles);

  const camera = new THREE.PerspectiveCamera(30, 1, 1, 400);
  const rows = new Map();
  let lanes = 0;
  const laneZ = (i) => (i - (lanes - 1) / 2) * LANE;
  const m = new THREE.Matrix4();

  function setLanes(n) {
    if (n === lanes) return;
    lanes = n;
    grooves.count = n;
    for (let i = 0; i < n; i++) grooves.setMatrixAt(i, m.makeTranslation(0, -0.17, laneZ(i)));
    grooves.instanceMatrix.needsUpdate = true;
    tray.scale.set(COLS + 2, 1.3, n * LANE + 1);
    tray.position.y = -0.88;
    rows.clear();
    frame();
  }

  function show(list, laneCount, spread = 0) {
    setLanes(Math.min(MAX_LANES, laneCount));
    const now = performance.now();
    const seen = new Set();
    const near = (i) => [i - 1, i + 1].map((j) => rows.get(list[j]?.id)?.paint.name);
    list.slice(0, lanes).forEach((row, i) => {
      seen.add(row.id);
      let v = rows.get(row.id);
      if (!v || v.left) {
        v = { births: [], z: laneZ(i), slide: 0, paint: paint(row, near(i)), prompt: row.prompt };
        rows.set(row.id, v);
      }
      v.lane = i;
      const total = row.prompt + row.output;
      const fresh = total - v.births.length;
      // The question lands as one quick wave. Answer tiles are spread over the time they took.
      for (let n = 0; n < fresh; n++) {
        const asked = v.births.length < row.prompt;
        v.births.push(still ? 0 : now + (asked ? n * 14 : (n / fresh) * spread));
      }
    });
    for (const [id, v] of rows) if (!seen.has(id) && !v.left) v.left = now;
  }

  // Camera: close enough to fill the space, whatever its shape.
  const look = { yaw: 0, pitch: 0, x: 0, y: 0, distance: 60 };
  const corner = new THREE.Vector3();
  function aim(distance, dx = 0, dy = 0) {
    const yaw = look.yaw + dx;
    const pitch = look.pitch + dy;
    camera.position.set(
      Math.sin(yaw) * Math.cos(pitch) * distance,
      Math.sin(pitch) * distance,
      Math.cos(yaw) * Math.cos(pitch) * distance,
    );
    camera.lookAt(0, 0, 0);
    camera.updateMatrixWorld();
  }
  function frame() {
    if (!lanes) return;
    const wide = clamp((camera.aspect - 0.7) / 0.9);
    look.yaw = THREE.MathUtils.lerp(-1.3, -0.6, wide);
    look.pitch = THREE.MathUtils.lerp(0.7, 0.6, wide);
    const sides = THREE.MathUtils.lerp(0.98, 1.08, wide); // on wide screens it runs off the right side
    let near = 10;
    let far = 300;
    for (let i = 0; i < 24; i++) {
      const middle = (near + far) / 2;
      aim(middle);
      let edge = 0;
      for (const sx of [-1, 1])
        for (const sy of [-1, 1.6])
          for (const sz of [-1, 1]) {
            corner.set((sx * COLS) / 2 + sx, sy, (sz * lanes * LANE) / 2 + sz).project(camera);
            edge = Math.max(edge, Math.abs(corner.x) / sides, Math.abs(corner.y) / 0.94);
          }
      if (edge > 1) near = middle;
      else far = middle;
    }
    look.distance = far;
  }

  function resize() {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h) return;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.clearViewOffset();
    camera.updateProjectionMatrix();
    frame();
    if (w / h > 1.1) camera.setViewOffset(w, h, w * -0.05, h * 0.02, w, h);
  }

  const pointer = { x: 0, y: 0 };
  let last = performance.now();
  function render() {
    const now = performance.now();
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    look.x = follow(look.x, pointer.x * 0.16, dt, 3);
    look.y = follow(look.y, pointer.y * 0.09, dt, 3);
    aim(look.distance, look.x, look.y);

    let n = 0;
    for (const [id, v] of rows) {
      const gone = v.left ? now - v.left : 0;
      const first = Math.max(0, v.births.length - COLS - 1);
      if (v.left && (still || gone > 700 + COLS * 9)) {
        rows.delete(id);
        continue;
      }
      const target = laneZ(v.lane);
      v.z = still ? target : follow(v.z, target, dt, 7);
      const hop = Math.min(1.8, Math.abs(target - v.z) * 0.7);
      v.slide = still
        ? Math.max(0, v.births.length - COLS)
        : follow(v.slide, Math.max(0, v.births.length - COLS), dt, 6);
      for (let t = first; t < v.births.length && n < tiles.instanceMatrix.count; t++) {
        const age = now - v.births[t];
        if (age < 0) break;
        const landed = still ? 1 : easeOut(clamp(age / 380));
        const off = v.left ? clamp((gone - (t - first) * 9) / 520) : 0;
        const x = t - v.slide - (COLS - 1) / 2;
        const edge = clamp(x + COLS / 2 + 0.6); // shrink as it slides off the end
        const size = Math.min(edge, 0.4 + 0.6 * landed) * (1 - off * off);
        if (size <= 0.01) continue;
        const asked = t < v.prompt;
        m.makeScale(size, size * (asked ? 0.6 : 1), size);
        m.setPosition(x, (asked ? 0.24 : 0.41) + (1 - landed) * 5 + hop + off * off * 9, v.z);
        tiles.setMatrixAt(n, m);
        tiles.setColorAt(n, asked ? v.paint.question : v.paint.answer);
        n++;
      }
    }
    tiles.count = n;
    tiles.instanceMatrix.needsUpdate = true;
    tiles.instanceColor.needsUpdate = true;
    renderer.render(scene, camera);
  }

  return {
    show,
    resize,
    render,
    point: (x, y) => Object.assign(pointer, { x, y }),
    dispose() {
      for (const mesh of [tray, table, grooves, tiles]) {
        mesh.geometry.dispose();
        mesh.material.dispose();
      }
      grooves.dispose();
      tiles.dispose();
      scene.environment.dispose();
      sun.dispose();
      renderer.dispose();
    },
  };
}
