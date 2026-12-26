'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  const errors=[];page.on('pageerror',err=>errors.push(err.message));
  await page.goto('http://127.0.0.1:5173');
  await page.getByRole('heading',{name:'Battery Digital Twin'}).waitFor();
  const start=page.getByRole('button',{name:'Start Simulation'});
  await start.waitFor();
  // Exercise the frontend error path without launching the long default simulation.
  await page.route('**/api/simulation/start',r=>r.fulfill({status:400,contentType:'application/json',body:JSON.stringify({detail:'Regression: request rejected'})}));
  await start.click();
  await page.getByRole('alert').filter({hasText:'Regression: request rejected'}).waitFor();
  await page.unroute('**/api/simulation/start');
  await page.reload();
  await start.waitFor();
  // Use the real backend and saved model for a bounded three-step run.
  const response=await page.request.post('http://127.0.0.1:5173/api/simulation/start',{data:{experiment_name:'browser_smoke',duration_s:3,dt_s:1,initial_soc_percent:90,noise_std_v:0,noise_std_i:0}});
  assert.equal(response.status(),200,await response.text());
  const {experiment_id}=await response.json();
  await page.waitForFunction(()=>document.querySelector('.page-header .status-badge')?.textContent.trim()==='COMPLETED',{},{timeout:60000});
  assert.ok((await page.locator('.metrics-grid').innerText()).includes('AI SOC'));
  await page.screenshot({path:'../evidence/dashboard-browser.png',fullPage:true});
  await page.getByRole('link',{name:'Validation',exact:true}).click();
  await page.locator('#sel-experiment option[value="'+experiment_id+'"]').waitFor({state:'attached'});
  await page.locator('#sel-experiment').selectOption(experiment_id);
  await page.getByRole('button',{name:'Analyse'}).click();
  await page.getByText('AI vs Reference SOC',{exact:true}).waitFor();
  await page.screenshot({path:'../evidence/validation-browser.png',fullPage:true});
  assert.deepEqual(errors,[]);
  console.log('PASS: React dashboard, rejected-action feedback, real inference-backed run, saved experiment analysis and navigation');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
