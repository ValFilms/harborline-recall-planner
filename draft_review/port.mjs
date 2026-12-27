// Makes draft.mjs from planBookings.ts by removing the types only. No logic is retyped by hand.
import {stripTypeScriptTypes} from 'node:module'; import fs from 'node:fs';
const src=fs.readFileSync(new URL('../planBookings.ts',import.meta.url),'utf8');
fs.writeFileSync(new URL('./draft.mjs',import.meta.url),stripTypeScriptTypes(src));
