// Nhân vật ma-nơ-canh của Mixamo: tải mô hình + các động tác, và tô theo 3 kiểu vẻ ngoài.
//
// Mô hình có 2 lưới: "Beta_Surface" (vỏ) và "Beta_Joints" (các khớp cầu). Động tác lấy từ Mixamo
// (file FBX "không kèm da"), dùng chung khung xương "mixamorig..." nên gắn thẳng vào nhân vật được.

import * as THREE from "three";
import { FBXLoader } from "three/addons/loaders/FBXLoader.js";

export const HEIGHT = 2.7; // chiều cao nhân vật trong cảnh

// Tên file động tác (trong web/models/), có lặp lại không, và đoạn giữ lại (giây) nếu cần cắt.
// Đoạn cắt chọn theo số đo độ cao hông + độ cử động của từng clip (xem NGHIEN_CUU..._2026-12-20.md mục 11):
// bỏ phần đứng chờ ở đầu và phần hồi lại dài ở cuối, chỉ giữ chuẩn bị ngắn → diễn chính → tiếp đất.
export const CLIPS = {
  dung: { file: "dung.fbx", loop: true },
  di: { file: "di.fbx", loop: true },
  chay: { file: "chay.fbx", loop: true },
  nhay: { file: "nhay.fbx", trim: [0.25, 1.65] }, // nhún 0,2–0,5 · bay 0,6–1,2 · tiếp đất 1,3
  lon_sau: { file: "lon_sau.fbx", trim: [0.15, 1.75] }, // nhún 0,2–0,5 · lộn 0,7–1,2 · tiếp đất 1,3
  lon_truoc: { file: "lon_truoc.fbx", trim: [0.3, 1.67] }, // lấy đà 0,3–0,5 · lộn 0,6–1,3
  xoay: { file: "xoay.fbx", trim: [1.0, 3.0] }, // 1 giây đầu chỉ đứng chuẩn bị; xoay đá 1,2–2,6
  dam: { file: "dam.fbx" },
  vay: { file: "vay.fbx" },
  like: { file: "like.fbx", trim: [0.4, 2.9] },
  mua: { file: "nhay_mua.fbx", loop: true },
  treo: { file: "treo.fbx", loop: true },
};

const CLIP_FPS = 30; // file Mixamo tải về ở 30 khung/giây

// Bỏ phần di chuyển ngang của hông trong clip (giữ độ cao), để code tự lo vị trí robot.
// Nếu không, robot lộn xong sẽ "trôi" sang chỗ khác rồi giật về chỗ cũ.
function keepInPlace(clip) {
  for (const track of clip.tracks) {
    if (!track.name.endsWith("Hips.position")) continue;
    const v = track.values;
    const x0 = v[0];
    const z0 = v[2];
    for (let i = 0; i < v.length; i += 3) {
      v[i] = x0;
      v[i + 2] = z0;
    }
  }
  return clip;
}

export async function loadCharacter(base = "models/") {
  const loader = new FBXLoader();
  const model = await loader.loadAsync(base + "nhan_vat.fbx");

  // Mixamo tính bằng cm: đổi cỡ cho cao đúng HEIGHT, chân chạm sàn.
  const box = new THREE.Box3().setFromObject(model);
  const scale = HEIGHT / (box.max.y - box.min.y);
  model.scale.setScalar(scale);
  model.position.y = -box.min.y * scale;

  const clips = {};
  await Promise.all(
    Object.entries(CLIPS).map(async ([name, info]) => {
      const anim = await loader.loadAsync(base + info.file);
      let clip = anim.animations[0];
      if (info.trim) {
        const [start, end] = info.trim;
        clip = THREE.AnimationUtils.subclip(clip, name, Math.round(start * CLIP_FPS), Math.round(end * CLIP_FPS), CLIP_FPS);
      }
      clip.name = name;
      clips[name] = keepInPlace(clip);
    }),
  );

  const meshes = {};
  model.traverse((obj) => {
    if (obj.isMesh) {
      obj.castShadow = true;
      obj.frustumCulled = false; // lúc lộn, hộp bao gốc không đúng nên đừng để bị cắt mất
      if (obj.name.includes("Joints")) meshes.joints = obj;
      else meshes.shell = obj;
    }
  });
  // Lấy xương từ bộ xương mà lớp vỏ thực sự dùng để biến dạng (file Mixamo có vài xương phụ trùng tên,
  // lấy nhầm xương phụ thì xoay nó không làm robot cử động).
  const bones = {};
  for (const bone of meshes.shell.skeleton.bones) {
    const name = bone.name.replace("mixamorig", "");
    if (!bones[name]) bones[name] = bone;
  }
  // Xương cuối (đỉnh đầu, đầu ngón) không có trong bộ xương biến dạng: lấy từ cây đối tượng
  model.traverse((obj) => {
    const name = obj.name.replace("mixamorig", "");
    if (obj.isBone && !bones[name]) bones[name] = obj;
  });
  return { model, clips, meshes, bones, scale };
}

// Thời gian chung cho các hiệu ứng chạy (nhịp sáng, vạch quét). main.js cập nhật mỗi khung.
export const shaderTime = { value: 0 };

