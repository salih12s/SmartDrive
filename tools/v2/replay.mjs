// Bundle the measured run as a portable HTML file. No server or control endpoints.
import { readFileSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const root = resolve(here, '../..')
const web = join(root, 'mission-control/web')
const out = resolve(process.argv[2] ?? join(root, 'build/v2/bench'))
const requireWeb = createRequire(join(web, 'package.json'))
const esbuild = requireWeb('esbuild')
const read = path => readFileSync(path, 'utf8')
const result = JSON.parse(read(join(out, 'result.json')))
if (result.vision?.status === 'held') {
  throw new Error('No motion to replay. Inspect rgb.png, depth.png and result.json.')
}
const data = {
  urdf: read(join(out, 'robot.urdf')).replace(/<!--[\s\S]*?-->/g, '').replace(/file:[^"]+\.obj/g, ''),
  table: read(join(out, 'scene.sdf')).replace(/<model name="smartdrive_v2">[\s\S]*?<\/model>/, ''),
  trace: read(join(out, 'trace.csv')),
  result,
  base: readFileSync(join(web, 'public/models/revf1.glb')).toString('base64'),
}
if (result.planning?.status === 'executed') data.paths = JSON.parse(read(join(out, 'paths.json')))
if (result.scenario === 'factory') {
  if (!result.stations.length) throw new Error('No motion to replay. Inspect result.json and nav2.log.')
  data.captures = {}
  for (const stop of result.stations.filter(s => s.vision)) {
    const folder = join(out, stop.station)
    const frame = {stamp: JSON.parse(read(join(folder, 'camera.json'))).stamp_ns / 1e9}
    for (const channel of ['rgb', 'depth']) {
      frame[channel] = 'data:image/png;base64,' + readFileSync(join(folder, channel + '.png')).toString('base64')
    }
    data.captures[stop.station] = frame
  }
}
if (result.scenario === 'delivery') {
  if (!result.passed) throw new Error('Inspect result.json before replaying a rejected delivery')
  data.approach = ['approach.json', 'approach_b.json'].flatMap(path => JSON.parse(read(join(out, path))))
  data.captureTime = JSON.parse(read(join(out, 'camera.json'))).stamp_ns / 1e9
}
if (result.docking) {
  data.approach = JSON.parse(read(join(out, 'approach.json')))
  if (result.vision) data.captureTime = JSON.parse(read(join(out, 'camera.json'))).stamp_ns / 1e9
}
if (result.vision) {
  for (const channel of ['rgb', 'depth']) {
    data[channel] = 'data:image/png;base64,' + readFileSync(join(out, channel + '.png')).toString('base64')
  }
}
const bundle = await esbuild.build({
  stdin: { contents: read(join(here, 'viewer.js')), resolveDir: web },
  write: false, bundle: true, minify: true, legalComments: 'inline',
})
const license = read(join(web, 'node_modules/three/LICENSE'))
const script = 'const RUN=' + JSON.stringify(data) + ';\n' + bundle.outputFiles[0].text
const html = read(join(here, 'viewer.html')).replace('<!--REPLAY-->', () =>
  '<!--' + license + '--><script>' + script.replace(/<\/script/gi, '<\\/script') + '</script>')
writeFileSync(join(out, 'replay.html'), html)
console.log(join(out, 'replay.html'))
