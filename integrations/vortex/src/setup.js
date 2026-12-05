'use strict';
// One-click setup: install the bundled MCD2 Graphics package, fetch every
// requirement it pins, enable them and deploy. Each file still passes the
// contract installer and the guarded hardlink deployment; this module only
// sequences ordinary Vortex downloads, installs and deployments.
const fsp=require('node:fs/promises');const os=require('node:os');const path=require('node:path');const crypto=require('node:crypto');
const {readContract,identity,requirementMatches}=require('./contract');const {checkOwnership}=require('./ownership');const io=require('./filesystem');
const acquire=require('./acquire');const {memberHashes,readMember}=require('./zipscan');
const GAME='minecraftdungeons2',TYPE='mcd2-graphics-root',HARDLINK='hardlink_activator',NOTE='mcd2-graphics-setup';
const BUNDLE=path.join(__dirname,'..','package','MCD2-Graphics-Vortex.zip');

function emit(api,event,...args){return new Promise((resolve,reject)=>api.events.emit(event,...args,(err,value)=>err?reject(err):resolve(value)));}
function importDownloads(api,paths){return new Promise(resolve=>api.events.emit('import-downloads',paths,ids=>resolve(ids??[]),true));}
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');

function createSetup(api,{util,selectors,actions},options={}){
 if(typeof options.editionFor!=='function')throw Error('createSetup needs editionFor');
 const o={bundle:BUNDLE,home:os.homedir(),tempRoot:path.join(os.tmpdir(),'mcd2-graphics-vortex'),fetch:acquire.fetchVerified,watchMs:30*60*1000,pollMs:3000,...options};
 let running=null,offered=false;const hashCache=new Map();
 const state=()=>api.getState();
 const root=()=>state().settings.gameMode.discovered?.[GAME]?.path;
 const mods=()=>state().persistent.mods?.[GAME]??{};
 const payloads=()=>Object.values(mods()).filter(m=>m.state==='installed'&&m.type===TYPE&&m.attributes?.mcd2PackageRole==='payload');
 const note=(message,type='activity',extra={})=>api.sendNotification({id:NOTE,type,title:'MCD2 Graphics',message,...extra});

 async function bundled(){
  if(!await io.exists(o.bundle))return null;const b=await fsp.readFile(o.bundle);const text=readMember(b,'mcd2-install.json');if(!text)return null;
  return {contract:readContract(text.toString()),hash:sha(b)};
 }
 function currentPayload(bundle){const all=payloads();if(!bundle)return all.at(-1)??null;return all.find(m=>identity(m.attributes.mcd2InstallContract)===identity(bundle.contract))??null;}

 async function ensureHardlink(){
  const s=state();const current=util.getCurrentActivator?.(s,GAME,true);if(current?.id===HARDLINK)return true;
  if(s.settings.mods.activator?.[GAME]===undefined){api.store.dispatch(actions.setActivator(GAME,HARDLINK));return true;}
  api.sendNotification({id:NOTE,type:'warning',title:'MCD2 Graphics needs Hardlink Deployment',message:'Settings > Mods > Hardlink Deployment, then Install.',actions:[{title:'Install',action:dismiss=>{dismiss();run();}}]});
  await api.showDialog('error','MCD2 Graphics needs Hardlink Deployment',{text:'Open Settings > Mods, choose Hardlink Deployment for Minecraft Dungeons II and let Vortex finish purging. Then choose Install in the MCD2 Graphics notification.'},[{label:'Close'}]);
  return false;
 }

 // Find an existing Vortex download (any game) that is a supported release.
 async function existingDownload(dep){
  const s=state(),accepted=acquire.acceptedHashes(dep),downloads=s.persistent.downloads?.files??{};
  for(const [id,dl] of Object.entries(downloads)){
   if(dl.state!=='finished'||!dl.localPath)continue;
   const game=Array.isArray(dl.game)?dl.game[0]:dl.game;const dir=selectors.downloadPathForGame(s,game||GAME);const file=path.join(dir,dl.localPath);
   let st;try{st=await fsp.stat(file);}catch{continue;}if(!st.isFile()||st.size>512*1024*1024)continue;
   const key=file+'|'+st.size+'|'+st.mtimeMs;if(!hashCache.has(key))hashCache.set(key,await io.digest(file));
   if(accepted.has(hashCache.get(key)))return id;
  }
  return null;
 }

 // Auto-enable stays off: an early auto-deploy would be refused by the deployment guard
 // until every requirement is present. Everything is enabled together at the end.
 async function installDownload(id){return emit(api,'start-install-download',id,{allowAutoEnable:false});}
 async function importAndInstall(p){const ids=await importDownloads(api,[p]);if(ids.length!==1)throw Error('Vortex could not import '+path.basename(p));return installDownload(ids[0]);}

 // Browser-only requirements (for example a signed-in GitHub artifact): open
 // the page and recognise the matching file when it lands in Downloads.
 function watchDownloads(dep,since){
  const accepted=acquire.acceptedHashes(dep),wanted=new Set(dep.releases.flatMap(r=>Object.values(r.files)));const dir=path.join(o.home,'Downloads');const seen=new Set();
  return new Promise((resolve,reject)=>{
   const end=Date.now()+o.watchMs;
   const tick=async()=>{
    try{
     if(await acquire.missingRequirements(context()).then(m=>!m.some(d=>d.id===dep.id)))return resolve(null);
     for(const name of await fsp.readdir(dir).catch(()=>[])){
      const p=path.join(dir,name);let st;try{st=await fsp.stat(p);}catch{continue;}
      const key=p+'|'+st.size+'|'+st.mtimeMs;if(seen.has(key)||!st.isFile()||st.mtimeMs<since||st.size>256*1024*1024||/\.(crdownload|part|tmp)$/i.test(name))continue;seen.add(key);
      const b=await fsp.readFile(p);const h=sha(b);
      if(accepted.has(h))return resolve(p);
      if(/\.zip$/i.test(name)&&[...memberHashes(b).values()].some(x=>wanted.has(x)))return resolve(p);
     }
     if(Date.now()>end)return reject(Error('Timed out waiting for '+dep.id+'. Download it, then choose Resume in the MCD2 Graphics notification.'));
     setTimeout(tick,o.pollMs);
    }catch(e){reject(e);}
   };tick();
  });
 }

 let ctx=null;function context(){return {...ctx,mods:mods()};}

 async function acquireRequirement(dep){
  const id=await existingDownload(dep);if(id){note('Installing '+dep.id+' from an existing download');return installDownload(id);}
  const kind=acquire.route(dep);
  if(kind==='direct'){note('Downloading '+dep.id+'…');await fsp.mkdir(o.tempRoot,{recursive:true});const staged=await acquire.stageDirect(dep,o.tempRoot,o.fetch);return importAndInstall(staged);}
  if(kind==='nexus'){note('Requesting '+dep.id+' from Nexus Mods. Free accounts: choose "Slow download" on the page Vortex opens.');
   // Vortex signature: (urls, modInfo, fileName, callback, redownload, options).
   // Free accounts finish this through the website's own nxm link, which can
   // end the original request; the requirement poll below covers both paths.
   api.events.emit('start-download',[acquire.nexusUrl(dep)],{game:GAME,name:dep.id},undefined,()=>{},'never',{allowInstall:true});return null;}
  const since=Date.now()-5000;
  api.sendNotification({id:NOTE+'-'+dep.id,type:'warning',title:'MCD2 Graphics needs '+dep.id,message:'Its download page has opened in your browser. Sign in if asked and download it; Vortex will pick it up from your Downloads folder automatically.',actions:[{title:'Open page',action:()=>util.opn(dep.acquisition.url).catch(()=>{})}]});
  await util.opn(dep.acquisition.url).catch(()=>{});
  const found=await watchDownloads(dep,since);api.dismissNotification?.(NOTE+'-'+dep.id);if(!found)return null;
  if(/\.zip$/i.test(found))return importAndInstall(found);
  const folder=path.join(o.tempRoot,'MCD2 Graphics requirement - '+dep.id);await fsp.rm(folder,{recursive:true,force:true});await fsp.mkdir(folder,{recursive:true});
  await fsp.copyFile(found,path.join(folder,path.basename(found)));return importAndInstall(folder);
 }

 async function waitForRequirements(){
  const end=Date.now()+o.watchMs;
  for(;;){const missing=await acquire.missingRequirements(context());if(!missing.length)return;
   if(Date.now()>end)throw Error('Still waiting for: '+missing.map(d=>d.id).join(', ')+'. Choose Resume in the MCD2 Graphics notification after downloading them.');
   note('Waiting for: '+missing.map(d=>d.id).join(', '));await new Promise(r=>setTimeout(r,o.pollMs));}
 }

 async function enableAndDeploy(contract){
  const profile=selectors.activeProfile(state());if(profile?.gameId!==GAME)throw Error('Activate a Minecraft Dungeons II profile, then choose Resume');
  const all=Object.values(mods()).filter(m=>m.state==='installed'&&m.type===TYPE);
  // The current package plus every requirement it still accepts; older packages
  // and requirements it no longer accepts are disabled.
  const current=all.filter(m=>m.attributes?.mcd2PackageRole==='payload'?identity(m.attributes.mcd2InstallContract)===identity(contract):requirementMatches(contract,m.attributes?.mcd2PackageRole,m.attributes?.mcd2Files)).map(m=>m.id);
  const stale=all.filter(m=>!current.includes(m.id)&&profile.modState?.[m.id]?.enabled).map(m=>m.id);
  if(stale.length)await actions.setModsEnabled(api,profile.id,stale,false);
  await actions.setModsEnabled(api,profile.id,current,true);
  note('Deploying…');await new Promise((resolve,reject)=>api.events.emit('deploy-mods',err=>err?reject(err):resolve()));
 }

 async function run({installPayload=true}={}){
  if(running)return running;
  running=(async()=>{
   try{
    if(selectors.activeGameId(state())!==GAME||!root())return false;
    if(!await ensureHardlink())return false;
    const bundle=await bundled();let payload=currentPayload(bundle);
    if(!payload&&bundle&&installPayload){
     const owner=await checkOwnership({root:root(),contract:bundle.contract,edition:await o.editionFor(root(),bundle.contract)});
     if(owner.owner==='standalone'||owner.owner==='conflict'){
      api.sendNotification({id:NOTE,type:'warning',title:'MCD2 Graphics is installed by another manager',message:owner.next,actions:[{title:'Install',action:dismiss=>{dismiss();run();}}]});
      await api.showDialog('info','MCD2 Graphics is installed by another manager',{text:owner.next+'\n\nAfterwards, choose Install in the MCD2 Graphics notification.'},[{label:'Close'}]);return false;}
     note('Installing MCD2 Graphics '+bundle.contract.packageVersion+'…');
     // The name carries the contract identity: two builds with one version label
     // never collide (Vortex would ask to replace the file and the mod), and an
     // identical earlier import is installed again instead of re-imported.
     const name='MCD2-Graphics-Vortex-'+bundle.contract.packageVersion+'-'+identity(bundle.contract).slice(0,8)+'.zip';
     const previous=Object.entries(state().persistent.downloads?.files??{}).find(([,d])=>d.state==='finished'&&d.localPath===name);
     if(previous)await installDownload(previous[0]);
     else{await fsp.mkdir(o.tempRoot,{recursive:true});const copy=path.join(o.tempRoot,name);await fsp.copyFile(o.bundle,copy);await importAndInstall(copy);}
     payload=currentPayload(bundle);
    }
    if(!payload)return false;
    const contract=readContract(JSON.stringify(payload.attributes.mcd2InstallContract));
    ctx={contract,edition:payload.attributes.mcd2Edition,root:root(),identity:c=>{try{return identity(c);}catch{return null;}}};
    const missing=await acquire.missingRequirements(context());
    // Nexus requests go last: Vortex may install and auto-enable them on its own schedule.
    const ordered=[...missing.filter(d=>acquire.route(d)!=='nexus'),...missing.filter(d=>acquire.route(d)==='nexus')];
    for(const dep of ordered){try{await acquireRequirement(dep);}catch(e){api.showErrorNotification('MCD2 Graphics could not get '+dep.id,e,{allowReport:false});}}
    await waitForRequirements();
    await enableAndDeploy(contract);
    note('Installed. Launch Minecraft Dungeons II normally; settings are under Settings > Video.','success',{displayMS:15000});
    return true;
   }catch(e){
    api.sendNotification({id:NOTE,type:'warning',title:'MCD2 Graphics setup paused',message:String(e?.message??e),actions:[{title:'Resume',action:dismiss=>{dismiss();run();}}]});
    return false;
   }finally{running=null;}
  })();
  return running;
 }

 // Offered, never forced: one Install click covers everything that follows.
 async function offer(){
  if(offered||running||selectors.activeGameId(state())!==GAME||!root())return;
  offered=true; // Startup and game activation both call this; ask once per session.
  const bundle=await bundled().catch(()=>null);const payload=currentPayload(bundle);
  if(payload){ctx={contract:readContract(JSON.stringify(payload.attributes.mcd2InstallContract)),edition:payload.attributes.mcd2Edition,root:root(),identity:c=>{try{return identity(c);}catch{return null;}}};
   if((await acquire.missingRequirements(context())).length)api.sendNotification({id:NOTE,type:'info',title:'MCD2 Graphics',message:'Some requirements are missing.',actions:[{title:'Install requirements',action:dismiss=>{dismiss();run();}}]});return;}
  if(!bundle)return;
  const result=await api.showDialog('question','Install MCD2 Graphics',{text:'Install MCD2 Graphics '+bundle.contract.packageVersion+' and its requirements?\n\nVortex will download the pinned requirements, verify every file and deploy with hardlinks. Nexus downloads use your Vortex login (free accounts click "Slow download" once per file).'},[{label:'Not now'},{label:'Install'}]);
  if(result?.action==='Install')return run();
 }

 return {run,offer,bundled,existingDownload,acquireRequirement,watchDownloads};
}
module.exports={createSetup,BUNDLE};
