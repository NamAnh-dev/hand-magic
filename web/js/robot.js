// Robot: nhân vật ma-nơ-canh của Mixamo cùng các động tác do người thật diễn (motion capture).
//
// Vì sao mượt:
// 1. Đứng / đi / chạy là 3 clip phát cùng lúc, trộn theo tốc độ (không bao giờ đổi đột ngột).
// 2. Động tác một lần (nhảy, lộn, đấm...) hiện dần lên trên 0,2 giây rồi mờ dần về lại.
// 3. Vị trí, hướng quay, độ cao khi bị nhấc đều đi theo "lò xo giảm chấn",
//    không nhảy thẳng tới giá trị mới.
// Lộn và xoay là động tác thật của Mixamo, không phải code tự xoay robot.

import * as THREE from "three";
import { loadCharacter, applyStyle, HEIGHT } from "./nhan_vat.js";
import { decideAction } from "./motion.js";

const WALK_SPEED = 1.5;
const RUN_SPEED = 4.0;

// Lệnh → clip nào, phát nhanh bao nhiêu, trạng thái trên HUD, độ ưu tiên (cao thì được ngắt động tác thấp),
// và được di chuyển bao nhiêu phần tốc độ trong lúc diễn (đi lại không bao giờ bị khoá hẳn).
// Thời lượng sau khi cắt + tăng tốc: nhảy ~1,0 s, lộn ~1,1 s, xoay đá ~1,25 s, đấm ~0,7 s.
const MOVES = {
  nhay: { clip: "nhay", speed: 1.4, state: "nhay", priority: 2, moveFactor: 1 },
  lon: { clip: "lon_sau", speed: 1.4, state: "lon", priority: 3, moveFactor: 0.5 },
  lon_truoc: { clip: "lon_truoc", speed: 1.25, state: "lon", priority: 3, moveFactor: 0.5 },
  xoay: { clip: "xoay", speed: 1.6, state: "xoay", priority: 3, moveFactor: 0.5 },
  dam: { clip: "dam", speed: 1.3, state: "dam", priority: 2, moveFactor: 0.4 },
  like: { clip: "like", speed: 1.6, state: "like", priority: 1, moveFactor: 0.5 },
  vay: { clip: "vay", speed: 1.0, state: "vay", priority: 1, moveFactor: 0.5, duration: 1.6 }, // clip 0,5 s, lặp 3 lần
  mua: { clip: "mua", speed: 1.0, state: "mua", priority: 0, moveFactor: 0.3, duration: 4 },
};

// Đưa một giá trị về đích theo kiểu giảm chấn mũ (không phụ thuộc tốc độ khung hình).
function damp(current, target, speed, dt) {
  return current + (target - current) * (1 - Math.exp(-speed * dt));
}

export class Robot {
  constructor(scene) {
    this.scene = scene;
    // Cây nhóm: root (vị trí) → facing (quay mặt) → model
    this.root = new THREE.Group();
    this.facing = new THREE.Group();
    this.root.add(this.facing);
    scene.add(this.root);

    this.x = -2.0;
    this.vx = 0;
    this.move = 0; // lệnh đi: -1..1
    this.lift = false;
    this.liftY = 0;
    this.liftVel = 0;
    this.liftWeight = 0; // độ đậm của clip "bị treo"
    this.shot = null; // động tác một lần đang chạy
    this.shotWeight = 0;
    this.headLook = { yaw: 0, pitch: 0 };
    this.smoothLook = { yaw: 0, pitch: 0 };
    this.listeners = [];
  }

  async load(style) {
    this.character = await loadCharacter();
    this.model = this.character.model;
    this.facing.add(this.model);
    this.setStyle(style);

    this.mixer = new THREE.AnimationMixer(this.model);
    this.actions = {};
    for (const [name, clip] of Object.entries(this.character.clips)) {
      this.actions[name] = this.mixer.clipAction(clip);
    }
    // Đứng / đi / chạy / bị treo luôn chạy, chỉ đổi trọng số.
    for (const name of ["dung", "di", "chay", "treo"]) {
      this.actions[name].play();
      this.actions[name].setEffectiveWeight(name === "dung" ? 1 : 0);
    }
    this.root.position.x = this.x;
    return this;
  }

  setStyle(key) {
    applyStyle(this.character, key);
    this.style = key;
  }

  onEvent(fn) {
    this.listeners.push(fn);
  }

  emit(type, data) {
    for (const fn of this.listeners) fn(type, data);
  }

