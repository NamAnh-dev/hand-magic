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
    // Giật dây: mức kéo 0..1 của từng sợi (cái, trỏ, giữa, áp út, út) và giá trị đã làm mượt
    this.pull = [0, 0, 0, 0, 0];
    this.smoothPull = [0, 0, 0, 0, 0];
    this.sway = 0; // người lắc theo quán tính khi bàn tay di chuyển ngang
    this.smoothSway = 0;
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

  // Mức kéo của 5 sợi dây (ngón gập càng nhiều thì kéo càng mạnh):
  // ngón cái → tay phải robot, trỏ → gối phải, giữa → ngực, áp út → gối trái, út → tay trái.
  setPull(curls) {
    this.pull = curls.slice(0, 5);
  }

  // Bàn tay di chuyển ngang nhanh thì người robot lắc ngược lại một chút (như con rối bị giật).
  setSway(value) {
    this.sway = Math.max(-1, Math.min(1, value));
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
    if (Math.max(...this.smoothPull) > 0.55) return "gong"; // dây đang kéo mạnh: HEAVY LIFTING như video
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
    // cộng thêm lắc theo quán tính khi bàn tay kéo ngang
    const swing = (this.lift ? Math.sin(this.clock * 2.2) * 0.07 : 0) - this.smoothSway * 0.18;
    this.facing.rotation.z = damp(this.facing.rotation.z, swing, 5, dt);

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

    this.restorePose();
    this.mixer.update(dt);
    this.savePose();
    this.applyLook(dt);
    this.applyPull(dt);
  }

  // Các xương được "giật dây" cộng thêm góc lên trên clip.
  puppetBones() {
    const b = this.character.bones;
    return [b.Head, b.Spine1, b.RightArm, b.RightForeArm, b.LeftArm, b.LeftForeArm, b.RightUpLeg, b.RightLeg, b.LeftUpLeg, b.LeftLeg];
  }

  // Bộ trộn clip chỉ ghi góc xương khi giá trị đổi, nên trước khi chạy clip phải trả các xương về tư thế
  // thuần của clip (đã lưu), nếu không góc cộng thêm sẽ bị cộng dồn mãi.
  restorePose() {
    for (const bone of this.puppetBones()) {
      if (bone.userData.pure) bone.quaternion.copy(bone.userData.pure);
    }
  }

  savePose() {
    for (const bone of this.puppetBones()) {
      bone.userData.pure = (bone.userData.pure || new THREE.Quaternion()).copy(bone.quaternion);
    }
  }

  // Xoay thêm một xương quanh một trục cho trong không gian thế giới (không phụ thuộc trục riêng của xương).
  addWorldRotation(bone, worldAxis, angle) {
    if (!bone || Math.abs(angle) < 1e-4) return;
    const parentRot = bone.parent.getWorldQuaternion(new THREE.Quaternion()).invert();
    const axis = worldAxis.clone().applyQuaternion(parentRot).normalize();
    bone.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(axis, angle));
    bone.updateMatrixWorld(true);
  }

  // Giật dây: kéo tay sang ngang lên trên, kéo gối ra trước lên trên, kéo ngực ngửa lên.
  // Mượt nhờ giảm chấn; lúc đang lộn / xoay thì giảm tác dụng để không phá động tác.
  applyPull(dt) {
    const strength = this.shot ? 0.25 : 1;
    for (let i = 0; i < 5; i++) {
      this.smoothPull[i] = damp(this.smoothPull[i], this.pull[i] * strength, 10, dt);
    }
    this.smoothSway = damp(this.smoothSway, this.sway, 6, dt);

    const b = this.character.bones;
    const turn = this.facing.getWorldQuaternion(new THREE.Quaternion());
    const forward = new THREE.Vector3(0, 0, 1).applyQuaternion(turn); // hướng mặt robot
    const side = new THREE.Vector3(1, 0, 0).applyQuaternion(turn); // sang trái của robot
    const [thumb, index, middle, ring, pinky] = this.smoothPull;

    // Tay: cánh tay trên giơ sang ngang (tối đa ~95°), cẳng tay hơi gập
    this.addWorldRotation(b.RightArm, forward, -thumb * 1.65);
    this.addWorldRotation(b.RightForeArm, forward, -thumb * 0.5);
    this.addWorldRotation(b.LeftArm, forward, pinky * 1.65);
    this.addWorldRotation(b.LeftForeArm, forward, pinky * 0.5);
    // Chân: đùi nâng ra trước (tối đa ~45°), cẳng chân gập về sau như bị kéo ở gối.
    // Cả hai gối cùng bị kéo (ví dụ nắm tay) thì giảm bớt để robot vẫn đứng trên đất như video,
    // không bị lơ lửng.
    const legScale = 1 - 0.6 * Math.min(index, ring);
    this.addWorldRotation(b.RightUpLeg, side, -index * 0.8 * legScale);
    this.addWorldRotation(b.RightLeg, side, index * 1.1 * legScale);
    this.addWorldRotation(b.LeftUpLeg, side, -ring * 0.8 * legScale);
    this.addWorldRotation(b.LeftLeg, side, ring * 1.1 * legScale);
    // Ngực ngửa ra sau, đầu ngẩng lên
    this.addWorldRotation(b.Spine1, side, -middle * 0.35);
    this.addWorldRotation(b.Head, side, -middle * 0.3);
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

  // Điểm buộc dây (toạ độ thế giới), mỗi ngón 2 điểm, theo thứ tự ngón cái → ngón út
  // (giống video: mỗi đầu ngón nối 2–3 điểm trên robot nên dây chụm lại ở đầu ngón).
  // Robot quay mặt ra camera nên tay phải của robot nằm bên trái màn hình.
  attachGroups() {
    const b = this.character.bones;
    const groups = [
      [b.RightHand, b.RightForeArm], // ngón cái: bàn tay + khuỷu tay phải
      [b.RightLeg, b.RightFoot], // ngón trỏ: gối + cổ chân phải
      [b.HeadTop_End || b.Head, b.Spine2], // ngón giữa: đỉnh đầu + ngực
      [b.LeftLeg, b.LeftFoot], // ngón áp út: gối + cổ chân trái
      [b.LeftHand, b.LeftForeArm], // ngón út: bàn tay + khuỷu tay trái
    ];
    return groups.map((group) => group.filter(Boolean).map((bone) => bone.getWorldPosition(new THREE.Vector3())));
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