// Trang trí thêm cho vật liệu chuẩn của Three.js (sửa shader lúc biên dịch):
// - rim: viền sáng theo góc nhìn (fresnel), mép vật thể sáng lên như có đèn hắt từ sau
// - seams: đường ghép giáp phát sáng chạy ngang quanh thân, có nhịp sáng chạy dọc người
// - scan: vạch quét chạy lên (cho kiểu hologram)
// Toạ độ dùng để vẽ đường là toạ độ gốc của lưới (cm, chân = 0, đầu ≈ 181), nên đường dính theo người khi cử động.
function decorate(material, { rim = null, seams = null, scan = null } = {}) {
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = shaderTime;
    shader.uniforms.rimColor = { value: new THREE.Color(rim ? rim.color : 0x000000) };
    shader.uniforms.rimStrength = { value: rim ? rim.strength : 0 };
    shader.uniforms.seamColor = { value: new THREE.Color(seams ? seams.color : 0x000000) };
    shader.uniforms.seamStrength = { value: seams ? seams.strength : 0 };
    // Khắc tối chỗ đường ghép (cho vỏ sáng màu, nếu không viền sáng sẽ chìm vào nền trắng)
    shader.uniforms.seamDarken = { value: seams && seams.darken ? seams.darken : 0 };
    shader.uniforms.scanStrength = { value: scan ? scan.strength : 0 };
    shader.uniforms.scanColor = { value: new THREE.Color(scan ? scan.color : 0x000000) };

    shader.vertexShader = shader.vertexShader
      .replace("void main() {", "varying vec3 vBindPos;\nvoid main() {")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvBindPos = position;");

    shader.fragmentShader = shader.fragmentShader
      .replace("#include <color_fragment>", "#include <color_fragment>\ndiffuseColor.rgb *= 1.0 - seamDarken * seamMask();")
      .replace(
        "void main() {",
        `varying vec3 vBindPos;
        uniform float uTime;
        uniform vec3 rimColor; uniform float rimStrength;
        uniform vec3 seamColor; uniform float seamStrength; uniform float seamDarken;
        // Mặt nạ đường ghép: đường ngang cách nhau 11 cm (bỏ phần đầu) + một đường dọc giữa ngực
        float seamMask() {
          float gap = 11.0;
          float dRing = abs(fract(vBindPos.y / gap + 0.5) - 0.5) * gap;
          float ring = (1.0 - smoothstep(0.15, 0.55, dRing)) * (1.0 - step(152.0, vBindPos.y));
          float front = step(0.0, vBindPos.z) * step(95.0, vBindPos.y) * step(vBindPos.y, 150.0);
          float center = front * (1.0 - smoothstep(0.2, 0.6, abs(vBindPos.x)));
          return max(ring, center);
        }
        uniform vec3 scanColor; uniform float scanStrength;
        void main() {`,
      )
      .replace(
        "#include <lights_fragment_begin>",
        `#include <lights_fragment_begin>
        float rim = pow(1.0 - saturate(dot(geometryNormal, geometryViewDir)), 2.2);
        totalEmissiveRadiance += rimColor * rim * rimStrength;

        // Nhịp sáng chạy từ chân lên đầu
        float pulse = 0.45 + 0.55 * pow(0.5 + 0.5 * sin(vBindPos.y * 0.06 - uTime * 2.6), 3.0);
        totalEmissiveRadiance += seamColor * seamMask() * seamStrength * pulse;

        // Vạch quét hologram: sọc mảnh chạy lên + một dải sáng lớn quét qua người
        float lines = 0.5 + 0.5 * sin(vBindPos.y * 2.2 - uTime * 8.0);
        float sweep = exp(-pow(mod(vBindPos.y - uTime * 70.0, 260.0) - 130.0, 2.0) / 60.0);
        totalEmissiveRadiance += scanColor * scanStrength * (0.35 * lines + 1.6 * sweep);`,
      );
  };
  // Mỗi kiểu trang trí là một chương trình shader riêng
  material.customProgramCacheKey = () => JSON.stringify([!!rim, !!seams, !!scan]);
  return material;
}

// Vật liệu phát sáng (kính mặt, lõi ngực): nhân màu lên > 1 để hiệu ứng toả sáng bắt được.
function glowMaterial(color, power = 3) {
  return new THREE.MeshBasicMaterial({
    color: new THREE.Color(color).multiplyScalar(power),
    side: THREE.DoubleSide,
    toneMapped: false,
  });
}

// Kính mặt phát sáng: một dải cong gắn vào xương đầu.
function makeVisor(color) {
  const visor = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, 1, 32, 1, true, -0.85, 1.7), glowMaterial(color));
  visor.name = "visor";
  // Đầu ma-nơ-canh dài về phía trước: mặt ở z ≈ 14,7, hai bên x ≈ 8,7 (đơn vị cm của xương đầu)
  visor.scale.set(9.6, 2.3, 10.6);
  visor.position.set(0, 9, 5);
  return visor;
}

