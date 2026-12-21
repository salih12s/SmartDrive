import { build } from 'esbuild';
import { resolve } from 'node:path';
await build({
  entryPoints: ['../fleet/web/hall.js'],
  nodePaths: [resolve('node_modules')],
  bundle: true,
  minify: true,
  outfile: '../../build/v8/hall.js',
});
