// Internal filter used by rebuild.py. Input is two complete RGBA atlases.
import fs from 'node:fs'
import { endianness } from 'node:os'
const bytes = 1536 * 3536 * 4
const data = fs.readFileSync(0)
if (data.length !== 2 * bytes || endianness() !== 'LE')
  throw Error('Expected two V3 sheets on a little-endian host')
const raw = data.subarray(0, bytes)
const src = data.subarray(bytes)
const dst = Buffer.from(src)
const clamp = (v) => Math.max(0, Math.min(1, v))
const ramp = (v, a, b) => clamp((v - a) / (b - a))

// Only the two airborne poses feed into the final sequence.
function flight(src) {
  const dst = Buffer.from(src)
  const rig = [
    [1, { y: 118, head: -1, foot: 2, hem: 1, half: 1.3, cx: 101 }],
    [2, { y: 108, head: -1, foot: 4, hem: 2, half: 2, cx: 99 }],
  ]
  const pos = (i, x, y) => 4 * ((832 + y) * 1536 + 192 * i + x)
  for (const [i, p] of rig) {
    for (let y = 0; y < 208; y++)
      for (let x = 0; x < 192; x++) {
        const t = y - p.y - p.head,
          u = x - p.cx,
          d = Math.abs(u)
        // Upper and lower assemblies slide as units. Take up the displacement
        // below the pull tab, where only solid fabric and the outer flank meet.
        const span = p.foot - p.head
        let sy = y - p.head - Math.round(span * ramp(t, 15, 43 + span))
        const reach =
          p.hem * ramp(t, 20, 42) * (1 - ramp(t, 50 + span, 58 + span)) * ramp(d, 39, 26)
        sy -= Math.round(reach)
        const side =
          ramp(d, 16 - 5 * ramp(t, 15, 23), 23) *
          ramp(d, 41 - 12 * ramp(t, 41, 53), 33 - 10 * ramp(t, 41, 53))
        const across = ramp(t, -1, 9) * ramp(t, 54 + span, 42 + span)
        const sx = x - Math.round(p.half * across * side) * Math.sign(u)
        const to = pos(i, x, y)
        if (sy < 0 || sy >= 208) {
          if (src[to + 3]) throw Error('edge')
          continue
        }
        const from = pos(i, sx, sy)
        src.copy(dst, to, from, from + 4)
      }
  }
  return dst
}
const poses = flight(src)
const tex = new Uint32Array(poses.buffer, poses.byteOffset, poses.length / 4)
const out = new Uint32Array(dst.buffer, dst.byteOffset, dst.length / 4)
const addr = (r, i, x, y) => (208 * r + y) * 1536 + i * 192 + x
const tile = (r, i) => (x, y) =>
  x < 0 || x >= 192 || y < 0 || y >= 208 ? 0 : tex[addr(r, i, x, y)]
const key = (r, i, fn) => {
  for (let y = 0; y < 208; y++) for (let x = 0; x < 192; x++) out[addr(r, i, x, y)] = fn(x, y)
}
const move = (f, dx, dy) => (x, y) => f(x - dx, y - dy)
const idle = tile(0, 0),
  smile = tile(0, 1)
// Ground contacts share the idle rig. Store the vertical compression in the
// midsection, spreading the fur sideways while keeping both feet planted.
function ground(face, depth, width) {
  return (x, y) => {
    const v = y - depth - 122,
      d = Math.abs(x - 98)
    if (v < 0) return face(x, y - depth)
    const dy = depth - Math.round(depth * ramp(v, 14, 51))
    const side = ramp(d, 16, 23) * ramp(d, 39, 32)
    const spread = Math.round(width * side * ramp(v, -1, 7) * ramp(v, 61, 43))
    return idle(x - Math.sign(x - 98) * spread, y - dy)
  }
}
key(4, 0, ground(idle, 4, 2.45))
key(4, 1, move(tile(4, 2), 0, 3))
const floating = move(tile(4, 1), -1, -1),
  happy = tile(3, 1)
