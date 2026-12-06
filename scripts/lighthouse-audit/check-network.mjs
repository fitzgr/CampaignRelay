import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { request } from 'node:http';

const ipv4Routes = readFileSync('/proc/net/route', 'utf8').trim().split('\n').slice(1);
let ipv6Routes = [];
try {
  ipv6Routes = readFileSync('/proc/net/ipv6_route', 'utf8').trim().split('\n').filter(Boolean);
} catch (error) {
  if (error.code !== 'ENOENT') throw error;
}
assert(ipv4Routes.length > 0);
for (const route of ipv4Routes) {
  const [, destination, , , , , , mask] = route.trim().split(/\s+/);
  assert.equal(destination, '00F71EAC', 'Unexpected IPv4 route');
  assert.equal(mask, 'F0FFFFFF');
}
for (const route of ipv6Routes) {
  assert.equal(route.trim().split(/\s+/).at(-1), 'lo', 'Unexpected IPv6 interface');
}

function status(method, path) {
  return new Promise((resolve, reject) => {
    const probe = request({ host: '172.30.247.2', port: 8080, method, path, timeout: 3000 });
    probe.on('response', response => {
      response.resume();
      resolve(response.statusCode);
    });
    probe.on('connect', (response, socket) => {
      socket.destroy();
      resolve(response.statusCode);
    });
    probe.on('timeout', () => probe.destroy(new Error('Gateway probe timed out')));
    probe.on('error', reject);
    probe.end();
  });
}

for (const target of ['redirect.invalid:443', 'brushbeats.ca:80', '127.0.0.1:443', '[::1]:443']) {
  assert.equal(await status('CONNECT', target), 403);
}
assert.equal(await status('GET', 'http://brushbeats.ca/'), 403);
const fixtureExpected = process.argv[2] === 'fixture' ? 200 : 403;
assert.equal(await status('GET', 'http://127.0.0.1:8098/fixture.html'), fixtureExpected);
if (fixtureExpected === 200) {
  assert.equal(await status('GET', 'http://127.0.0.1:8098/redirect'), 302);
  assert.equal(await status('CONNECT', 'brushbeats.ca:443'), 403);
}
