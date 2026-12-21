// Nối mọi thứ: cảnh 3D, robot, bàn tay, dây và HUD. Vòng lặp chạy mỗi khung hình.

import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { Robot, HEIGHT } from "./robot.js";
import { STYLES, DEFAULT_STYLE, shaderTime } from "./nhan_vat.js";
import { WebcamHand, MouseHand } from "./hand.js";
import { FlickDetector, commandFromHand, handTilt, fingerCurls, TiltCalibrator } from "./gestures.js";
import { drawStrings } from "./strings.js";
import { HandPredictor, PerfMeter, smoothPoints } from "./motion.js";
import { Hud } from "./hud.js";

const params = new URLSearchParams(location.search);
const QUAY = params.get("quay") === "1"; // chế độ quay GIF: công cụ gọi app.step() từng khung

// ---------- Cảnh 3D ----------
const canvas = document.getElementById("scene");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true;

const scene = new THREE.Scene();
// Ánh sáng môi trường (phòng ảo) cho bề mặt kim loại / bóng có thứ để phản chiếu.
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.6;
// Máy quay gần: nhân vật cao khoảng 60% màn hình như video mẫu, vẫn chừa chỗ phía trên cho động tác lộn.
const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 100);
camera.position.set(0, 1.95, 9.4);
camera.lookAt(0, 1.75, 0);

// Ánh sáng: dịu từ trên, đèn chính phía trước bên trái, 2 đèn viền (cam và xanh) phía sau cho robot nổi khối.
scene.add(new THREE.HemisphereLight(0xbfc8ff, 0x1a1410, 0.6));
const key = new THREE.DirectionalLight(0xfff1e0, 2.0);
key.position.set(-4, 7, 8);
key.castShadow = true;
key.shadow.mapSize.set(1024, 1024);
scene.add(key);
const rimOrange = new THREE.DirectionalLight(0xff8a30, 2.5); // đổi màu theo bảng màu (xem setAccent)
rimOrange.position.set(6, 4, -6);
scene.add(rimOrange);
const rimBlue = new THREE.DirectionalLight(0x5aa0ff, 2.0);
rimBlue.position.set(-6, 3, -5);
scene.add(rimBlue);

// Bệ hologram dưới chân robot: vòng sáng cam + bóng mờ.
const pad = new THREE.Group();
const ring = new THREE.Mesh(
  new THREE.RingGeometry(0.95, 1.02, 64),
  new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.75, side: THREE.DoubleSide }),
);
const ring2 = new THREE.Mesh(
  new THREE.RingGeometry(1.25, 1.27, 64),
  new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.3, side: THREE.DoubleSide }),
);
const shadow = new THREE.Mesh(
  new THREE.CircleGeometry(0.95, 48),
  new THREE.ShadowMaterial({ opacity: 0.45 }),
);
for (const m of [ring, ring2, shadow]) m.rotation.x = -Math.PI / 2;
shadow.receiveShadow = true;
ring.position.y = 0.01;
ring2.position.y = 0.01;
pad.add(shadow, ring, ring2);
scene.add(pad);

// ---------- Lớp vẽ dây (2D) ----------
const stringCanvas = document.getElementById("strings");
const ctx = stringCanvas.getContext("2d");

let width = 0;
let height = 0;
let limits = { min: -3, max: 1 };
function resize() {
  width = innerWidth;
  height = innerHeight;
  renderer.setSize(width, height, false);
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
  const ratio = Math.min(devicePixelRatio, 2);
  stringCanvas.width = width * ratio;
  stringCanvas.height = height * ratio;
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  // Robot được đi từ mép trái tới giữa màn hình (bên phải để cho bàn tay và terminal).
  const halfW = camera.position.z * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.aspect;
  limits = { min: -halfW + 1.0, max: halfW * 0.02 };
}
addEventListener("resize", resize);
resize();

