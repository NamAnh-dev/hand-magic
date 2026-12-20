// Đầu vào bàn tay: webcam + MediaPipe Hand Landmarker (chạy ngay trên trình duyệt),
// hoặc chuột giả làm bàn tay khi không có webcam.
//
// Kết quả mỗi khung hình (toạ độ điểm ảnh trên màn hình):
//   { present, points[21], tips[5], gesture: {points, palm, size, shape}, sampleTime, fresh }
// Hai bộ lọc riêng (theo góp ý của ChatGPT):
//   - points / tips: lọc mượt để vẽ dây (ít rung)
//   - gesture: lọc nhạy để nhận cử chỉ (ít trễ)
// sampleTime: lúc chụp khung (giây, theo performance.now); fresh: khung này có mẫu tay mới không.

import { FINGER_TIPS, palmCenter, palmSize, handShape, OneEuroFilter } from "./gestures.js";

const VISION_URL = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14";
const MODEL_URL =
  "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task";

export class WebcamHand {
  constructor(video) {
    this.video = video;
    this.mode = "tay";
    this.landmarker = null;
    this.lastVideoTime = -1;
    this.result = { present: false };
    // 21 điểm × 2 toạ độ = 42 bộ lọc cho mỗi loại. Tham số tính theo toạ độ 0..1 của khung webcam.
    this.visualFilters = Array.from({ length: 42 }, () => new OneEuroFilter({ minCutoff: 1.2, beta: 0.8 }));
    this.gestureFilters = Array.from({ length: 42 }, () => new OneEuroFilter({ minCutoff: 3.0, beta: 2.0 }));
    this.detectMs = []; // thời gian mỗi lần nhận tay (để đo hiệu năng)
  }

  async start() {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 1280, height: 720, facingMode: "user" },
      audio: false,
    });
    this.video.srcObject = stream;
    await this.video.play();
    this.video.classList.add("on");

    const { FilesetResolver, HandLandmarker } = await import(`${VISION_URL}/vision_bundle.mjs`);
    const fileset = await FilesetResolver.forVisionTasks(`${VISION_URL}/wasm`);
    this.landmarker = await HandLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: MODEL_URL, delegate: "GPU" },
      runningMode: "VIDEO",
      numHands: 1,
    });
  }

  // Đổi toạ độ 0..1 của khung webcam sang điểm ảnh màn hình (video phủ kín màn hình, lật gương).
  toScreen(p, width, height) {
    const vw = this.video.videoWidth || 1280;
    const vh = this.video.videoHeight || 720;
    const scale = Math.max(width / vw, height / vh);
    const dw = vw * scale;
    const dh = vh * scale;
    return {
      x: (width - dw) / 2 + (1 - p.x) * dw,
      y: (height - dh) / 2 + p.y * dh,
    };
  }

  update(width, height) {
    if (!this.landmarker || this.video.readyState < 2) return { ...this.result, fresh: false };
    if (this.video.currentTime === this.lastVideoTime) return { ...this.result, fresh: false };
    this.lastVideoTime = this.video.currentTime;

    const now = performance.now();
    const out = this.landmarker.detectForVideo(this.video, now);
    this.lastDetectMs = performance.now() - now;
    const time = now / 1000;

    if (!out.landmarks || out.landmarks.length === 0) {
      this.visualFilters.forEach((f) => f.reset());
      this.gestureFilters.forEach((f) => f.reset());
      this.result = { present: false };
      return { ...this.result, fresh: true };
    }
    const raw = out.landmarks[0];
    const smoothWith = (filters) =>
      raw.map((p, i) => this.toScreen({ x: filters[i * 2].filter(p.x, time), y: filters[i * 2 + 1].filter(p.y, time) }, width, height));
    this.result = describe(smoothWith(this.visualFilters), smoothWith(this.gestureFilters), time);
    return { ...this.result, fresh: true };
  }
}

// Chuột giả làm bàn tay: lòng bàn tay theo con trỏ, 5 ngón xoè hình quạt, giữ chuột trái = nắm tay.
export class MouseHand {
  constructor(target) {
    this.mode = "chuot";
    this.pos = null;
    this.down = false;
    this.curl = 0;
    target.addEventListener("pointermove", (e) => (this.pos = { x: e.clientX, y: e.clientY }));
    target.addEventListener("pointerdown", () => (this.down = true));
    window.addEventListener("pointerup", () => (this.down = false));
    target.addEventListener("pointerleave", () => (this.pos = null));
  }

  async start() {}

  // now: đồng hồ chung (giây) do main.js đưa vào
  update(width, height, now) {
    const time = now;
    if (!this.pos) return { present: false, fresh: true };
    this.curl += ((this.down ? 1 : 0) - this.curl) * 0.25;
    const { x, y } = this.pos;
    const s = 70; // cỡ bàn tay giả (điểm ảnh)
    const points = new Array(21).fill(null).map(() => ({ x, y }));
    points[0] = { x, y: y + s };
    const angles = [-62, -22, -4, 14, 34]; // độ, tính từ phương thẳng đứng
    const lengths = [0.95, 1.35, 1.45, 1.35, 1.1];
    for (let f = 0; f < 5; f++) {
      const wiggle = Math.sin(time * 1.6 + f * 1.3) * 3; // ngón tay hơi động đậy cho có sức sống
      const a = ((angles[f] + wiggle) * Math.PI) / 180;
      const len = s * lengths[f] * (1 - 0.65 * this.curl);
      const base = { x: x + Math.sin(a) * s * 0.35, y: y - Math.cos(a) * s * 0.1 };
      if (f > 0) points[f * 4 + 1] = base;
      for (let k = 2; k <= 4; k++) {
        const r = (len * (k - 1)) / 3;
        const p = { x: base.x + Math.sin(a) * r, y: base.y - Math.cos(a) * r };
        points[f === 0 ? k : f * 4 + k] = p;
      }
    }
    // Chuột không có "hình dạng tay" thật: giữ chuột trái là nắm, còn lại là xoè.
    const result = describe(points, points, time);
    result.gesture.shape = this.down ? "nam" : "xoe";
    result.fresh = true;
    return result;
  }
}

function describe(points, gesturePoints, sampleTime) {
  return {
    present: true,
    points,
    tips: FINGER_TIPS.map((i) => points[i]),
    sampleTime,
    gesture: {
      points: gesturePoints,
      palm: palmCenter(gesturePoints),
      size: palmSize(gesturePoints),
      shape: handShape(gesturePoints),
    },
  };
}
