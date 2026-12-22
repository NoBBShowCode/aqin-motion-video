// Production worker. Keep audit.mjs as the CPU reference for template proofs.
import fs from 'node:fs';
import {chromium} from 'playwright-core';
import {chrome} from './core/chrome.mjs';
import {localRenderDefaults} from './core/render_browser.mjs';
import {audit} from './audit.mjs';
import {tunedBrowser} from './tune.mjs';

const request = JSON.parse(fs.readFileSync(0, 'utf8'));
const files = new Map(Object.entries(request.files ?? {}).map(([key, data]) => [key, Buffer.from(data, 'base64')]));
for (const [key, path] of Object.entries(request.paths ?? {})) files.set(key, () => fs.readFileSync(path));
const {browser, graphics} = await tunedBrowser(chromium, {
  executablePath:chrome(), headless:true, chromiumSandbox:true,
  args:['--force-color-profile=srgb', '--disable-background-networking', '--host-resolver-rules=MAP * ~NOTFOUND']
});
try {
  const reports = [];
  for (const job of request.jobs) {
    if (job.capture && job.capture.signature === undefined) {
      job.capture.signature = job.project.outputSignature?.enabled ??
        job.project.artDirection?.safeZones?.signature?.enabled ?? localRenderDefaults().signature ?? true;
    }
    const report = job.graphicsOnly ? {} : await audit(browser, job.project, {...job, files});
    reports.push({...report, graphics:{...graphics,browserVersion:browser.version()}});
  }
  process.stdout.write(JSON.stringify(reports));
} finally {
  await browser.close();
}