function toScreen(v) {
  const p = v.clone().project(camera);
  return { x: (p.x * 0.5 + 0.5) * width, y: (-p.y * 0.5 + 0.5) * height };
}

// ---------- Màu nhấn theo bảng màu ----------
// Dây, thẻ AGENT, terminal và vòng bệ dưới chân cùng một màu với đường viền của robot.
let accent = { r: 79, g: 230, b: 255 };
function setAccent(hex) {
  const c = new THREE.Color(hex);
  accent = { r: Math.round(c.r * 255), g: Math.round(c.g * 255), b: Math.round(c.b * 255) };
  const root = document.documentElement.style;
  root.setProperty("--nhan", `#${c.getHexString()}`);
  root.setProperty("--nhan-rgb", `${accent.r}, ${accent.g}, ${accent.b}`);
  ring.material.color.copy(c);
  ring2.material.color.copy(c);
  rimOrange.color.copy(c); // đèn viền phía sau cũng theo màu nhấn, để mép robot không ánh cam khi dùng tông cyan
}

function useStyle(key) {
  robot.setStyle(key);
  setAccent(STYLES[key].accent);
}

// ---------- Robot, bàn tay, HUD ----------
const hud = new Hud();
const robot = new Robot(scene);
const flick = new FlickDetector();
const tiltCalibrator = new TiltCalibrator(); // mốc "tay thẳng" riêng cho người chơi, lấy lại mỗi lần tay xuất hiện

let hand;
async function startHand() {
  if (params.get("mode") !== "chuot") {
    try {
      // ?luong=chinh: chạy MediaPipe trên luồng chính (cách cũ) để so sánh tốc độ
      // ?mp=gpu: trong Worker thử card đồ hoạ trước (mặc định thử CPU trước, đo nhanh hơn trên máy thử)
      const delegates = params.get("mp") === "gpu" ? ["GPU", "CPU"] : ["CPU", "GPU"];
      hand = new WebcamHand(document.getElementById("webcam"), {
        useWorker: params.get("luong") !== "chinh",
        delegates,
        sendWidth: Number(params.get("anh")) || 480,
      });
      hud.write("booting hand_tracker (mediapipe) ...");
      await hand.start();
      hud.write(`[ok] webcam ready (${hand.engine}) · show your hand`);
      return;
    } catch (err) {
      hud.write(`[warn] no camera (${err.name || "error"}) -> mouse mode`);
    }
  }
  hand = new MouseHand(window);
  document.addEventListener("mouseleave", () => (hand.pos = null));
  hud.write("[ok] mouse mode · hold left button = lift");
}

robot.onEvent((type, data) => {
  if (type === "move-start") hud.onMoveStart(data.name);
  if (type === "move-end") hud.onMoveEnd(data.name);
  if (type === "lift-start") hud.write("lifting: string tension 4/5 -> body");
  if (type === "lift-end") hud.write("done - heavy lifting", "done");
  if (type === "land" && data.name === "lon") hud.glitch(160);
});

// ---------- Bàn phím ----------
const keys = new Set();
const KEY_MOVES = {
  Space: "nhay",
  KeyF: "lon",
  KeyB: "lon_truoc",
  KeyR: "xoay",
  KeyJ: "dam",
  KeyT: "like",
  KeyW: "vay",
  KeyD: "mua",
};
// Phím 1 – 5: đổi kiểu vẻ ngoài ngay khi đang chơi
const STYLE_KEYS = {
  Digit1: "trang_xanh",
  Digit2: "trang_cam",
  Digit3: "xanh_dem",
  Digit4: "den_cam",
  Digit5: "hologram",
};
addEventListener("keydown", (e) => {
  if (e.code === "KeyP") {
    perfShown = !perfShown;
    perfBox.hidden = !perfShown;
    return;
  }
  if (e.code === "KeyH") {
    const help = document.getElementById("help");
    help.hidden = !help.hidden;
    return;
  }
  if (STYLE_KEYS[e.code] && robot.character) {
    useStyle(STYLE_KEYS[e.code]);
    localStorage.setItem("kieu", STYLE_KEYS[e.code]);
    hud.write(`style -> ${STYLES[STYLE_KEYS[e.code]].name}`);
    hud.glitch(200);
    return;
  }
  if (KEY_MOVES[e.code] && !e.repeat) robot.play(KEY_MOVES[e.code]);
  keys.add(e.code);
  if (e.code === "Space") e.preventDefault();
});
addEventListener("keyup", (e) => keys.delete(e.code));
addEventListener("blur", () => keys.clear());

