// Luồng riêng (Web Worker) chạy MediaPipe Hand Landmarker.
//
// Vì sao: trên luồng chính, mỗi lần nhận tay mất ~30 ms (đo bằng web/tools/thu_webcam_gia.py),
// phần vẽ phải đứng chờ nên app chỉ còn ~32 khung/giây. Chạy ở đây thì phần vẽ không bị chặn.
//
// Đây là Worker "kiểu thường" (không phải module): bản .mjs của tasks-vision nạp file WASM bằng
// importScripts nên hay lỗi trong module worker; bản .cjs nạp được bằng importScripts như dưới.
//
// Tin nhắn:
//   nhận  {type: "init", visionUrl, modelUrl, delegates} → gửi {type: "ready", delegate} hoặc {type: "error", message}
//   nhận  {type: "frame", bitmap, time}              → gửi {type: "result", landmarks | null, time, ms}

let landmarker = null;

async function init({ visionUrl, modelUrl, delegates = ["GPU", "CPU"] }) {
  // Giả lập biến "module" để nạp được bản CommonJS của thư viện.
  // CDN gửi file .cjs với kiểu nội dung không phải JavaScript nên importScripts từ chối nạp thẳng:
  // tải về dạng chữ, đóng gói lại thành file JavaScript tạm (Blob) rồi mới nạp.
  self.module = { exports: {} };
  self.exports = self.module.exports;
  const code = await (await fetch(`${visionUrl}/vision_bundle.cjs`)).text();
  const blobUrl = URL.createObjectURL(new Blob([code], { type: "text/javascript" }));
  importScripts(blobUrl);
  URL.revokeObjectURL(blobUrl);
  const { FilesetResolver, HandLandmarker } = self.module.exports;
  const fileset = await FilesetResolver.forVisionTasks(`${visionUrl}/wasm`);

  // Thử lần lượt các cách chạy (card đồ hoạ / CPU), cách nào khởi động được thì dùng
  for (const delegate of delegates) {
    try {
      landmarker = await HandLandmarker.createFromOptions(fileset, {
        baseOptions: { modelAssetPath: modelUrl, delegate },
        runningMode: "VIDEO",
        numHands: 1,
        canvas: delegate === "GPU" ? new OffscreenCanvas(1, 1) : undefined,
      });
      return delegate;
    } catch (err) {
      if (delegate === delegates[delegates.length - 1]) throw err;
    }
  }
  return null;
}

self.onmessage = async (event) => {
  const msg = event.data;
  if (msg.type === "init") {
    try {
      const delegate = await init(msg);
      self.postMessage({ type: "ready", delegate });
    } catch (err) {
      self.postMessage({ type: "error", message: String(err && err.message ? err.message : err) });
    }
    return;
  }
  if (msg.type === "frame") {
    const start = performance.now();
    let landmarks = null;
    try {
      // time: lúc chụp khung trên luồng chính (ms) — luôn tăng, đúng yêu cầu của detectForVideo
      const out = landmarker.detectForVideo(msg.bitmap, msg.time);
      if (out.landmarks && out.landmarks.length > 0) {
        landmarks = out.landmarks[0].map((p) => ({ x: p.x, y: p.y }));
      }
    } finally {
      msg.bitmap.close(); // giải phóng ảnh ngay, tránh đầy bộ nhớ
    }
    self.postMessage({ type: "result", landmarks, time: msg.time, ms: performance.now() - start });
  }
};