  setMove(value) {
    this.move = Math.max(-1, Math.min(1, value));
  }

  setLift(on) {
    if (on && !this.lift) this.emit("lift-start");
    if (!on && this.lift) this.emit("lift-end");
    this.lift = on;
  }

  // Đầu nhìn theo ngón giữa (giật dây nhẹ lên trên động tác đang diễn).
  setLook(yaw, pitch) {
    this.headLook.yaw = yaw;
    this.headLook.pitch = pitch;
  }

  // Yêu cầu một động tác một lần. Đang diễn động tác khác thì: ngắt ngay nếu động tác mới quan trọng hơn
  // hoặc động tác cũ đã qua phần chính; nếu không thì để chờ (chỉ giữ lệnh mới nhất).
  play(name) {
    const move = MOVES[name];
    if (!move || !this.actions[move.clip]) return false;
    if (this.lift) return false; // đang bị dây nhấc thì không làm động tác khác

    const current = this.shot ? { priority: this.shot.move.priority, progress: this.shot.t } : null;
    if (decideAction(current, move) === "queue") {
      this.pending = name;
      return false;
    }
    this.pending = null;
    this.start(name, move);
    return true;
  }

  start(name, move) {
    const action = this.actions[move.clip];
    if (this.shot && this.shot.action !== action) {
      this.shot.action.fadeOut(0.15); // động tác cũ mờ dần trong lúc động tác mới hiện lên
      this.emit("move-end", { name: this.shot.move.state });
    }
    action.reset();
    action.fadeIn(0.15);
    action.setLoop(move.duration ? THREE.LoopRepeat : THREE.LoopOnce, Infinity);
    action.clampWhenFinished = true;
    action.timeScale = move.speed;
    action.setEffectiveWeight(1);
    action.play();
    const duration = move.duration || action.getClip().duration / move.speed;
    this.shot = { name, move, action, duration, t: 0 };
    this.emit("move-start", { name: move.state, duration });
  }

  get state() {
    if (this.shot) return this.shot.move.state;
    if (this.lift || this.liftY > 0.25) return "gong";
    const speed = Math.abs(this.vx);
    if (speed > (WALK_SPEED + RUN_SPEED) / 2) return "chay";
    if (speed > 0.25) return "di";
    return "dung";
  }

