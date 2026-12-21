// Các phép tính làm mượt và cảm giác điều khiển (hàm thuần, test được bằng Node).
//
// 1. HandPredictor: webcam chỉ có ~30 khung/giây nhưng màn hình vẽ 60 khung/giây.
//    Giữa hai khung webcam, đoán trước vị trí tay theo vận tốc (ngoại suy), có giới hạn để tay không "bay" đi.
// 2. decideAction: có lệnh động tác mới khi robot đang diễn động tác khác thì làm ngay, để chờ, hay bỏ qua.
// 3. PerfMeter: đo thời gian (khung hình, nhận tay) để biết app nghẽn ở đâu.

// ---------- 1. Đoán vị trí tay giữa hai khung webcam ----------
export class HandPredictor {
  constructor({ maxAhead = 0.1, maxSpeed = 4000 } = {}) {
    // Đoán trước tối đa ngần này giây, và không quá khoảng cách giữa hai mẫu gần nhất.
    // (ChatGPT gợi ý 30–50 ms cho webcam 30 mẫu/giây; trên máy thử, nhận tay chạy ở Worker chỉ ~14 mẫu/giây
    // nên cần đoán xa hơn, tới hết khoảng trống giữa hai mẫu.)
    this.maxAhead = maxAhead;
    this.maxSpeed = maxSpeed; // vận tốc tối đa (điểm ảnh / giây), tránh đoán quá đà khi nhận tay bị nhảy
    this.prev = null;
    this.last = null;
  }

  // Thêm một mẫu mới: time = lúc chụp khung (giây), points = mảng {x, y}.
  add(time, points) {
    if (this.last && time <= this.last.time) return; // mẫu cũ hoặc trùng: bỏ qua
    this.prev = this.last;
    this.last = { time, points: points.map((p) => ({ x: p.x, y: p.y })) };
  }

  reset() {
    this.prev = null;
    this.last = null;
  }

  // Vị trí đoán tại thời điểm vẽ `now` (giây).
  at(now) {
    if (!this.last) return null;
    if (!this.prev) return this.last.points;
    const span = this.last.time - this.prev.time;
    if (span <= 0 || span > 0.2) return this.last.points; // hai mẫu cách quá xa: không đoán
    const ahead = Math.max(0, Math.min(now - this.last.time, this.maxAhead, span));
    return this.last.points.map((p, i) => {
      const q = this.prev.points[i];
      let vx = (p.x - q.x) / span;
      let vy = (p.y - q.y) / span;
      const speed = Math.hypot(vx, vy);
      if (speed > this.maxSpeed) {
        vx *= this.maxSpeed / speed;
        vy *= this.maxSpeed / speed;
      }
      return { x: p.x + vx * ahead, y: p.y + vy * ahead };
    });
  }
}

// Làm mượt vị trí hiển thị: mỗi khung vẽ, điểm hiển thị tiến dần về điểm đích (giảm chấn mũ).
// Khi có mẫu tay mới và vị trí đoán bị lệch, điểm hiển thị trượt tới chứ không nhảy.
export function smoothPoints(shown, target, dt, rate = 22) {
  if (!shown || shown.length !== target.length) return target.map((p) => ({ x: p.x, y: p.y }));
  const k = 1 - Math.exp(-rate * dt);
  return shown.map((p, i) => ({ x: p.x + (target[i].x - p.x) * k, y: p.y + (target[i].y - p.y) * k }));
}

// ---------- 2. Ngắt hay chờ động tác ----------
// current: { priority, progress (0..1) } của động tác đang diễn, hoặc null nếu đang rảnh.
// Quy tắc (theo góp ý: "lệnh mới nhất thắng", không khoá quá lâu):
//   - đang rảnh: làm ngay
//   - động tác mới quan trọng hơn: ngắt ngay
//   - động tác cũ đã qua phần chính (>= recoverAt): ngắt ngay (bỏ phần hồi lại)
//   - còn lại: để chờ, chỉ giữ lệnh mới nhất
export function decideAction(current, next, recoverAt = 0.6) {
  if (!current) return "start";
  if (next.priority > current.priority) return "start";
  if (current.progress >= recoverAt) return "start";
  return "queue";
}

// ---------- 3. Đo hiệu năng ----------
export function percentile(values, p) {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  const idx = Math.min(sorted.length - 1, Math.max(0, Math.ceil((p / 100) * sorted.length) - 1));
  return sorted[idx];
}

export class PerfMeter {
  constructor(size = 120) {
    this.size = size; // giữ ngần này mẫu gần nhất
    this.samples = {};
  }

  add(name, ms) {
    const list = (this.samples[name] = this.samples[name] || []);
    list.push(ms);
    if (list.length > this.size) list.shift();
  }

  // p50 / p95 / lớn nhất của một loại số đo
  stats(name) {
    const list = this.samples[name] || [];
    return {
      count: list.length,
      p50: percentile(list, 50),
      p95: percentile(list, 95),
      max: list.length ? Math.max(...list) : 0,
    };
  }
}
