import fs from 'node:fs';
import {chromium} from 'playwright-core';
import {chrome} from '../scripts/chrome.mjs';
const {origin,token,check,motion}=JSON.parse(fs.readFileSync(0,'utf8'));
const context=await chromium.launchPersistentContext('',{
  executablePath:chrome(),headless:!!check,chromiumSandbox:true,viewport:null,
  serviceWorkers:'block',args:['--app=about:blank','--window-size=1450,960','--disable-background-networking']
});
try {
  const [main,...extras]=context.pages();
  for(const tab of extras)await tab.close();
  const page=main??await context.newPage();
  await context.route('**/*',async route=>{
    const req=route.request();
    if(new URL(req.url()).origin!==origin)return route.abort();
    if(req.url()===origin+'/'&&req.isNavigationRequest()&&req.frame()===page.mainFrame())
      return route.continue({headers:{...req.headers(),authorization:'Bearer '+token}});
    return route.continue();
  });
  await page.goto(origin+'/');
  if(motion){
    await page.locator('main h1').waitFor();
    await page.locator('nav [data-id="motion"]').click();
    await page.locator('#library .shelf-grid').waitFor({timeout:60000});
    console.log('Motion templates:',await page.locator('#library .template').count());
  }
  await page.bringToFront();
  if(check){
    await page.locator('main h1').waitFor();
    console.log('Aqin desktop authenticated launch OK');
  }else await new Promise(resolve=>page.once('close',resolve));
} finally {await context.close().catch(()=>{});}
