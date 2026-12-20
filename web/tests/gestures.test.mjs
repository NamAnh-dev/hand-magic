// Test phần đọc cử chỉ. Chạy: node --test web/tests
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  palmCenter,
  extendedFingers,
  handShape,
  FlickDetector,
  OneEuroFilter,
  commandFromHand,
  handTilt,
  fingerCurls,
  TiltCalibrator,
} from "../js/gestures.js";

// Tạo 21 điểm bàn tay giả, lòng bàn tay hướng camera, cổ tay ở dưới.
// fingers: 5 giá trị true (duỗi) / false (gập) cho cái, trỏ, giữa, áp út, út.
function makeHand(fingers, { cx = 0.5, cy = 0.6, s = 0.1, pinch = false } = {}) {
  const p = new Array(21).fill(null).map(() => ({ x: cx, y: cy }));
  p[0] = { x: cx, y: cy + s }; // cổ tay
  const baseX = [-0.6, -0.35, 0, 0.35, 0.7]; // vị trí ngang của 5 ngón
  for (let f = 0; f < 5; f++) {
    const bx = cx + baseX[f] * s;
    const base = f === 0 ? { x: cx - 0.4 * s, y: cy + 0.5 * s } : { x: bx, y: cy };
    const ids = f === 0 ? [1, 2, 3, 4] : [1, 2, 3, 4].map((k) => f * 4 + k);
    p[ids[0]] = base;
    if (fingers[f]) {
      // Duỗi: đi thẳng ra xa cổ tay (thẳng lên, riêng ngón cái chĩa sang trái).
      const dir = f === 0 ? { x: -1, y: -0.2 } : { x: 0, y: -1 };
      for (let k = 1; k < 4; k++) {
        p[ids[k]] = { x: base.x + dir.x * s * 0.4 * k, y: base.y + dir.y * s * 0.4 * k };
      }
    } else {
      // Gập: khớp giữa nhô lên rồi đầu ngón quay về gần lòng bàn tay.
      p[ids[1]] = { x: base.x, y: base.y - s * 0.3 };
      p[ids[2]] = { x: base.x, y: base.y - s * 0.35 };
      p[ids[3]] = { x: f === 0 ? cx : base.x, y: base.y + s * 0.15 };
    }
  }
  if (pinch) {
    p[4] = { x: p[8].x + 0.005, y: p[8].y };
  }
  return p;
}

test("tâm bàn tay nằm giữa cổ tay và các khớp gốc ngón", () => {
  const c = palmCenter(makeHand([true, true, true, true, true]));
  assert.ok(Math.abs(c.x - 0.5) < 0.02);
  assert.ok(c.y > 0.6 && c.y < 0.7);
});

test("nhận đúng ngón duỗi và ngón gập", () => {
  assert.deepEqual(extendedFingers(makeHand([true, true, true, true, true])), [true, true, true, true, true]);
  assert.deepEqual(extendedFingers(makeHand([false, true, false, false, false])), [false, true, false, false, false]);
});

test("đặt tên đúng các hình dạng bàn tay", () => {
  assert.equal(handShape(makeHand([true, true, true, true, true])), "xoe");
  assert.equal(handShape(makeHand([false, false, false, false, false])), "nam");
  assert.equal(handShape(makeHand([false, true, true, false, false])), "hai");
  assert.equal(handShape(makeHand([false, true, false, false, false])), "mot");
  assert.equal(handShape(makeHand([true, true, true, true, true], { pinch: true })), "chum");
});

test("giơ ngón cái lên là 'like', nắm tay thường thì không", () => {
  const hand = makeHand([false, false, false, false, false]);
  const s = 0.1;
  // dựng ngón cái thẳng lên trên khớp gốc ngón trỏ
  hand[2] = { x: 0.45, y: 0.6 };
  hand[3] = { x: 0.45, y: 0.53 };
  hand[4] = { x: 0.45, y: 0.6 - s * 1.6 };
  assert.equal(handShape(hand), "like");
  assert.equal(handShape(makeHand([false, false, false, false, false])), "nam");
});