// Lõi ngực: đĩa sáng + vòng ngoài, đặt trước ngực (đo bằng tia chiếu: mặt ngực ở z ≈ 13 của xương Spine2).
function makeCore(color) {
  const core = new THREE.Group();
  core.name = "core";
  const disc = new THREE.Mesh(new THREE.CircleGeometry(2.2, 32), glowMaterial(color, 4));
  const ring = new THREE.Mesh(new THREE.RingGeometry(3.0, 3.6, 40), glowMaterial(color, 2));
  core.add(disc, ring);
  core.position.set(0, 4.5, 12.6);
  core.rotation.x = -0.35; // ngực hơi ngửa lên
  return core;
}

const metal = (color, extra = {}) =>
  new THREE.MeshPhysicalMaterial({ color, metalness: 0.8, roughness: 0.3, clearcoat: 0.8, clearcoatRoughness: 0.12, ...extra });

export const STYLES = {
  trang_xanh: {
    name: "Trắng cyan",
    accent: 0x4fe6ff, // màu dây, HUD, terminal
    shell: () =>
      decorate(
        new THREE.MeshPhysicalMaterial({
          color: 0xf3f2ef,
          metalness: 0.05,
          roughness: 0.3,
          clearcoat: 1,
          clearcoatRoughness: 0.06,
        }),
        { rim: { color: 0x7fe8ff, strength: 0.3 }, seams: { color: 0x10c8ff, strength: 2.2, darken: 0.9 } },
      ),
    joints: () => decorate(metal(0x1a1c22, { roughness: 0.35 }), { rim: { color: 0x3fe0ff, strength: 1.0 } }),
    glow: 0x4fe6ff,
  },
  trang_cam: {
    name: "Trắng cam",
    accent: 0xff9a3c, // màu dây, HUD, terminal
    shell: () =>
      decorate(
        new THREE.MeshPhysicalMaterial({
          color: 0xf3f1ec,
          metalness: 0.05,
          roughness: 0.3,
          clearcoat: 1,
          clearcoatRoughness: 0.06,
        }),
        { rim: { color: 0xffb070, strength: 0.25 }, seams: { color: 0xff8a2a, strength: 2.2 } },
      ),
    joints: () => decorate(metal(0x1c1d22, { roughness: 0.35 }), { rim: { color: 0xff8a30, strength: 0.9 } }),
    glow: 0xff9a3c,
  },
  xanh_dem: {
    name: "Xanh đêm",
    accent: 0x4fe6ff, // màu dây, HUD, terminal
    shell: () =>
      decorate(metal(0x2b2f86, { roughness: 0.28 }), {
        rim: { color: 0x7fa8ff, strength: 0.45 },
        seams: { color: 0x3fe0ff, strength: 2.4 },
      }),
    joints: () => decorate(metal(0x0d0e14, { roughness: 0.2 }), { rim: { color: 0x3fe0ff, strength: 0.9 } }),
    glow: 0x5fe8ff,
  },
  den_cam: {
    name: "Đen nhám cam",
    accent: 0xff9a3c, // màu dây, HUD, terminal
    shell: () =>
      decorate(
        new THREE.MeshPhysicalMaterial({
          color: 0x26272c,
          metalness: 0.55,
          roughness: 0.55,
          clearcoat: 0.3,
          clearcoatRoughness: 0.4,
        }),
        { rim: { color: 0xff9a50, strength: 0.35 }, seams: { color: 0xff7a1a, strength: 3.0 } },
      ),
    joints: () => decorate(metal(0x3a3b42, { roughness: 0.25 }), { rim: { color: 0xff8a30, strength: 0.7 } }),
    glow: 0xff8a2a,
  },
  hologram: {
    name: "Hologram",
    accent: 0x7fe8ff, // màu dây, HUD, terminal
    shell: () =>
      decorate(
        new THREE.MeshStandardMaterial({
          color: 0x1f7fff,
          emissive: 0x0a3dbf,
          emissiveIntensity: 0.3,
          metalness: 0.1,
          roughness: 0.5,
          transparent: true,
          opacity: 0.38,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
        }),
        { rim: { color: 0x9fe8ff, strength: 1.8 }, scan: { color: 0x6fd8ff, strength: 0.6 } },
      ),
    joints: () =>
      new THREE.MeshBasicMaterial({
        color: 0x6fd8ff,
        transparent: true,
        opacity: 0.55,
        blending: THREE.AdditiveBlending,
        toneMapped: false,
      }),
    glow: 0xbff4ff,
  },
};

export const DEFAULT_STYLE = "trang_xanh";

export function applyStyle(character, key) {
  const style = STYLES[key] || STYLES[DEFAULT_STYLE];
  character.meshes.shell.material = style.shell();
  character.meshes.joints.material = style.joints();

  // Kính mặt và lõi ngực: gỡ cái cũ, gắn cái mới theo màu của kiểu
  const head = character.bones.Head;
  const chest = character.bones.Spine2;
  for (const [bone, name] of [
    [head, "visor"],
    [chest, "core"],
  ]) {
    const old = bone.getObjectByName(name);
    if (old) bone.remove(old);
  }
  head.add(makeVisor(style.glow));
  chest.add(makeCore(style.glow));
}
