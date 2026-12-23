// Copies the game and its one library into dist/. Nothing is bundled.
import { cpSync, mkdirSync, rmSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const at = (p) => fileURLToPath(new URL(`../${p}`, import.meta.url));
rmSync(at('dist'), { recursive: true, force: true });
mkdirSync(at('dist/vendor'), { recursive: true });
for (const f of ['index.html', 'style.css', 'src']) cpSync(at(f), at(`dist/${f}`), { recursive: true });
for (const f of ['three.module.js', 'three.core.js']) cpSync(at(`node_modules/three/build/${f}`), at(`dist/vendor/${f}`));
cpSync(at('node_modules/three/LICENSE'), at('dist/vendor/three-LICENSE.txt'));
console.log('Built dist/');
