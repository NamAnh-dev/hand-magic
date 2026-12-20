// Nhân vật ma-nơ-canh của Mixamo: tải mô hình + các động tác, và tô theo 3 kiểu vẻ ngoài.
//
// Mô hình có 2 lưới: "Beta_Surface" (vỏ) và "Beta_Joints" (các khớp cầu). Động tác lấy từ Mixamo
// (file FBX "không kèm da"), dùng chung khung xương "mixamorig..." nên gắn thẳng vào nhân vật được.

import * as THREE from "three";
import { FBXLoader } from "three/addons/loaders/FBXLoader.js";

export const HEIGHT = 2.7; // chiều cao nhân vật trong cảnh

// Tên file động tác (trong web/models/) → có lặp lại không
export const CLIPS = {
  dung: { file: "dung.fbx", loop: true },
  di: { file: "di.fbx", loop: true },
  chay: { file: "chay.fbx", loop: true },
  nhay: { file: "nhay.fbx" },
  lon_sau: { file: "lon_sau.fbx" },
  lon_truoc: { file: "lon_truoc.fbx" },
  xoay: { file: "xoay.fbx" },
  dam: { file: "dam.fbx" },
  vay: { file: "vay.fbx" },
  like: { file: "like.fbx" },
  mua: { file: "nhay_mua.fbx", loop: true },
  treo: { file: "treo.fbx", loop: true },
};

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
      const clip = anim.animations[0];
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
  const bones = {};
  model.traverse((obj) => {
    if (obj.isBone) bones[obj.name.replace("mixamorig", "")] = obj;
  });
  return { model, clips, meshes, bones, scale };
}

// Viền sáng theo góc nhìn (fresnel): mép vật thể sáng lên như có đèn hắt từ sau.
function addRim(material, color, strength, power = 2.5) {
  material.onBeforeCompile = (shader) => {
    shader.uniforms.rimColor = { value: new THREE.Color(color) };
    shader.uniforms.rimStrength = { value: strength };
    shader.fragmentShader = shader.fragmentShader
      .replace("void main() {", "uniform vec3 rimColor;\nuniform float rimStrength;\nvoid main() {")
      .replace(
        "#include <lights_fragment_begin>",
        `#include <lights_fragment_begin>
        float rim = pow(1.0 - saturate(dot(geometryNormal, geometryViewDir)), ${power.toFixed(1)});
        totalEmissiveRadiance += rimColor * rim * rimStrength;`,
      );
  };
  return material;
}

// Kính mặt phát sáng: một dải cong gắn vào xương đầu.
function makeVisor(color) {
  const geo = new THREE.CylinderGeometry(1, 1, 1, 32, 1, true, -0.85, 1.7);
  // Nhân màu lên > 1 để hiệu ứng toả sáng (bloom) chỉ bắt những chỗ phát sáng thật.
  const mat = new THREE.MeshBasicMaterial({
    color: new THREE.Color(color).multiplyScalar(3),
    side: THREE.DoubleSide,
    toneMapped: false,
  });
  const visor = new THREE.Mesh(geo, mat);
  visor.name = "visor";
  return visor;
}

export const STYLES = {
  ngoc_trai: {
    name: "Android ngọc trai",
    shell: () =>
      addRim(
        new THREE.MeshPhysicalMaterial({
          color: 0xf1ede6,
          metalness: 0.05,
          roughness: 0.28,
          clearcoat: 1,
          clearcoatRoughness: 0.08,
          sheen: 0.4,
          sheenColor: new THREE.Color(0xffd9b0),
        }),
        0xffb070,
        0.35,
      ),
    joints: () =>
      addRim(
        new THREE.MeshPhysicalMaterial({ color: 0x0c0c12, metalness: 0.85, roughness: 0.22, clearcoat: 1 }),
        0xff8a30,
        1.4,
        1.8,
      ),
    visor: 0x7fe3ff,
  },
  mecha: {
    name: "Mecha xanh tím",
    shell: () =>
      addRim(
        new THREE.MeshPhysicalMaterial({
          color: 0x5a5fe0,
          metalness: 0.75,
          roughness: 0.3,
          clearcoat: 0.7,
          clearcoatRoughness: 0.15,
        }),
        0x8fb0ff,
        0.5,
      ),
    joints: () =>
      addRim(
        new THREE.MeshPhysicalMaterial({
          color: 0x17181f,
          metalness: 0.9,
          roughness: 0.25,
          emissive: 0xff7a1a,
          emissiveIntensity: 0.18,
        }),
        0xff8a30,
        1.6,
        1.8,
      ),
    visor: 0xff9a3c,
  },
  hologram: {
    name: "Hologram",
    shell: () =>
      addRim(
        new THREE.MeshStandardMaterial({
          color: 0x2a9dff,
          emissive: 0x1a6dff,
          emissiveIntensity: 0.35,
          metalness: 0.2,
          roughness: 0.4,
          transparent: true,
          opacity: 0.42,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
        }),
        0x9fe8ff,
        2.2,
        2.0,
      ),
    joints: () =>
      new THREE.MeshBasicMaterial({
        color: 0x9fe8ff,
        transparent: true,
        opacity: 0.85,
        blending: THREE.AdditiveBlending,
        toneMapped: false,
      }),
    visor: 0xffffff,
  },
};

export function applyStyle(character, key) {
  const style = STYLES[key];
  character.meshes.shell.material = style.shell();
  character.meshes.joints.material = style.joints();

  // Kính mặt: đặt trước mặt, ngang mắt. Đơn vị theo xương đầu (cm trước khi thu nhỏ).
  const head = character.bones.Head;
  const old = head.getObjectByName("visor");
  if (old) head.remove(old);
  const visor = makeVisor(style.visor);
  visor.scale.set(9.6, 2.3, 10.6); // đầu ma-nơ-canh dài về phía trước: mặt ở z ≈ 14,7, hai bên x ≈ 8,7
  visor.position.set(0, 9, 5);
  head.add(visor);
}