key(4, 2, (x, y) =>
  Math.abs(x - 100) <= 8 && Math.abs(y - 94) <= 5 ? happy(x, y + 5) : floating(x, y),
)
key(4, 3, ground(smile, 1, 0.57))
// Register facial acting relative to the collar. Limit tilt at the head
// joint; the shoulders and the anchored belly keep their own pose.
function act(r, i, dx, dy, deg = 0, upper = 99, lower = 117) {
  const f = tile(r, i),
    rad = (deg * Math.PI) / 180,
    c = Math.cos(rad),
    s = Math.sin(rad)
  return (x, y) => {
    const t = ramp(y, lower, upper),
      u = x - 96 - dx,
      v = y - 108 - dy
    return sample(f, x + t * ((c - 1) * u + s * v - dx), y + t * ((c - 1) * v - s * u - dy))
  }
}
// Texture filtering for fractional rigid head orientations.
function sample(f, x, y) {
  const ix = Math.floor(x),
    iy = Math.floor(y),
    u = x - ix,
    v = y - iy
  const a = f(ix, iy),
    b = f(ix + 1, iy),
    c = f(ix, iy + 1),
    d = f(ix + 1, iy + 1)
  if (a === b && b === c && c === d) return a
  const A = (1 - u) * (1 - v) * (a >>> 24),
    B = u * (1 - v) * (b >>> 24),
    C = (1 - u) * v * (c >>> 24),
    D = u * v * (d >>> 24)
  const sum = A + B + C + D,
    alpha = Math.round(sum)
  if (!alpha) return 0
  const ch = (k) =>
    Math.round(
      (((a >>> k) & 255) * A +
        ((b >>> k) & 255) * B +
        ((c >>> k) & 255) * C +
        ((d >>> k) & 255) * D) /
        sum,
    )
  return ch(0) | (ch(8) << 8) | (ch(16) << 16) | (alpha << 24)
}
// Place the layer boundary in matching fur below the hair and along
// the collar. A continuous path prevents notches in the silhouette.
function rest(head, body, neck) {
  const rows = 38,
    path = [],
    cut = [],
    start = 94
  let last = Array(rows).fill(0)
  function delta(x, y) {
    const a = head(x, y),
      b = body(x, y)
    return (
      Math.abs((a >>> 24) - (b >>> 24)) * 3 +
      Math.abs((a & 255) - (b & 255)) * 0.45 +
      Math.abs(((a >> 8) & 255) - ((b >> 8) & 255)) * 0.35 +
      Math.abs(((a >> 16) & 255) - ((b >> 16) & 255)) * 0.2
    )
  }
  for (let x = 0; x < 192; x++) {
    const near = Math.abs(x - 96),
      guide = neck + ramp(near, 24, 41) * 7
    const col = [],
      back = []
    for (let j = 0; j < rows; j++) {
      const y = j + start
      let min = Infinity
      for (let k = Math.max(0, j - 2); k <= Math.min(rows - 1, j + 2); k++) {
        const s = last[k] + Math.abs(k - j) * 3
        if (s < min) {
          min = s
          back[j] = k
        }
      }
      col.push(min + 0.72 * (y - guide) ** 2 + delta(x, y) + 0.6 * delta(x, y - 1))
    }
    path.push(back)
    last = col
  }
  let j = last.indexOf(Math.min(...last))
  for (let x = 191; x >= 0; x--) {
    cut[x] = j + start
    j = path[x][j]
  }
  return (x, y) => (y < cut[x] ? head(x, y) : body(x, y))
}
// Greet with the rising wing, then ease back into a small smile.
key(3, 0, act(3, 0, 0, 0))
key(3, 1, act(3, 1, 0, 0))
key(3, 2, act(3, 2, 1, 0, 4))
key(3, 3, smile)
// Match eye height either side of the wince.
key(5, 0, act(5, 0, 0, 0))
key(5, 1, act(5, 1, 0, 0))
key(5, 2, act(5, 2, 1, 2))
key(5, 3, act(5, 3, 0, -1))
// Lift, clasp, tilt and lower. Let the head settle as the wings drop.
key(6, 0, act(6, 0, -1, 0))
key(6, 1, act(6, 1, -1, 0, 1))
key(6, 2, act(6, 2, -1, 0, -6))
key(6, 3, rest(act(6, 3, -1, 0, -10, 118, 132), idle, 107))
// Keep the flipper tips intact through the center beat.
const original = new Uint32Array(raw.buffer, raw.byteOffset, raw.length / 4)
const full = (r, i, dx, dy) => (x, y) => original[addr(r, i, x - dx, y - dy)]
key(7, 0, act(7, 0, 1, 0))
key(7, 1, act(7, 1, -1, 0))
const center = full(7, 2, 2, -1),
  work = tile(7, 2),
  side = tile(6, 1)
key(7, 2, (x, y) => {
  if (y >= 159 && x >= 65 && x <= 130) return work(x, y)
  if (y >= 155 && y < 164 && x >= 135) return center(x + Math.min(5, y - 155), y)
  if (y >= 162 && y < 166 && (x > 130 || x < 66)) return side(x, y)
  if (y >= 142 && y < 162 && (x < 91 || x > 117)) return center(x, y)
  return work(x, y)
})
key(7, 3, act(7, 3, -3, 0))
// Lead with the eyes and rock the head gently across a single held wing.
const think = tile(8, 0)
key(8, 0, act(8, 0, 1, 0, 2))
const lean = rest(act(8, 1, 1, -7, 7, 119, 132), think, 106)
const tilt = rest(act(8, 2, -4, -4, -12, 118, 132), think, 106)
key(8, 3, rest(act(8, 3, 1, 0), idle, 106))
// The downward glance keeps the little pout in front of the clasp.
function inspect(head) {
  return (x, y) => {
    if (x > 127 && y >= 116 && y > 116 + 0.18 * (x - 127)) return think(x, y)
    return head(x, y)
  }
}
key(8, 1, inspect(lean))
key(8, 2, inspect(tilt))
// Smooth the bob through the four gait phases. The 4th pose is the
// opposite leg's weight transfer, followed by the first ground contact.
const walks = {
  1: [
    [-3, 0],
    [0, 0],
    [2, 3],
    [0, -1],
  ],
  11: [
    [0, 1],
    [0, 0],
    [1, 3],
    [0, -1],
  ],
  12: [
    [0, 0],
    [0, 1],
    [0, 4],
    [1, -2],
  ],
  13: [
    [2, -1],
    [0, 1],
    [1, 6],
    [-3, 0],
  ],
  15: [
    [-1, -1],
    [1, 2],
    [0, 6],
    [0, -2],
  ],
  16: [
    [-1, -2],
    [2, 5],
    [1, 15],
    [-1, -2],
  ],
}
for (const [name, keys] of Object.entries(walks)) {
  const row = Number(name)
  keys.forEach(([dx, dy], i) => {
    const f = move(tile(row, i), dx, dy)
    key(row, i, f)
    if (row === 1 || row === 13) key(row + 1, i, (x, y) => f(191 - x, y))
  })
}
process.stdout.write(dst)