// ---------- Đo hiệu năng (phím P) ----------
const perf = new PerfMeter(180);
const perfBox = document.getElementById("perf");
let perfShown = false;
let perfTimer = 0;
let lastFrameAt = null;
const predictor = new HandPredictor(); // đoán vị trí ngón tay giữa hai khung webcam

function showPerf() {
  const f = perf.stats("frame");
  const d = perf.stats("detect");
  const s = perf.stats("step");
  const slow = (perf.samples.frame || []).filter((ms) => ms > 25).length;
  perfBox.textContent =
    `vẽ: ${f.p50 ? (1000 / f.p50).toFixed(0) : "-"} khung/giây · khung chậm (>25 ms): ${slow}/${f.count}\n` +
    `mỗi khung: p50 ${f.p50.toFixed(1)} · p95 ${f.p95.toFixed(1)} · max ${f.max.toFixed(0)} ms\n` +
    `nhận tay (${hand && hand.engine ? hand.engine : "-"}): p50 ${d.p50.toFixed(1)} · p95 ${d.p95.toFixed(1)} ms` +
    ` · ${d.count} lần\n` +
    `tính + vẽ 3D: p50 ${s.p50.toFixed(1)} · p95 ${s.p95.toFixed(1)} ms`;
}

// ---------- Vòng lặp ----------
const clock = new THREE.Clock();
let present = false;
let lastShape = null;
let lastTips = null;
let lastPalm = null;
let shownTips = null; // vị trí đầu ngón đang hiển thị (đã làm mượt)
let currentTilt = 0;
let likeSince = null; // lúc bắt đầu giữ dáng "like" (giây)
let likeFired = false; // độ nghiêng tay so với mốc "tay thẳng" (độ) // vị trí lòng bàn tay ở mẫu trước (để tính vận tốc lắc)
let stringAlpha = 0;

