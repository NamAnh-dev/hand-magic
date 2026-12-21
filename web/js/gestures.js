// Đọc cử chỉ từ 21 điểm bàn tay của MediaPipe.
// File này chỉ có hàm tính toán thuần (không vẽ, không webcam) nên test được bằng Node.
//
// Toạ độ điểm: {x, y} trong khoảng 0..1 (x sang phải, y xuống dưới), đã lật gương như người dùng nhìn thấy.
// Số thứ tự điểm theo MediaPipe: 0 = cổ tay, 4 = đầu ngón cái, 8 = đầu ngón trỏ, 12 = ngón giữa,
// 16 = ngón áp út, 20 = ngón út; 5, 9, 13, 17 = khớp gốc của 4 ngón.

export const FINGER_TIPS = [4, 8, 12, 16, 20];
const FINGER_PIPS = [3, 6, 10, 14, 18]; // khớp giữa của từng ngón

function distance(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

// Tâm lòng bàn tay: trung bình cổ tay và 4 khớp gốc ngón.
export function palmCenter(points) {
  const ids = [0, 5, 9, 13, 17];
  let x = 0;
  let y = 0;
  for (const i of ids) {
    x += points[i].x;
    y += points[i].y;
  }
  return { x: x / ids.length, y: y / ids.length };
}

// Cỡ bàn tay: từ cổ tay tới khớp gốc ngón giữa. Dùng để chia, cho cử chỉ không phụ thuộc tay xa hay gần camera.
export function palmSize(points) {
  return distance(points[0], points[9]);
}

// Ngón nào đang duỗi? Trả về mảng 5 giá trị true/false (cái, trỏ, giữa, áp út, út).
export function extendedFingers(points) {
  const wrist = points[0];
  const result = [];
  for (let f = 0; f < 5; f++) {
    const tip = points[FINGER_TIPS[f]];
    const pip = points[FINGER_PIPS[f]];
    if (f === 0) {
      // Ngón cái duỗi khi đầu ngón ra xa khớp gốc ngón út hơn khớp của chính nó.
      const pinkyBase = points[17];
      result.push(distance(tip, pinkyBase) > distance(pip, pinkyBase) * 1.15);
    } else {
      // Ngón khác duỗi khi đầu ngón xa cổ tay hơn khớp giữa một chút.
      result.push(distance(tip, wrist) > distance(pip, wrist) * 1.1);
    }
  }
  return result;
}

// Mỗi ngón gập bao nhiêu: 0 = duỗi thẳng, 1 = gập hẳn. Thứ tự: cái, trỏ, giữa, áp út, út.
// Dùng để "giật dây" liên tục: ngón nào gập thì sợi dây của ngón đó kéo chi tương ứng của robot lên.
//   - 4 ngón dài: so khoảng cách đầu ngón → cổ tay với khớp gốc ngón → cổ tay
//     (duỗi: khoảng 1,9 lần; gập: khoảng 1,0 lần)
//   - ngón cái: khoảng cách đầu ngón cái → khớp gốc ngón trỏ, chia cỡ bàn tay (duỗi ~0,9, gập ~0,3)
export function fingerCurls(points) {
  const wrist = points[0];
  const size = palmSize(points);
  const clamp01 = (v) => Math.max(0, Math.min(1, v));
  const curls = [clamp01((0.85 - distance(points[4], points[5]) / size) / 0.5)];
  const bases = [5, 9, 13, 17];
  for (let f = 1; f < 5; f++) {
    const ratio = distance(points[FINGER_TIPS[f]], wrist) / distance(points[bases[f - 1]], wrist);
    curls.push(clamp01((1.8 - ratio) / 0.75));
  }
  return curls;
}

// Đặt tên cho hình dạng bàn tay.
//   "chum"  : chụm ngón cái và ngón trỏ (đấm)
//   "nam"   : nắm tay (gồng, bị dây nhấc lên)
//   "like"  : giơ ngón cái
//   "hai"   : giơ 2 ngón trỏ + giữa (chữ V)
//   "mot"   : chỉ giơ ngón trỏ
//   "xoe"   : xoè tay (mặc định)
export function handShape(points) {
  const size = palmSize(points);
  const pinchGap = distance(points[4], points[8]) / size;
  const [thumb, index, middle, ring, pinky] = extendedFingers(points);
  const others = [index, middle, ring, pinky].filter(Boolean).length;

  if (pinchGap < 0.3 && (middle || ring || pinky)) return "chum";
  if (others === 0 && thumb && points[4].y < points[5].y - size * 0.3) return "like";
  if (others === 0) return "nam";
  if (index && middle && !ring && !pinky) return "hai";
  if (index && !middle && !ring && !pinky) return "mot";
  return "xoe";
}

// Bàn tay nghiêng bao nhiêu độ so với phương thẳng đứng (cổ tay → khớp gốc ngón giữa).
// Dương = nghiêng sang phải màn hình, âm = sang trái.
export function handTilt(points) {
  const dx = points[9].x - points[0].x;
  const dy = points[0].y - points[9].y; // y màn hình hướng xuống nên đảo dấu
  return (Math.atan2(dx, dy) * 180) / Math.PI;
}

// Lấy mốc "tay thẳng" riêng cho từng người.
// Bàn tay giơ tự nhiên thường hơi nghiêng (tay phải hay ngả vào giữa), nếu so với phương thẳng đứng tuyệt đối
// thì robot cứ tự đi về một phía. Nên: lúc tay mới xuất hiện, lấy trung vị của vài mẫu đầu làm mốc;
// sau đó khi tay gần mốc (chưa phải đang cố nghiêng để đi) thì mốc trôi chậm theo tay để tự chỉnh lại.
export class TiltCalibrator {
  constructor({ samples = 12, nearBand = 10, adaptRate = 0.03 } = {}) {
    this.samples = samples; // số mẫu đầu để lấy mốc (~0,4 giây ở 30 mẫu/giây)
    this.nearBand = nearBand; // lệch ít hơn ngần này độ thì coi là "đang để thẳng"
    this.adaptRate = adaptRate; // mỗi mẫu, mốc tiến về tay ngần này phần (chỉ khi đang để thẳng)
    this.reset();
  }

  reset() {
    this.collected = [];
    this.baseline = null;
  }

  // Nhận độ nghiêng tuyệt đối (độ), trả về độ nghiêng so với mốc. Lúc đang lấy mốc thì trả 0.
  add(tilt) {
    if (this.baseline === null) {
      this.collected.push(tilt);
      if (this.collected.length < this.samples) return 0;
      const sorted = [...this.collected].sort((a, b) => a - b);
      this.baseline = sorted[Math.floor(sorted.length / 2)];
    }
    const relative = tilt - this.baseline;
    if (Math.abs(relative) < this.nearBand) this.baseline += relative * this.adaptRate;
    return relative;
  }
}

// Phát hiện "hất tay lên": tâm bàn tay đi lên nhanh.
// Giữ lịch sử vài khung hình gần nhất; tốc độ tính theo số cỡ bàn tay mỗi giây.
export class FlickDetector {
  constructor({ speed = 3.0, window = 0.15, cooldown = 0.45, rearm = 0.5 } = {}) {
    this.speed = speed; // cần đi lên nhanh hơn ngần này cỡ bàn tay / giây
    this.window = window; // so với vị trí cách đây ngần này giây
    this.cooldown = cooldown; // sau một lần hất, chờ ngần này giây mới nhận lần tiếp
    // Trễ kích hoạt (hysteresis): sau một lần hất, tay phải chậm lại dưới speed × rearm thì mới nhận lần sau.
    // Nhờ vậy một cú hất dài không bị đếm thành hai lần.
    this.rearm = rearm;
    this.armed = true;
    this.history = [];
    this.lastFlick = -Infinity;
  }

  // Trả về true đúng một lần khi vừa hất tay lên.
  update(time, palmY, size) {
    this.history.push({ time, y: palmY });
    while (this.history.length > 0 && time - this.history[0].time > this.window) {
      this.history.shift();
    }
    if (this.history.length < 2) return false;
    const oldest = this.history[0];
    const dt = time - oldest.time;
    if (dt < this.window * 0.5) return false;
    const upSpeed = (oldest.y - palmY) / size / dt; // y giảm = đi lên

    if (!this.armed) {
      if (upSpeed < this.speed * this.rearm) this.armed = true;
      return false;
    }
    if (time - this.lastFlick < this.cooldown) return false;
    if (upSpeed > this.speed) {
      this.lastFlick = time;
      this.armed = false;
      return true;
    }
    return false;
  }

  reset() {
    this.history = [];
    this.armed = true;
  }
}

// Bộ lọc One Euro: làm mượt điểm bàn tay mà ít bị trễ.
// Tay đứng yên thì lọc mạnh (hết rung), tay di chuyển nhanh thì lọc nhẹ (bám kịp).
// Tham khảo: Casiez và cộng sự, "1€ Filter", CHI 2012.
export class OneEuroFilter {
  constructor({ minCutoff = 1.2, beta = 8.0, dCutoff = 1.0 } = {}) {
    this.minCutoff = minCutoff;
    this.beta = beta;
    this.dCutoff = dCutoff;
    this.prevValue = null;
    this.prevDeriv = 0;
    this.prevTime = null;
  }

  static alpha(cutoff, dt) {
    const tau = 1 / (2 * Math.PI * cutoff);
    return 1 / (1 + tau / dt);
  }

  filter(value, time) {
    if (this.prevValue === null) {
      this.prevValue = value;
      this.prevTime = time;
      return value;
    }
    const dt = Math.max(time - this.prevTime, 1e-3);
    const deriv = (value - this.prevValue) / dt;
    const aD = OneEuroFilter.alpha(this.dCutoff, dt);
    const smoothDeriv = aD * deriv + (1 - aD) * this.prevDeriv;
    const cutoff = this.minCutoff + this.beta * Math.abs(smoothDeriv);
    const a = OneEuroFilter.alpha(cutoff, dt);
    const smooth = a * value + (1 - a) * this.prevValue;
    this.prevValue = smooth;
    this.prevDeriv = smoothDeriv;
    this.prevTime = time;
    return smooth;
  }

  reset() {
    this.prevValue = null;
    this.prevDeriv = 0;
    this.prevTime = null;
  }
}

// Từ trạng thái bàn tay ra lệnh cho robot.
//   move: -1..1, đi sang trái / phải (webcam: theo độ nghiêng tay; chuột: theo khoảng cách tới robot)
//   action: tên động tác một lần ("nhay", "lon", "xoay", "dam", "like") hoặc null
//   lift: true khi đang nắm tay (robot bị dây nhấc lên)
// Quy tắc dễ nhớ: hất tay lên để bật nhảy, số ngón quyết định kiểu nhảy
// (xoè = nhảy, chữ V = lộn, một ngón = xoay).
// likeHeld: dáng "like" đã giữ đủ lâu (main.js đếm), tránh nhận nhầm khi tay chỉ lướt qua dáng giơ ngón cái.
export function commandFromHand({ shape, flick, tilt = null, palmX = 0.5, robotX = 0.5, lastShape, likeHeld = false }) {
  let move = 0;
  if (tilt !== null) {
    // Webcam: nghiêng tay để đi, nghiêng nhiều thì chạy. Tay để đâu cũng được (bên cạnh robot như video).
    const deadZone = 16; // độ (so với mốc tay thẳng của người chơi): nghiêng ít thì robot vẫn đứng yên
    const full = 42; // nghiêng tới ngần này độ thì chạy hết tốc độ
    if (Math.abs(tilt) > deadZone) {
      move = Math.sign(tilt) * Math.min(1, (Math.abs(tilt) - deadZone) / (full - deadZone));
    }
  } else {
    // Chuột: robot đi về phía con trỏ khi con trỏ ra xa khỏi robot.
    const offset = palmX - robotX;
    const deadZone = 0.12;
    if (Math.abs(offset) > deadZone) {
      move = Math.max(-1, Math.min(1, (offset - Math.sign(offset) * deadZone) / 0.3));
    }
  }

  let action = null;
  if (flick && shape !== "nam") {
    if (shape === "hai") action = "lon";
    else if (shape === "mot") action = "xoay";
    else action = "nhay";
  } else if (shape === "chum" && lastShape !== "chum") {
    action = "dam";
  } else if (shape === "like" && likeHeld) {
    action = "like";
  }

  const lift = shape === "nam";
  // Đang gồng hoặc đấm thì đứng yên tại chỗ cho dễ nhìn.
  if (lift || shape === "chum") move = 0;
  return { move, action, lift };
}
