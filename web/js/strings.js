// Vẽ dây nối 5 đầu ngón tay với các điểm buộc trên robot, giống video mẫu:
// - mỗi dây là MỘT sợi mảnh, cong mượt, võng nhẹ xuống (không tách sợi, không lắc lư)
// - mỗi đầu ngón nối với 2 điểm trên robot, nên các sợi chụm lại ở đầu ngón
// - chấm trắng phát sáng ở đầu ngón, chấm nhỏ ở điểm buộc trên robot
//
// groups: mảng 5 phần tử (cái → út), mỗi phần tử là danh sách điểm buộc {x, y} trên màn hình.

export function drawStrings(ctx, tips, groups, { tension = 0, alpha = 1, color = { r: 79, g: 230, b: 255 } } = {}) {
  const { r, g, b } = color;
  ctx.save();
  ctx.lineCap = "round";

  for (let f = 0; f < 5; f++) {
    const tip = tips[f];
    if (!tip) continue;
    for (const end of groups[f] || []) {
      const len = Math.hypot(end.x - tip.x, end.y - tip.y);
      // Dây võng như sợi chỉ treo: điểm giữa hạ xuống theo độ dài dây; dây càng căng càng ít võng.
      const sag = Math.min(140, len * 0.22) * (1 - 0.85 * tension);
      const cx = (tip.x + end.x) / 2;
      const cy = (tip.y + end.y) / 2 + sag;

      // Quầng sáng mờ bên dưới
      ctx.strokeStyle = `rgba(${r}, ${g}, ${b}, ${0.16 * alpha})`;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(tip.x, tip.y);
      ctx.quadraticCurveTo(cx, cy, end.x, end.y);
      ctx.stroke();

      // Sợi chính
      ctx.strokeStyle = `rgba(${r}, ${g}, ${b}, ${0.95 * alpha})`;
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.moveTo(tip.x, tip.y);
      ctx.quadraticCurveTo(cx, cy, end.x, end.y);
      ctx.stroke();

      // Chấm nhỏ ở điểm buộc trên robot
      ctx.fillStyle = `rgba(255, 255, 255, ${0.9 * alpha})`;
      ctx.beginPath();
      ctx.arc(end.x, end.y, 2.6, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  // Chấm trắng phát sáng ở đầu ngón
  for (const tip of tips) {
    if (!tip) continue;
    const glow = ctx.createRadialGradient(tip.x, tip.y, 0, tip.x, tip.y, 13);
    glow.addColorStop(0, `rgba(255, 255, 255, ${0.85 * alpha})`);
    glow.addColorStop(0.4, `rgba(${r}, ${g}, ${b}, ${0.3 * alpha})`);
    glow.addColorStop(1, `rgba(${r}, ${g}, ${b}, 0)`);
    ctx.fillStyle = glow;
    ctx.beginPath();
    ctx.arc(tip.x, tip.y, 13, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = `rgba(255, 255, 255, ${alpha})`;
    ctx.beginPath();
    ctx.arc(tip.x, tip.y, 5, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}
