// 用本機已安裝的開源字型（皆為 SIL OFL 1.1）切出各版本需要的字，封裝成 WOFF2。
// 用法：node fonts.mjs chars.json 輸出資料夾
//   chars.json：{ "字型代號": "要包含的字" }，代號見下方 FACES
// 需要：hb-subset（brew install harfbuzz）與 ~/Library/Fonts 裡的來源字型。
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { brotliCompress, constants as Z } from 'node:zlib';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { join } from 'node:path';

const run = promisify(execFile);
const brotli = promisify(brotliCompress); // 非同步版會用到執行緒池，多個字型可以同時壓縮
const DIR = join(homedir(), 'Library/Fonts');
export const FACES = {
  // 公報：源流明體粗細兩端與壓縮黑體
  'gazette-heavy': ['GenRyuMin2TW-H.otf'],
  'gazette-bold': ['GenRyuMin2TW-B.otf'],
  'gazette-text': ['GenRyuMin2TW-M.otf'],
  'gazette-label': ['ZevHeiTC-F-VF.ttf', 'wght=800 wdth=75 IDSP=0'],
  // 內文黑體
  'sans-400': ['NotoSansTC-VariableFont_wght.ttf', 'wght=400'],
  'sans-700': ['NotoSansTC-VariableFont_wght.ttf', 'wght=700'],
};

const KNOWN = ['cmap', 'head', 'hhea', 'hmtx', 'maxp', 'name', 'OS/2', 'post', 'cvt ', 'fpgm', 'glyf', 'loca', 'prep', 'CFF ', 'VORG',
  'EBDT', 'EBLC', 'gasp', 'hdmx', 'kern', 'LTSH', 'PCLT', 'VDMX', 'vhea', 'vmtx', 'BASE', 'GDEF', 'GPOS', 'GSUB'];

function base128(n) {
  const out = [n & 127];
  while ((n = Math.floor(n / 128))) out.unshift((n & 127) | 128);
  return Buffer.from(out);
}

/** SFNT（TTF／OTF）→ WOFF2。glyf／loca 不做轉換（transform version 3），其餘原樣壓縮。 */
export async function woff2(sfnt) {
  const n = sfnt.readUInt16BE(4);
  const t = [];
  for (let i = 0; i < n; i++) {
    const o = 12 + i * 16;
    const off = sfnt.readUInt32BE(o + 8), len = sfnt.readUInt32BE(o + 12);
    t.push({ tag: sfnt.toString('latin1', o, o + 4), data: sfnt.subarray(off, off + len) });
  }
  const glyf = t.findIndex((x) => x.tag === 'glyf');
  if (glyf >= 0) { // loca 必須緊接在 glyf 之後
    const loca = t.splice(t.findIndex((x) => x.tag === 'loca'), 1)[0];
    t.splice(t.findIndex((x) => x.tag === 'glyf') + 1, 0, loca);
  }
  const dir = Buffer.concat(t.map(({ tag, data }) => {
    const k = KNOWN.indexOf(tag);
    const v = tag === 'glyf' || tag === 'loca' ? 3 << 6 : 0;
    return Buffer.concat([Buffer.from([(k < 0 ? 63 : k) | v]), k < 0 ? Buffer.from(tag, 'latin1') : Buffer.alloc(0), base128(data.length)]);
  }));
  const raw = Buffer.concat(t.map((x) => x.data));
  const body = await brotli(raw, { params: { [Z.BROTLI_PARAM_MODE]: Z.BROTLI_MODE_FONT, [Z.BROTLI_PARAM_QUALITY]: 11, [Z.BROTLI_PARAM_LGWIN]: 22, [Z.BROTLI_PARAM_SIZE_HINT]: raw.length } });
  const head = Buffer.alloc(48);
  const len = 48 + dir.length + body.length;
  const pad = (4 - (len % 4)) % 4;
  head.write('wOF2', 0, 'latin1');
  sfnt.copy(head, 4, 0, 4);
  head.writeUInt32BE(len + pad, 8);
  head.writeUInt16BE(n, 12);
  head.writeUInt32BE(12 + 16 * n + t.reduce((s, x) => s + ((x.data.length + 3) & ~3), 0), 16);
  head.writeUInt32BE(body.length, 20);
  head.writeUInt16BE(1, 24);
  return Buffer.concat([head, dir, body, Buffer.alloc(pad)]);
}

async function make(name, chars, out, tmp) {
  const [file, axes] = FACES[name];
  const txt = join(tmp, name + '.txt'), bin = join(tmp, name + '.bin');
  writeFileSync(txt, chars);
  await run('hb-subset', [join(DIR, file), `--text-file=${txt}`, `--output-file=${bin}`, '--no-hinting', '--desubroutinize',
    '--name-IDs=0,13,14', '--layout-features+=palt,vpal,halt,vhal', ...(axes ? [`--variations=${axes}`] : [])]);
  const w = await woff2(readFileSync(bin));
  writeFileSync(join(out, name + '.woff2'), w);
  return `${name}\t${[...new Set(chars)].length} 字\t${(w.length / 1024).toFixed(0)} KB`;
}

if (process.argv[1] && import.meta.url.endsWith(process.argv[1].split('/').pop())) {
  const jobs = JSON.parse(readFileSync(process.argv[2], 'utf8'));
  const out = process.argv[3];
  mkdirSync(out, { recursive: true });
  const tmp = mkdtempSync(join(tmpdir(), 'labfont-'));
  try {
    console.log((await Promise.all(Object.entries(jobs).map(([k, v]) => make(k, v, out, tmp)))).join('\n'));
  } finally { rmSync(tmp, { recursive: true }); }
}