  // limits: {min, max} là khoảng robot được đi theo trục ngang.
  update(dt, limits) {
    if (!this.mixer) return;
    this.clock = (this.clock || 0) + dt;

    // --- Di chuyển ngang (không bao giờ khoá hẳn: lúc diễn động tác chỉ đi chậm lại) ---
    const factor = this.lift ? 0 : this.shot ? this.shot.move.moveFactor : 1;
    const speed = Math.abs(this.move) > 0.75 ? RUN_SPEED : WALK_SPEED;
    const targetVx = factor * this.move * speed * Math.min(1, Math.abs(this.move) / 0.75 + 0.2);
    this.vx = damp(this.vx, targetVx, 5, dt);
    this.x += this.vx * dt;
    if (this.x < limits.min || this.x > limits.max) {
      this.x = Math.max(limits.min, Math.min(limits.max, this.x));
      this.vx = 0;
    }
    this.root.position.x = this.x;

    // --- Quay mặt: đi thì quay nghiêng 3/4 về hướng đi, đứng thì quay ra camera ---
    const targetYaw = Math.abs(this.vx) > 0.3 ? Math.sign(this.vx) * 1.1 : 0;
    this.facing.rotation.y = damp(this.facing.rotation.y, targetYaw, 6, dt);

    // Bị dây nhấc thì dừng động tác đang diễn
    if (this.lift && this.shot) {
      this.shot.action.fadeOut(0.2);
      this.emit("move-end", { name: this.shot.move.state });
      this.shot = null;
      this.pending = null;
    }
    // Lệnh đang chờ: làm ngay khi được phép
    if (this.pending) this.play(this.pending);

    // --- Động tác một lần: hiện dần, giữ, rồi mờ dần ---
    if (this.shot) {
      const shot = this.shot;
      shot.t += dt / shot.duration;
      const fadeStart = 1 - Math.min(0.35, 0.3 / shot.duration); // 0,3 giây cuối thì mờ dần
      this.shotWeight = shot.t < fadeStart ? damp(this.shotWeight, 1, 12, dt) : Math.max(0, (1 - shot.t) / (1 - fadeStart));
      if (shot.t >= 1) {
        shot.action.stop();
        this.emit("move-end", { name: shot.move.state });
        this.shot = null;
        this.shotWeight = 0;
      }
    }

    // --- Bị dây nhấc lên (nắm tay): lò xo kéo lên, thả ra thì rơi xuống ---
    // Clip "bị treo" đã tự nâng hông lên, nên dây chỉ cần nhấc thêm một chút.
    const liftTarget = this.lift ? 0.35 + 0.05 * Math.sin(this.clock * 3.6) : 0;
    const k = this.lift ? 26 : 38;
    const c = this.lift ? 7 : 6;
    this.liftVel += (k * (liftTarget - this.liftY) - c * this.liftVel) * dt;
    this.liftY += this.liftVel * dt;
    if (this.liftY < 0) {
      if (this.liftVel < -2.5) this.emit("land", { name: "gong" });
      this.liftY = 0;
      this.liftVel = 0;
    }
    this.liftWeight = damp(this.liftWeight, this.lift ? 1 : 0, 7, dt);
    this.root.position.y = this.liftY;
    // Đang treo thì người đung đưa nhẹ như con rối.
    this.facing.rotation.z = damp(this.facing.rotation.z, this.lift ? Math.sin(this.clock * 2.2) * 0.07 : 0, 4, dt);

    // --- Trộn các clip theo trọng số ---
    const s = Math.abs(this.vx);
    const walkPart = Math.min(1, s / WALK_SPEED);
    const runPart = Math.max(0, Math.min(1, (s - WALK_SPEED) / (RUN_SPEED - WALK_SPEED)));
    const base = (1 - this.shotWeight) * (1 - this.liftWeight);
    this.actions.dung.setEffectiveWeight(base * (1 - walkPart));
    this.actions.di.setEffectiveWeight(base * walkPart * (1 - runPart));
    this.actions.chay.setEffectiveWeight(base * runPart);
    this.actions.treo.setEffectiveWeight((1 - this.shotWeight) * this.liftWeight);
    if (this.shot) this.shot.action.setEffectiveWeight(this.shotWeight);
    // Bước chân khớp tốc độ di chuyển
    this.actions.di.timeScale = 0.7 + 0.4 * walkPart;
    this.actions.chay.timeScale = 0.85 + 0.25 * runPart;

    this.restoreHead();
    this.mixer.update(dt);
    this.saveHead();
    this.applyLook(dt);
  }

  // Bộ trộn clip chỉ ghi góc xương khi giá trị đổi, nên trước khi chạy clip phải trả đầu về tư thế
  // thuần của clip, nếu không góc "nhìn theo ngón tay" sẽ bị cộng dồn mãi.
  restoreHead() {
    const head = this.character.bones.Head;
    if (head.userData.pure) head.quaternion.copy(head.userData.pure);
  }

  saveHead() {
    const head = this.character.bones.Head;
    head.userData.pure = (head.userData.pure || new THREE.Quaternion()).copy(head.quaternion);
  }

  applyLook(dt) {
    const free = !this.shot && !this.lift;
    this.smoothLook.yaw = damp(this.smoothLook.yaw, free ? this.headLook.yaw : 0, 6, dt);
    this.smoothLook.pitch = damp(this.smoothLook.pitch, free ? this.headLook.pitch : 0, 6, dt);
    const turn = new THREE.Quaternion().setFromEuler(
      new THREE.Euler(this.smoothLook.pitch * 0.5, this.smoothLook.yaw * 0.7, 0, "YXZ"),
    );
    this.character.bones.Head.quaternion.multiply(turn);
  }

  // 5 điểm buộc dây (toạ độ thế giới), theo thứ tự ngón cái → ngón út.
  // Robot quay mặt ra camera nên tay phải của robot nằm bên trái màn hình.
  attachPoints() {
    const b = this.character.bones;
    const order = [b.RightHand, b.RightLeg, b.HeadTop_End || b.Head, b.LeftLeg, b.LeftHand];
    return order.map((bone) => bone.getWorldPosition(new THREE.Vector3()));
  }

  // Đỉnh đầu (thế giới): để đặt thẻ AGENT bám theo cả khi đang lộn.
  headTop() {
    const b = this.character.bones;
    return (b.HeadTop_End || b.Head).getWorldPosition(new THREE.Vector3());
  }

  // Tâm hông (thế giới): để khung ngắm bám theo người.
  hips() {
    return this.character.bones.Hips.getWorldPosition(new THREE.Vector3());
  }
}

export { HEIGHT };