test("hất tay lên nhanh thì nhận, đi lên chậm thì không", () => {
  const fast = new FlickDetector();
  let fired = false;
  for (let i = 0; i <= 10; i++) {
    const t = i / 30;
    fired = fast.update(t, 0.7 - i * 0.02, 0.1) || fired; // 0,6 khung hình / giây = 6 cỡ tay / giây
  }
  assert.equal(fired, true);

  const slow = new FlickDetector();
  let firedSlow = false;
  for (let i = 0; i <= 30; i++) {
    firedSlow = slow.update(i / 30, 0.7 - i * 0.002, 0.1) || firedSlow;
  }
  assert.equal(firedSlow, false);
});

test("một cú hất dài liên tục chỉ tính là một lần", () => {
  const d = new FlickDetector();
  let count = 0;
  for (let i = 0; i <= 30; i++) {
    if (d.update(i / 30, 0.9 - i * 0.03, 0.1)) count++; // đi lên nhanh suốt 1 giây
  }
  assert.equal(count, 1);
});

test("hất, dừng tay, rồi hất lần nữa thì tính hai lần", () => {
  const d = new FlickDetector();
  let count = 0;
  let y = 0.9;
  for (let i = 0; i <= 60; i++) {
    const t = i / 30;
    const moving = t < 0.3 || (t > 1.0 && t < 1.3); // hất 2 lần, giữa hai lần đứng yên
    if (moving) y -= 0.03;
    if (d.update(t, y, 0.1)) count++;
  }
  assert.equal(count, 2);
});

test("bộ lọc One Euro làm giảm rung khi tay đứng yên", () => {
  const f = new OneEuroFilter();
  let maxJump = 0;
  let prev = null;
  for (let i = 0; i < 120; i++) {
    const noisy = 0.5 + (i % 2 === 0 ? 0.01 : -0.01); // rung 1% qua lại
    const out = f.filter(noisy, i / 30);
    if (prev !== null && i > 10) maxJump = Math.max(maxJump, Math.abs(out - prev));
    prev = out;
  }
  assert.ok(maxJump < 0.01, `vẫn rung ${maxJump}`);
});

test("bộ lọc One Euro vẫn bám kịp khi tay di chuyển nhanh", () => {
  const f = new OneEuroFilter();
  let out = 0;
  for (let i = 0; i <= 30; i++) out = f.filter(i / 30, i / 30); // đi đều từ 0 tới 1 trong 1 giây
  assert.ok(out > 0.85, `trễ quá: ${out}`);
});

test("chuột: robot đi về phía con trỏ khi con trỏ ra xa", () => {
  assert.equal(commandFromHand({ shape: "xoe", flick: false, palmX: 0.55, robotX: 0.5 }).move, 0);
  assert.ok(commandFromHand({ shape: "xoe", flick: false, palmX: 0.8, robotX: 0.5 }).move > 0.3);
  assert.equal(commandFromHand({ shape: "xoe", flick: false, palmX: 0.0, robotX: 0.9 }).move, -1);
});

test("đo độ nghiêng bàn tay", () => {
  const up = makeHand([true, true, true, true, true]);
  assert.ok(Math.abs(handTilt(up)) < 1);
  const right = up.map((p) => ({ ...p }));
  right[9] = { x: right[0].x + 0.1, y: right[0].y - 0.1 }; // nghiêng 45 độ sang phải
  assert.ok(Math.abs(handTilt(right) - 45) < 0.5);
});

test("webcam: nghiêng tay để đi, tay để đâu cũng không ảnh hưởng", () => {
  const cmd = (tilt, palmX) => commandFromHand({ shape: "xoe", flick: false, tilt, palmX, robotX: 0.2 }).move;
  assert.equal(cmd(5, 0.9), 0); // tay thẳng, để xa bên phải: robot vẫn đứng
  assert.ok(cmd(27, 0.9) > 0.3 && cmd(27, 0.9) < 1); // nghiêng phải vừa: đi
  assert.equal(cmd(-50, 0.9), -1); // nghiêng trái nhiều: chạy sang trái
});

