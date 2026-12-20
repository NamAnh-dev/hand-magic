// HUD: thẻ AGENT trên đầu robot, khung ngắm, terminal "agent --watch" và hiệu ứng glitch.

// Trạng thái robot → chữ trên thẻ và trong terminal (tiếng Anh cho hợp phong cách terminal).
const STATUS = {
  dung: { card: "IDLE", term: "idle", note: "[awaiting instruction]" },
  di: { card: "WALKING", term: "walking", note: "[moving to target]" },
  chay: { card: "RUNNING IMPLEMENTATION", term: "running", note: "[executing plan]" },
  nhay: { card: "JUMPING", term: "jumping", note: "[clearing obstacle]" },
  lon: { card: "FLIPPING THE STACK", term: "flipping", note: "[refactoring]" },
  xoay: { card: "SPINNING UP NEW IDEA", term: "spinning", note: "[generating]" },
  dam: { card: "PUNCHING BUGS", term: "debugging", note: "[hit]" },
  gong: { card: "HEAVY LIFTING", term: "lifting", note: "[crunching the task]" },
  like: { card: "SHIPPED", term: "shipped", note: "[all tests green]" },
  vay: { card: "SAYING HI", term: "greeting", note: "[human detected]" },
  mua: { card: "CELEBRATING", term: "celebrating", note: "[merged to main]" },
};

// Dòng log khi bắt đầu từng động tác
const START_LOG = {
  nhay: "running jump_solver",
  lon: "running flip_planner --full-rotation",
  xoay: "running spin_up(idea_queue)",
  dam: "running bug_puncher",
  like: "running ship --to main",
  vay: "running hello_human",
  mua: "running celebrate.py",
  gong: "lifting: string tension 4/5 -> body",
};

// Log lặt vặt khi rảnh, liên quan tới việc AI học từ bàn tay
const IDLE_LOG = [
  "running gesture_compiler ... ok",
  "IDEA 7: robots that learn from hands",
  "lifting: train epoch 12/40 (512 batches)",
  "dagger: round 2, relabel 48 states",
  "running string_solver",
  "IDEA 9: puppets that dream when idle",
  "lifting: compact replay buffer (1.9G)",
  "running world_indexer",
  "eval: 100 unseen levels ... 97%",
];

export class Hud {
  constructor() {
    this.card = document.getElementById("agent-card");
    this.cardStatus = document.getElementById("agent-status");
    this.frame = document.getElementById("robot-frame");
    this.line = document.getElementById("card-line-path");
    this.track = document.getElementById("term-track");
    this.status = document.getElementById("term-status");
    this.log = document.getElementById("term-log");
    this.scene = document.getElementById("scene");
    this.bars = document.getElementById("glitch-bars");
    this.lineNo = 0;
    this.lastState = null;
    this.nextIdleLog = 2;
    this.startTimes = {};
  }

  write(text, cls = "") {
    this.lineNo += 1;
    const row = document.createElement("div");
    row.className = `new ${cls}`;
    row.innerHTML = `<span class="num">${this.lineNo}</span>${text}`;
    this.log.appendChild(row);
    while (this.log.children.length > 16) this.log.removeChild(this.log.firstChild);
  }

  setTracking(present, mode) {
    if (present) {
      this.track.textContent = mode === "chuot" ? "[ok] mouse tracked · agent C03HJV75" : "[ok] hand tracked · agent C03HJV75";
      this.track.className = "ok";
    } else {
      this.track.textContent = mode === "chuot" ? "[..] mouse lost" : "[!!] hand lost";
      this.track.className = "";
    }
  }

  onMoveStart(name) {
    this.startTimes[name] = performance.now();
    this.write(START_LOG[name] || `running ${name}`);
  }

  onMoveEnd(name) {
    const ms = performance.now() - (this.startTimes[name] || performance.now());
    this.write(`done - ${name} in ${(ms / 1000).toFixed(2)}s`, "done");
  }

  // Glitch ngắn: robot tách màu và rung, vài dải nhiễu chạy qua.
  glitch(ms = 280) {
    this.scene.classList.add("glitch");
    this.bars.classList.add("on");
    clearTimeout(this.glitchTimer);
    this.glitchTimer = setTimeout(() => {
      this.scene.classList.remove("glitch");
      this.bars.classList.remove("on");
    }, ms);
  }

  update(dt, state, layout) {
    // Đổi trạng thái
    if (state !== this.lastState) {
      const s = STATUS[state] || STATUS.dung;
      this.cardStatus.textContent = s.card;
      this.status.innerHTML = `<span class="badge">status: ${s.term}</span> <span class="note">${s.note}</span>`;
      const busy = state !== "dung";
      this.status.classList.toggle("busy", busy);
      this.card.classList.toggle("busy", busy);
      this.lastState = state;
    }

    // Log lặt vặt khi đứng chờ
    this.nextIdleLog -= dt;
    if (this.nextIdleLog <= 0) {
      this.write(IDLE_LOG[Math.floor(Math.random() * IDLE_LOG.length)]);
      this.nextIdleLog = 2.2 + Math.random() * 2.5;
    }

    // Khung ngắm bám theo robot, thẻ AGENT lơ lửng phía trên đầu
    if (layout) {
      const { left, top, right, bottom, headX, headY } = layout;
      const pad = 18;
      Object.assign(this.frame.style, {
        left: `${left - pad}px`,
        top: `${top - pad}px`,
        width: `${right - left + pad * 2}px`,
        height: `${bottom - top + pad * 2}px`,
      });
      const cardX = (left + right) / 2;
      const cardY = Math.max(52, top - pad - 34); // không để thẻ trôi ra khỏi màn hình khi robot bay cao
      this.card.style.left = `${cardX}px`;
      this.card.style.top = `${cardY}px`;
      this.line.setAttribute("x1", cardX);
      this.line.setAttribute("y1", cardY);
      this.line.setAttribute("x2", headX);
      this.line.setAttribute("y2", headY);
    }
  }
}
