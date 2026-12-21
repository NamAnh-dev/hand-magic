// Test phần làm mượt. Chạy: node --test web/tests
import { test } from "node:test";
import assert from "node:assert/strict";
import { HandPredictor, decideAction, percentile, PerfMeter, smoothPoints } from "../js/motion.js";

test("chưa có mẫu thì không đoán, có 1 mẫu thì trả đúng mẫu đó", () => {
  const p = new HandPredictor();
  assert.equal(p.at(1), null);
  p.add(1, [{ x: 10, y: 20 }]);
  assert.deepEqual(p.at(1.02), [{ x: 10, y: 20 }]);
});

test("tay đi đều thì đoán đúng vị trí giữa hai khung webcam", () => {
  const p = new HandPredictor();
  p.add(0, [{ x: 0, y: 0 }]);
  p.add(1 / 30, [{ x: 10, y: 0 }]); // 300 điểm ảnh / giây
  const [q] = p.at(1 / 30 + 1 / 60); // nửa khung webcam sau
  assert.ok(Math.abs(q.x - 15) < 1e-9);
});

test("không đoán xa quá giới hạn (tay mất dấu vẫn không bay đi)", () => {
  const p = new HandPredictor({ maxAhead: 0.045 });
  p.add(0, [{ x: 0, y: 0 }]);
  p.add(0.1, [{ x: 100, y: 0 }]); // 1000 điểm ảnh / giây
  const [q] = p.at(2.0); // rất lâu sau
  assert.ok(Math.abs(q.x - 145) < 1e-9); // chỉ thêm 0,045 s × 1000
});

test("vận tốc quá lớn (nhận tay bị nhảy) thì bị chặn lại", () => {
  const p = new HandPredictor({ maxSpeed: 1000 });
  p.add(0, [{ x: 0, y: 0 }]);
  p.add(0.01, [{ x: 100, y: 0 }]); // 10 000 điểm ảnh / giây: vô lý
  const [q] = p.at(0.04);
  assert.ok(q.x <= 100 + 1000 * 0.03 + 1e-9);
});

test("mẫu đến muộn (thời gian lùi) bị bỏ qua", () => {
  const p = new HandPredictor();
  p.add(1, [{ x: 5, y: 5 }]);
  p.add(0.5, [{ x: 99, y: 99 }]);
  assert.deepEqual(p.at(1), [{ x: 5, y: 5 }]);
});

test("đang rảnh thì làm ngay", () => {
  assert.equal(decideAction(null, { priority: 1 }), "start");
});

test("động tác quan trọng hơn thì ngắt ngay", () => {
  assert.equal(decideAction({ priority: 1, progress: 0.1 }, { priority: 3 }), "start");
});

test("động tác cũ đã qua phần chính thì ngắt, chưa qua thì chờ", () => {
  assert.equal(decideAction({ priority: 3, progress: 0.7 }, { priority: 2 }), "start");
  assert.equal(decideAction({ priority: 3, progress: 0.3 }, { priority: 2 }), "queue");
});

test("percentile tính đúng", () => {
  const v = Array.from({ length: 100 }, (_, i) => i + 1); // 1..100
  assert.equal(percentile(v, 50), 50);
  assert.equal(percentile(v, 95), 95);
  assert.equal(percentile([], 95), 0);
});

test("PerfMeter chỉ giữ số mẫu gần nhất", () => {
  const m = new PerfMeter(3);
  for (const ms of [100, 1, 2, 3]) m.add("detect", ms);
  const s = m.stats("detect");
  assert.equal(s.count, 3);
  assert.equal(s.max, 3);
});

test("không đoán xa hơn khoảng cách giữa hai mẫu", () => {
  const p = new HandPredictor({ maxAhead: 1 });
  p.add(0, [{ x: 0, y: 0 }]);
  p.add(0.05, [{ x: 10, y: 0 }]); // 200 điểm ảnh / giây, hai mẫu cách 0,05 s
  const [q] = p.at(0.5);
  assert.ok(Math.abs(q.x - 20) < 1e-9); // chỉ đoán thêm 0,05 s
});

test("làm mượt hiển thị: trượt dần về đích, không nhảy", () => {
  let shown = smoothPoints(null, [{ x: 0, y: 0 }], 1 / 60);
  assert.deepEqual(shown, [{ x: 0, y: 0 }]);
  shown = smoothPoints(shown, [{ x: 100, y: 0 }], 1 / 60);
  assert.ok(shown[0].x > 10 && shown[0].x < 50);
  for (let i = 0; i < 60; i++) shown = smoothPoints(shown, [{ x: 100, y: 0 }], 1 / 60);
  assert.ok(Math.abs(shown[0].x - 100) < 0.01);
});