test("đang nắm tay thì hất tay không làm robot nhảy", () => {
  assert.equal(commandFromHand({ shape: "nam", flick: true, tilt: 0 }).action, null);
});

test("hất tay: số ngón quyết định kiểu nhảy", () => {
  const base = { flick: true, palmX: 0.5, robotX: 0.5 };
  assert.equal(commandFromHand({ ...base, shape: "xoe" }).action, "nhay");
  assert.equal(commandFromHand({ ...base, shape: "hai" }).action, "lon");
  assert.equal(commandFromHand({ ...base, shape: "mot" }).action, "xoay");
});

test("chụm ngón chỉ đấm một lần cho mỗi lần chụm", () => {
  const base = { flick: false, palmX: 0.5, robotX: 0.5, shape: "chum" };
  assert.equal(commandFromHand({ ...base, lastShape: "xoe" }).action, "dam");
  assert.equal(commandFromHand({ ...base, lastShape: "chum" }).action, null);
});

test("nắm tay thì robot bị nhấc lên và đứng yên", () => {
  const cmd = commandFromHand({ shape: "nam", flick: false, palmX: 0.9, robotX: 0.2 });
  assert.equal(cmd.lift, true);
  assert.equal(cmd.move, 0);
});

test("độ gập ngón: xoè thì gần 0, nắm thì gần 1", () => {
  const open = fingerCurls(makeHand([true, true, true, true, true]));
  const fist = fingerCurls(makeHand([false, false, false, false, false]));
  for (let f = 1; f < 5; f++) {
    assert.ok(open[f] < 0.2, `ngón ${f} xoè mà gập ${open[f]}`);
    assert.ok(fist[f] > 0.8, `ngón ${f} nắm mà gập ${fist[f]}`);
  }
});

test("độ gập ngón: chỉ gập ngón út thì chỉ ngón út cao", () => {
  const c = fingerCurls(makeHand([true, true, true, true, false]));
  assert.ok(c[4] > 0.8);
  assert.ok(c[1] < 0.2 && c[2] < 0.2 && c[3] < 0.2);
});

test("mốc tay thẳng: tay giơ tự nhiên hơi nghiêng 20 độ thì robot không tự đi", () => {
  const c = new TiltCalibrator();
  let rel = 0;
  for (let i = 0; i < 60; i++) rel = c.add(-20 + Math.sin(i) * 2); // để yên, hơi rung
  const move = commandFromHand({ shape: "xoe", flick: false, tilt: rel }).move;
  assert.equal(move, 0);
});

test("mốc tay thẳng: nghiêng thật so với mốc thì vẫn đi đúng chiều", () => {
  const c = new TiltCalibrator();
  for (let i = 0; i < 20; i++) c.add(-20);
  const rel = c.add(-20 + 35); // nghiêng sang phải 35 độ so với lúc đầu
  assert.ok(commandFromHand({ shape: "xoe", flick: false, tilt: rel }).move > 0.5);
});

test("mốc tay thẳng: đang nghiêng để đi thì mốc không bị kéo theo", () => {
  const c = new TiltCalibrator();
  for (let i = 0; i < 20; i++) c.add(0);
  let rel = 0;
  for (let i = 0; i < 90; i++) rel = c.add(30); // giữ nghiêng 3 giây
  assert.ok(Math.abs(rel - 30) < 1e-9);
});

test("like chỉ tính khi đã giữ dáng đủ lâu", () => {
  assert.equal(commandFromHand({ shape: "like", flick: false, tilt: 0, likeHeld: false }).action, null);
  assert.equal(commandFromHand({ shape: "like", flick: false, tilt: 0, likeHeld: true }).action, "like");
});
