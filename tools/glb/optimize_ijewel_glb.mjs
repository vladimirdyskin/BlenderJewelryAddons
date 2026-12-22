// Оптимизация GLB из iJewel-экспорта для веба (Jeweller3d / WebGI), с сохранением WEBGI-расширений.
//
// Что делает:
//   1. Убирает пустые атрибуты: COLOR_0/COLOR_1 (Blender пишет константный белый) и TEXCOORD_0
//      (в файле нет текстур).
//   2. Weld + dedup мешей: одинаковые камни (Unit Marquise ×17) становятся одним мешем —
//      меньше файл и меньше "cache keys" у диамантового шейдера WebGI.
//   3. Упрощает (meshoptimizer) только меши из списка --simplify с допуском --error
//      (доля размера меша; 0.0002 на кольце ~25 мм ≈ 0.005 мм).
//      Flat-shaded меши не упрощать: швы нормалей не дают схлопывать рёбра.
//   4. Draco (edgebreaker, позиции 14 бит, нормали 10 бит — как у экспортёра Blender).
//   5. Возвращает WEBGI_* расширения узлов (по extras.gltfUUID), материалов и сцены —
//      glTF-Transform их не знает и иначе выбрасывает.
//
// Установка (один раз): cd tools/glb && npm i   (node_modules в git не идёт)
// Запуск:
//   node tools/glb/optimize_ijewel_glb.mjs in.glb out.glb --simplify "Plane.001,Cube" --error 0.0002
import fs from 'fs';
import { NodeIO, PropertyType } from '@gltf-transform/core';
import { KHRONOS_EXTENSIONS, KHRDracoMeshCompression } from '@gltf-transform/extensions';
import { weld, dedup, prune, simplifyPrimitive } from '@gltf-transform/functions';
import { MeshoptSimplifier } from 'meshoptimizer';
import draco3d from 'draco3dgltf';

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const [inp, out] = args;
const SIMPLIFY = new Set(opt('--simplify', '').split(',').map(s => s.trim()).filter(Boolean));
const ERR = parseFloat(opt('--error', '0.0002'));

const io = new NodeIO().registerExtensions(KHRONOS_EXTENSIONS).registerDependencies({
  'draco3d.decoder': await draco3d.createDecoderModule(),
  'draco3d.encoder': await draco3d.createEncoderModule(),
});
// исходный JSON — источник WEBGI-расширений
const raw = fs.readFileSync(inp);
const J = JSON.parse(raw.subarray(20, 20 + raw.readUInt32LE(12)).toString());
const doc = await io.read(inp);
const root = doc.getRoot();

for (const m of root.listMeshes()) for (const p of m.listPrimitives())
  for (const s of ['COLOR_0', 'COLOR_1', 'TEXCOORD_0']) if (p.getAttribute(s)) p.setAttribute(s, null);
await doc.transform(weld());

if (SIMPLIFY.size && ERR > 0) {
  await MeshoptSimplifier.ready;
  for (const m of root.listMeshes()) if (SIMPLIFY.has(m.getName())) for (const p of m.listPrimitives())
    simplifyPrimitive(p, { simplifier: MeshoptSimplifier, ratio: 0, error: ERR, lockBorder: true });
}
// материалы не дедуплицировать: различия у них в WEBGI-расширениях, которых glTF-Transform не видит
await doc.transform(
  dedup({ propertyTypes: [PropertyType.MESH, PropertyType.ACCESSOR] }),
  prune({ propertyTypes: [PropertyType.ACCESSOR, PropertyType.MESH] }));

doc.createExtension(KHRDracoMeshCompression).setRequired(true).setEncoderOptions({
  method: KHRDracoMeshCompression.EncoderMethod.EDGEBREAKER,
  quantizePosition: 14, quantizeNormal: 10, quantizeTexcoord: 12, quantizeColor: 8, quantizeGeneric: 12,
  encodeSpeed: 5, decodeSpeed: 5 });

for (const m of root.listMeshes()) {
  let t = 0; for (const p of m.listPrimitives()) t += p.getIndices().getCount() / 3;
  if (t > 10000) console.log('mesh', m.getName(), 'tris', t);
}

const { json, resources } = await io.writeJSON(doc, { format: 1 });
const byUUID = new Map(J.nodes.map(n => [n.extras?.gltfUUID, n]));
for (const n of json.nodes) {
  const o = byUUID.get(n.extras?.gltfUUID);
  if (o?.extensions) n.extensions = { ...o.extensions, ...(n.extensions || {}) };
}
if (json.materials.length !== J.materials.length) throw new Error('material count changed');
json.materials.forEach((m, i) => {
  const o = J.materials[i];
  m.extensions = { ...(o.extensions || {}), ...(m.extensions || {}) };
  if (o.extras) m.extras = o.extras;
});
J.scenes.forEach((s, i) => {
  if (s.extensions) json.scenes[i].extensions = s.extensions;
  if (s.extras) json.scenes[i].extras = s.extras;
});
if (J.extensions) json.extensions = { ...J.extensions, ...(json.extensions || {}) };
json.extensionsUsed = [...new Set([...(json.extensionsUsed || []), ...J.extensionsUsed])];
json.asset = J.asset;

// сборка GLB вручную (один буфер)
const bin = Buffer.from(Object.values(resources)[0]);
json.buffers = [{ byteLength: bin.length }];
const pad = (b, c) => Buffer.concat([b, Buffer.alloc((4 - b.length % 4) % 4, c)]);
const jb = pad(Buffer.from(JSON.stringify(json)), 0x20), bb = pad(bin, 0);
const head = Buffer.alloc(20);
head.writeUInt32LE(0x46546C67, 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(20 + jb.length + 8 + bb.length, 8);
head.writeUInt32LE(jb.length, 12); head.writeUInt32LE(0x4E4F534A, 16);
const binHead = Buffer.alloc(8); binHead.writeUInt32LE(bb.length, 0); binHead.writeUInt32LE(0x004E4942, 4);
fs.writeFileSync(out, Buffer.concat([head, jb, binHead, bb]));
console.log('written', out, fs.statSync(out).size, 'bytes (was', raw.length + ')');
