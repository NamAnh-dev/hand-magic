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
  // useWorker: chạy MediaPipe ở luồng riêng (mặc định). false = chạy trên luồng chính như cách cũ.
  // delegates: thứ tự cách chạy MediaPipe trong Worker, ví dụ ["CPU", "GPU"]
  constructor(video, { useWorker = true, delegates = ["CPU", "GPU"], sendWidth = 480 } = {}) {
    this.video = video;
    this.mode = "tay";
    this.useWorker = useWorker;
    this.delegates = delegates;
    this.sendWidth = sendWidth;
    this.engine = null; // "worker-GPU", "worker-CPU" hoặc "main-GPU": để hiện trên bảng đo
    this.landmarker = null; // chỉ dùng khi chạy trên luồng chính
    this.worker = null;
    this.busy = false; // đang có một khung chờ Worker xử lý
    this.pending = null; // kết quả Worker vừa trả về, chưa được update() lấy
    this.lastVideoTime = -1;
    this.result = { present: false };
    // 21 điểm × 2 toạ độ = 42 bộ lọc cho mỗi loại. Tham số tính theo toạ độ 0..1 của khung webcam.
    this.visualFilters = Array.from({ length: 42 }, () => new OneEuroFilter({ minCutoff: 1.2, beta: 0.8 }));
    this.gestureFilters = Array.from({ length: 42 }, () => new OneEuroFilter({ minCutoff: 3.0, beta: 2.0 }));
  }

  async start() {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 1280, height: 720, facingMode: "user" },
      audio: false,
    });
    this.video.srcObject = stream;
    await this.video.play();
    this.video.classList.add("on");

    if (this.useWorker) {
      try {
        await this.startWorker();
        return;
      } catch (err) {
        console.warn("Không chạy được Worker, dùng luồng chính:", err);
      }
    }
    await this.startMainThread();
  }

  startWorker() {
    return new Promise((resolve, reject) => {
      const worker = new Worker(new URL("./hand_worker.js", import.meta.url));
      const timer = setTimeout(() => reject(new Error("Worker khởi động quá lâu")), 30000);
      worker.onmessage = (event) => {
        const msg = event.data;
        if (msg.type === "ready") {
          clearTimeout(timer);
          this.worker = worker;
          this.engine = `worker-${msg.delegate}`;
          resolve();
        } else if (msg.type === "error") {
          clearTimeout(timer);
          worker.terminate();
          reject(new Error(msg.message));
        } else if (msg.type === "result") {
          this.busy = false;
          this.pending = msg; // update() sẽ lấy ở khung vẽ kế tiếp
        }
      };
      worker.onerror = (err) => {
        clearTimeout(timer);
        reject(err);
      };
      worker.postMessage({ type: "init", visionUrl: VISION_URL, modelUrl: MODEL_URL, delegates: this.delegates });
    });
  }

  async startMainThread() {
    const { FilesetResolver, HandLandmarker } = await import(`${VISION_URL}/vision_bundle.mjs`);
    const fileset = await FilesetResolver.forVisionTasks(`${VISION_URL}/wasm`);
    this.landmarker = await HandLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: MODEL_URL, delegate: "GPU" },
      runningMode: "VIDEO",
      numHands: 1,
    });
    this.engine = "main-GPU";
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

  // Gửi khung webcam mới cho Worker (mỗi lúc chỉ một khung; khung đến khi Worker đang bận thì bỏ qua).
  sendFrame() {
    if (this.busy || this.video.readyState < 2) return;
    if (this.video.currentTime === this.lastVideoTime) return;
    this.lastVideoTime = this.video.currentTime;
    this.busy = true;
    const time = performance.now();
    // Thu nhỏ ảnh trước khi gửi: MediaPipe cũng tự thu nhỏ (mô hình chỉ nhìn ảnh ~200×200),
    // gửi ảnh nhỏ thì Worker xử lý nhanh hơn. Cỡ ảnh chỉnh được bằng ?anh=320 (mặc định 480 điểm ngang).
    createImageBitmap(this.video, { resizeWidth: this.sendWidth, resizeHeight: Math.round((this.sendWidth * 9) / 16) })
      .then((bitmap) => this.worker.postMessage({ type: "frame", bitmap, time }, [bitmap]))
      .catch(() => (this.busy = false));
  }

  // Lấy kết quả nhận tay mới nhất (từ Worker hoặc chạy ngay trên luồng chính).
  // Trả về {landmarks, time (ms), ms} hoặc null nếu chưa có kết quả mới.
  takeDetection() {
    if (this.worker) {
      this.sendFrame();
      const msg = this.pending;
      this.pending = null;
      return msg;
    }
    if (!this.landmarker || this.video.readyState < 2) return null;
    if (this.video.currentTime === this.lastVideoTime) return null;
    this.lastVideoTime = this.video.currentTime;
    const time = performance.now();
    const out = this.landmarker.detectForVideo(this.video, time);
    const landmarks = out.landmarks && out.landmarks.length > 0 ? out.landmarks[0] : null;
    return { landmarks, time, ms: performance.now() - time };
  }

  update(width, height) {
    const det = this.takeDetection();
    if (!det) return { ...this.result, fresh: false };
    this.lastDetectMs = det.ms;
    const time = det.time / 1000; // lúc chụp khung (giây)

    if (!det.landmarks) {
      this.visualFilters.forEach((f) => f.reset());
      this.gestureFilters.forEach((f) => f.reset());
      this.result = { present: false };
      return { ...this.result, fresh: true };
    }
    const raw = det.landmarks;
    const smoothWith = (filters) =>
      raw.map((p, i) =>
        this.toScreen({ x: filters[i * 2].filter(p.x, time), y: filters[i * 2 + 1].filter(p.y, time) }, width, height),
      );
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
