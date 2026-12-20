// Vẽ dây cam nối 5 đầu ngón tay với 5 điểm trên robot.
// Giống video mẫu: mỗi ngón tỏa ra một bó sợi mảnh, cong, võng xuống và phát sáng.

const FIBERS = 6; // số sợi trong một bó

export function drawStrings(ctx, tips, anchors, time, { tension = 0, alpha = 1 } = {}) {
  ctx.save();
  ctx.globalCompositeOperation = "lighter"; // sợi chồng lên nhau thì sáng hơn
  ctx.lineCap = "round";

  for (let f = 0; f < 5; f++) {
    const tip = tips[f];
    const end = anchors[f];
    if (!tip || !end) continue;
    const dx = end.x - tip.x;
    const dy = end.y - tip.y;
    const len = Math.hypot(dx, dy);
    // Pháp tuyến của đoạn thẳng (để tách các sợi ra hai bên)
    const nx = -dy / (len || 1);
    const ny = dx / (len || 1);

    for (let k = 0; k < FIBERS; k++) {
      const side = k / (FIBERS - 1) - 0.5; // -0.5 .. 0.5
      // Mỗi sợi một độ võng khác nhau một chút; dây càng căng càng ít võng.
      const sag = len * (0.26 + 0.07 * Math.sin(k * 2.3 + f)) * (1 - 0.8 * tension);
      const sway = Math.sin(time * 1.4 + k * 0.9 + f * 1.7) * 5;
      const spreadMid = side * len * 0.12;
      const cx = (tip.x + end.x) / 2 + nx * (spreadMid + sway);
      const cy = (tip.y + end.y) / 2 + ny * (spreadMid + sway) + sag;
      // Ở đầu robot các sợi tách nhẹ ra như sợi tua
      const ex = end.x + nx * side * 10;
      const ey = end.y + ny * side * 10;

      // Lớp sáng mờ bên dưới
      ctx.strokeStyle = `rgba(255, 120, 30, ${0.05 * alpha})`;
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.moveTo(tip.x, tip.y);
      ctx.quadraticCurveTo(cx, cy, ex, ey);
      ctx.stroke();

      // Sợi chính mảnh
      ctx.strokeStyle = `rgba(255, ${150 + Math.round(40 * Math.abs(side))}, 60, ${0.42 * alpha})`;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(tip.x, tip.y);
      ctx.quadraticCurveTo(cx, cy, ex, ey);
      ctx.stroke();
    }

    // Điểm buộc trên robot
    ctx.fillStyle = `rgba(255, 160, 70, ${0.9 * alpha})`;
    ctx.beginPath();
    ctx.arc(end.x, end.y, 2.5, 0, Math.PI * 2);
    ctx.fill();
  }

  // Chấm trắng phát sáng ở đầu ngón
  ctx.globalCompositeOperation = "source-over";
  for (const tip of tips) {
    const glow = ctx.createRadialGradient(tip.x, tip.y, 0, tip.x, tip.y, 14);
    glow.addColorStop(0, `rgba(255, 255, 255, ${0.9 * alpha})`);
    glow.addColorStop(0.35, `rgba(255, 220, 180, ${0.35 * alpha})`);
    glow.addColorStop(1, "rgba(255, 160, 80, 0)");
    ctx.fillStyle = glow;
    ctx.beginPath();
    ctx.arc(tip.x, tip.y, 14, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = `rgba(255, 255, 255, ${alpha})`;
    ctx.beginPath();
    ctx.arc(tip.x, tip.y, 4.5, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}
