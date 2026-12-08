import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdtemp, readFile, readdir } from 'node:fs/promises';
import { resolve, join } from 'node:path';

import { setTimeout as delay } from 'node:timers/promises';

const profile = await mkdtemp(join(process.env.LOCALAPPDATA, 'hermes', 'cache', 'scratch', 'team054-chrome-'));
const extension = resolve('extension');
const chrome = spawn(process.argv[2], ['--headless=new', '--remote-debugging-port=0',
  '--no-first-run', '--no-default-browser-check', `--user-data-dir=${profile}`,
  `--disable-extensions-except=${extension}`, `--load-extension=${extension}`, 'about:blank'], { stdio: 'ignore' });
let socket;
async function wait(fn) {
  for (let i = 0; i < 100; i++) {
    const value = await fn().catch(() => null);
    if (value) return value;
    await delay(100);
  }
  throw new Error('Timed out waiting for Chromium');
}
try {
  const port = (await wait(() => readFile(join(profile, 'DevToolsActivePort'), 'utf8'))).split('\n')[0];
  const entry = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(t => t.type === 'page');
  socket = new WebSocket(entry.webSocketDebuggerUrl);
  await new Promise((ok, no) => { socket.onopen = ok; socket.onerror = no; });
  let id = 0;
  function send(method, params = {}) {
    const request = ++id;
    return new Promise((ok, no) => {
      function message(event) {
        const data = JSON.parse(event.data);
        if (data.id !== request) return;
        socket.removeEventListener('message', message);
        if (data.error) no(new Error(data.error.message)); else ok(data.result);
      }
      socket.addEventListener('message', message);
      socket.send(JSON.stringify({ id: request, method, params }));
    });
  }
  async function run(expression) {
    const result = await send('Runtime.evaluate', { expression, returnByValue: true });
    assert.equal(result.exceptionDetails, undefined);
    return result.result.value;
  }
  await send('Page.navigate', { url: 'chrome://extensions/' });
  const extId = await wait(() => run(`Array.from(document.querySelector('extensions-manager')?.shadowRoot?.querySelector('extensions-item-list')?.shadowRoot?.querySelectorAll('extensions-item') ?? []).find(x => x.data?.name?.startsWith('Team054'))?.id`));
  await send('Page.navigate', { url: `chrome-extension://${extId}/popup.html` });
  await wait(() => run('document.readyState === "complete" && !!document.querySelector("#package")'));
  const input = await send('Runtime.evaluate', { expression: 'document.querySelector("#package")' });
  await send('DOM.setFileInputFiles', { objectId: input.result.objectId, files: [resolve('runs/extension-pilot/demo.json')] });
  assert.equal(await run('document.querySelector("#package").files.length'), 1);
  await run('document.querySelector("#member").value="van"; document.querySelector("form").requestSubmit()');
  await wait(() => run('document.querySelector("#status").textContent.startsWith("Không đúng")'));
  await run('document.querySelector("#member").value="hoa"; document.querySelector("button").click()');
  await wait(() => run('!document.querySelector("#download").hidden'));
  await send('Page.setDownloadBehavior', { behavior: 'allow', downloadPath: profile });
  await run('document.querySelector("#download").click()');
  const name = 'kickoff-01-prelabel.xml';
  await wait(async () => (await readdir(profile)).includes(name));
  const job = JSON.parse(await readFile('runs/extension-pilot/demo.json', 'utf8'));
  assert.equal(await readFile(join(profile, name), 'utf8'), job.xml);
  console.log('Chromium: wrong member rejected; correct member downloads matching XML.');
} finally {
  socket?.close();
  chrome.kill();
}