// Một bước mô phỏng + vẽ. dt: số giây trôi qua kể từ bước trước.
let time = 0;
function step(dt) {
  const stepStart = performance.now();
  if (lastFrameAt !== null) perf.add("frame", stepStart - lastFrameAt);
  lastFrameAt = stepStart;
  time += dt;
  shaderTime.value = time;

  // Đồng hồ chung cho bàn tay và bộ đoán: bình thường là giờ thật; khi quay GIF (?quay=1) là giờ mô phỏng,
  // vì lúc quay mỗi khung có thể mất vài trăm ms giờ thật.
  const now = QUAY ? time : performance.now() / 1000;
  const h = hand ? hand.update(width, height, now) : { present: false };
  if (h.fresh && hand.lastDetectMs !== undefined && hand.mode === "tay") perf.add("detect", hand.lastDetectMs);
  // Mẫu tay mới (30 lần/giây) đưa vào bộ đoán; lúc vẽ (60 lần/giây) lấy vị trí đoán.
  if (h.present && h.fresh) predictor.add(h.sampleTime, h.tips);
  if (!h.present) predictor.reset();
  const predicted = h.present ? predictor.at(now) || h.tips : null;
  shownTips = predicted ? smoothPoints(shownTips, predicted, dt) : null;
  const tips = shownTips;
  if (h.present !== present) {
    present = h.present;
    hud.setTracking(present, hand && hand.mode);
    if (!present) {
      hud.write(hand && hand.mode === "chuot" ? "[..] mouse lost" : "[!!] hand lost -> idle");
      hud.glitch(320);
      flick.reset();
      predictor.reset();
      tiltCalibrator.reset();
    } else {
      hud.write(hand.mode === "chuot" ? "[ok] mouse tracked" : "[ok] hand tracked");
      hud.glitch(140);
    }
  }

  const robotScreen = toScreen(new THREE.Vector3(robot.x, 0, 0));
  const head = robot.character ? toScreen(robot.headTop()) : toScreen(new THREE.Vector3(robot.x, HEIGHT, 0));

  // Lệnh từ bàn tay
  let move = 0;
  let lift = false;
  if (h.present) {
    // Cử chỉ dùng bộ lọc nhạy; chỉ xét khi có mẫu mới để thời gian đo vận tốc là lúc chụp khung thật.
    const g = h.gesture;
    const flicked = h.fresh ? flick.update(h.sampleTime, g.palm.y, g.size) : false;
    // Đếm thời gian giữ dáng "like" (mỗi lần giữ chỉ like một lần)
    if (g.shape === "like") {
      if (likeSince === null) likeSince = h.sampleTime;
    } else {
      likeSince = null;
      likeFired = false;
    }
    if (h.fresh && hand.mode === "tay") currentTilt = tiltCalibrator.add(handTilt(g.points));
    const cmd = commandFromHand({
      shape: g.shape,
      flick: flicked,
      tilt: hand.mode === "tay" ? currentTilt : null,
      palmX: g.palm.x / width,
      robotX: robotScreen.x / width,
      lastShape,
      likeHeld: likeSince !== null && h.sampleTime - likeSince > 0.45 && !likeFired,
    });
    if (cmd.action === "like") likeFired = true;
    move = cmd.move;
    // Nắm tay: với webcam thì chỉ kéo cả 5 dây (dang tay, co gối, đứng trên đất) như "HEAVY LIFTING" trong video;
    // nhấc bổng robot chỉ dùng cho chuột (giữ chuột trái) và phím G.
    lift = hand.mode === "chuot" ? cmd.lift : false;
    if (cmd.action) robot.play(cmd.action);
    lastShape = g.shape;

    // Giật dây trực tiếp: ngón nào gập thì kéo chi đó của robot (dùng điểm đã lọc mượt).
    // Chuột không có ngón: giữ chuột thì kéo cả 5 dây.
    // (app.curls: công cụ quay GIF đặt độ gập giả lập, vì lúc quay không có webcam)
    const mouseCurls = window.app.curls || [0, 0, 0, 0, 0].map(() => (g.shape === "nam" ? 1 : 0));
    robot.setPull(hand.mode === "tay" ? fingerCurls(h.points) : mouseCurls);
    // Bàn tay kéo ngang nhanh thì người robot lắc theo quán tính
    if (h.fresh && lastPalm) {
      const dtSample = Math.max(1e-3, h.sampleTime - lastPalm.time);
      robot.setSway(((g.palm.x - lastPalm.x) / width / dtSample) * 0.8);
    }
    if (h.fresh) lastPalm = { x: g.palm.x, time: h.sampleTime };

    // Đầu nhìn theo ngón giữa.
    const middle = tips[2];
    const clamp = (v, a) => Math.max(-a, Math.min(a, v));
    robot.setLook(clamp(((middle.x - head.x) / width) * 2.2, 0.7), clamp(((middle.y - head.y) / height) * 1.6, 0.5));
  } else {
    robot.setLook(0, 0);
    robot.setPull([0, 0, 0, 0, 0]);
    robot.setSway(0);
    lastShape = null;
    lastPalm = null;
  }

  // Bàn phím ghi đè bàn tay
  const keyDir = (keys.has("ArrowRight") ? 1 : 0) - (keys.has("ArrowLeft") ? 1 : 0);
  if (keyDir !== 0) move = keyDir * (keys.has("ShiftLeft") || keys.has("ShiftRight") ? 1 : 0.45);
  if (keys.has("KeyG")) lift = true;

  robot.setMove(move);
  robot.setLift(lift);
  robot.update(dt, limits);

  pad.position.x = robot.x;
  const airborne = robot.root.position.y;
  pad.scale.setScalar(1 - Math.min(0.35, airborne * 0.12));
  ring.material.opacity = 0.75 - Math.min(0.4, airborne * 0.15);

  renderer.render(scene, camera);

  // Dây: hiện dần khi có tay, mờ dần khi mất tay
  ctx.clearRect(0, 0, width, height);
  stringAlpha += ((h.present ? 1 : 0) - stringAlpha) * (1 - Math.exp(-8 * dt));
  if (h.present) lastTips = tips;
  if (lastTips && stringAlpha > 0.02) {
    const groups = robot.attachGroups().map((group) => group.map(toScreen));
    drawStrings(ctx, lastTips, groups, {
      tension: Math.min(1, robot.liftY / 1.0),
      alpha: stringAlpha,
      color: accent,
    });
  }

  // HUD
  // Khung ngắm: rộng cố định, cao từ chân tới đỉnh đầu (bám theo khi robot bay lên hoặc bị nhấc).
  const hips = robot.hips();
  const headTop = robot.headTop();
  const topY = Math.max(headTop.y, hips.y + 0.3) + 0.15;
  const footY = Math.min(robot.root.position.y, hips.y - 0.9) - 0.05;
  const top = toScreen(new THREE.Vector3(hips.x - 0.95, topY, 0));
  const bottom = toScreen(new THREE.Vector3(hips.x + 0.95, footY, 0));
  hud.update(dt, robot.state, {
    left: top.x,
    top: top.y,
    right: bottom.x,
    bottom: bottom.y,
    headX: head.x,
    headY: head.y + 6,
  });

  // Số liệu cho công cụ tự kiểm tra (web/tools/thu_webcam_gia.py): ghi từng khung vào app.debugLog
  window.app.debug = {
    t: Math.round(performance.now()),
    present: !!h.present,
    fresh: !!h.fresh,
    tips: tips ? tips.map((p) => [Math.round(p.x * 10) / 10, Math.round(p.y * 10) / 10]) : null,
    curls: robot.pull.map((v) => Math.round(v * 100) / 100),
    shape: h.present ? h.gesture.shape : null,
    state: robot.state,
  };
  if (window.app.debugLog) {
    window.app.debugLog.push(window.app.debug);
    if (window.app.debugLog.length > 3000) window.app.debugLog.shift();
  }

  perf.add("step", performance.now() - stepStart);
  perfTimer += dt;
  if (perfShown && perfTimer > 0.25) {
    perfTimer = 0;
    showPerf();
  }
}

function loop() {
  step(Math.min(clock.getDelta(), 1 / 20));
  requestAnimationFrame(loop);
}

// Cho công cụ quay GIF (web/tools/quay_gif.py) và để thử trên console.
// Chế độ ?quay=1: không tự chạy, công cụ gọi app.step(1/24) từng khung để GIF đều và lặp lại được.
window.app = { robot, hud, keys, step, perf, getHand: () => hand };

const styleParam = params.get("kieu") || localStorage.getItem("kieu") || DEFAULT_STYLE;
robot
  .load(STYLES[styleParam] ? styleParam : DEFAULT_STYLE)
  .then(() => {
    setAccent(STYLES[robot.style].accent);
    hud.write("[ok] agent C03HJV75 online");
    if (!QUAY) requestAnimationFrame(loop);
    startHand().then(() => (window.app.ready = true));
  })
  .catch((err) => {
    hud.write(`[err] cannot load robot: ${err.message}`);
    console.error(err);
  });
