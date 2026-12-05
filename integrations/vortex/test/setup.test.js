'use strict';
const {test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs/promises');const os=require('node:os');const path=require('node:path');const crypto=require('node:crypto');const zlib=require('node:zlib');const {EventEmitter}=require('node:events');
const acquire=require('../src/acquire');const {createSetup}=require('../src/setup');const {memberHashes,readMember}=require('../src/zipscan');const {identity}=require('../src/contract');
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const GAME='minecraftdungeons2',RUNTIME='Dungeons/Binaries/Win64/MCD2Graphics/ngx-runtime/nvngx_dlss.dll',ASI='Dungeons/Binaries/Win64/d3d12.asi',LOADER='Dungeons/Content/Paks/~mods/BlueprintLoader/BlueprintLoader_P.pak';
function contract(){return {schemaVersion:1,kind:'mcd2-graphics',packageVersion:'candidate.setup',editionProfiles:{Steam:{binaryDirectory:'Dungeons/Binaries/Win64',shipping:'Dungeons/Binaries/Win64/Dungeons-Win64-Shipping.exe',exeSHA256:hash('game')}},payload:{'Dungeons/Binaries/Win64/own.addon64':hash('payload')},
 dependencies:[
  {id:'DLSSRuntime',role:'common',editions:['Steam'],files:{[RUNTIME]:hash('runtime')},releases:[{version:'1',files:{[RUNTIME]:hash('runtime')}}],acquisition:{method:'direct',url:'https://raw.githubusercontent.com/NVIDIA/DLSS/x/nvngx_dlss.dll'}},
  {id:'ReShade',role:'common',editions:['Steam'],files:{[ASI]:hash('reshade')},releases:[{version:'pr',files:{[ASI]:hash('reshade')}}],acquisition:{method:'browser',url:'https://github.com/o/r/actions/runs/1/artifacts/2'}},
  {id:'BlueprintLoader',role:'common',editions:['Steam'],files:{[LOADER]:hash('loader')},releases:[{version:'2.8',files:{[LOADER]:hash('loader')},archiveSHA256:'5531f449e54d898a5a10a767dcbfa22b0c19e883fdb43aa9ff60133aa068fd12'}],acquisition:{method:'browser',url:'https://www.nexusmods.com/minecraftdungeons2/mods/2?tab=files'}}],
 configuration:{startup:{path:'Dungeons/Config/UserEngine.ini',section:'SystemSettings',keys:{'r.AllowHDR':'1','r.AntiAliasingMethod':'2'}},hdrActivation:{path:'Dungeons/Binaries/Win64/ReShade.ini',lease:'Dungeons/Binaries/Win64/MCD2Graphics/HdrAddonActivation.bin'},frameworkPreviousSHA256:null},migration:{previousInstalls:{}}};}
async function fixture(t){const root=await fs.mkdtemp(path.join(os.tmpdir(),'mcd2-setup-'));t.after(()=>fs.rm(root,{recursive:true,force:true}));return root;}
async function put(root,relative,data){const p=path.join(root,relative);await fs.mkdir(path.dirname(p),{recursive:true});await fs.writeFile(p,data);return p;}
function zip(entries){const locals=[],central=[];let offset=0;for(const [name,data] of Object.entries(entries)){const body=zlib.deflateRawSync(data),n=Buffer.from(name);
 const l=Buffer.alloc(30);l.writeUInt32LE(0x04034b50,0);l.writeUInt16LE(8,8);l.writeUInt32LE(body.length,18);l.writeUInt32LE(data.length,22);l.writeUInt16LE(n.length,26);locals.push(l,n,body);
 const c=Buffer.alloc(46);c.writeUInt32LE(0x02014b50,0);c.writeUInt16LE(8,10);c.writeUInt32LE(body.length,20);c.writeUInt32LE(data.length,24);c.writeUInt16LE(n.length,28);c.writeUInt32LE(offset,42);central.push(c,n);offset+=30+n.length+body.length;}
 const cd=Buffer.concat(central),e=Buffer.alloc(22);e.writeUInt32LE(0x06054b50,0);e.writeUInt16LE(Object.keys(entries).length,8);e.writeUInt16LE(Object.keys(entries).length,10);e.writeUInt32LE(cd.length,12);e.writeUInt32LE(offset,16);return Buffer.concat([...locals,cd,e]);}

test('routes: pinned Nexus archives map to exact nxm files, approved hosts download directly, others use the browser',()=>{
 const [dlss,reshade,loader]=contract().dependencies;
 assert.equal(acquire.route(dlss),'direct');assert.equal(acquire.route(reshade),'browser');assert.equal(acquire.route(loader),'nexus');
 assert.equal(acquire.nexusUrl(loader),'nxm://minecraftdungeons2/mods/2/files/588');
 assert.equal(acquire.nexusUrl({releases:[{files:{}}],acquisition:{url:'https://www.nexusmods.com/site/mods/757?tab=files&file_id=9301'}}),'nxm://site/mods/757/files/9301');
 assert.equal(acquire.route({releases:[{files:{a:hash('x')}}],acquisition:{method:'direct',url:'https://example.com/x.dll'}}),'browser');
});

test('missing requirements count deployed shared files and packages whose exact release is still accepted',async t=>{
 const root=await fixture(t),c=contract();await put(root,ASI,'reshade');
 const ident=x=>identity(x);let missing=await acquire.missingRequirements({contract:c,edition:'Steam',root,mods:{},identity:ident});
 assert.deepEqual(missing.map(d=>d.id),['DLSSRuntime','BlueprintLoader']);
 const old={...c,packageVersion:'older'};const mods={a:{state:'installed',attributes:{mcd2PackageRole:'DLSSRuntime',mcd2Edition:'Steam',mcd2InstallContract:old,mcd2Files:{[RUNTIME]:hash('other build')}}},b:{state:'installed',attributes:{mcd2PackageRole:'BlueprintLoader',mcd2Edition:'Steam',mcd2InstallContract:old,mcd2Files:{[LOADER]:hash('loader')}}}};
 missing=await acquire.missingRequirements({contract:c,edition:'Steam',root,mods,identity:ident});assert.deepEqual(missing.map(d=>d.id),['DLSSRuntime']);
});

test('direct fetch refuses foreign redirects and hash mismatches, and wraps single files for Vortex',async t=>{
 const dir=await fixture(t);const {Readable}=require('node:stream');
 const fakeGet=(routes)=>(u,opts,cb)=>{const r=routes[String(u)];const res=Readable.from(r.body?[r.body]:[]);res.statusCode=r.status;res.headers=r.headers??{};process.nextTick(()=>cb(res));const req=new EventEmitter();req.setTimeout=()=>{};return req;};
 const url='https://github.com/a/b/releases/download/v1/x.dll';
 await assert.rejects(acquire.fetchVerified(url,new Set([hash('x')]),path.join(dir,'a'),{get:fakeGet({[url]:{status:302,headers:{location:'https://evil.example/x.dll'}}})}),/outside/);
 await assert.rejects(acquire.fetchVerified(url,new Set([hash('x')]),path.join(dir,'b'),{get:fakeGet({[url]:{status:200,body:Buffer.from('tampered')}})}),/does not match/);
 assert.equal(await fs.stat(path.join(dir,'b')).then(()=>true,()=>false),false);
 const cdn='https://objects.githubusercontent.com/x';assert.equal(await acquire.fetchVerified(url,new Set([hash('x')]),path.join(dir,'c'),{get:fakeGet({[url]:{status:302,headers:{location:cdn}},[cdn]:{status:200,body:Buffer.from('x')}})}),hash('x'));
 await assert.rejects(acquire.fetchVerified('https://example.com/x.dll',new Set(),path.join(dir,'d')),/approved/);
 const staged=await acquire.stageDirect(contract().dependencies[0],dir,async(u,accepted,file)=>{assert.ok(accepted.has(hash('runtime')));await fs.writeFile(file,'runtime');});
 assert.equal(path.basename(staged),'MCD2 Graphics requirement - DLSSRuntime 1');assert.deepEqual(await fs.readdir(staged),['nvngx_dlss.dll']);
});

test('zip scan reads members and their hashes',()=>{
 const b=zip({'experimental-reshade/ReShade64.dll':Buffer.from('reshade'),'mcd2-install.json':Buffer.from('{}')});
 assert.equal(memberHashes(b).get('experimental-reshade/ReShade64.dll'),hash('reshade'));assert.equal(readMember(b,'mcd2-install.json').toString(),'{}');assert.equal(readMember(b,'missing'),null);
});

test('package installer accepts the renamed framework only by its pinned hash',async t=>{
 const root=await fixture(t),extracted=await fixture(t),c=contract();await put(root,c.editionProfiles.Steam.shipping,'game');
 let install,once;const state={settings:{gameMode:{discovered:{[GAME]:{path:root}}},mods:{activator:{[GAME]:'hardlink_activator'}}},persistent:{mods:{[GAME]:{p:{attributes:{mcd2InstallContract:c,mcd2PackageRole:'payload'}}}}}};
 const stock={id:'hardlink_activator',prepare:async()=>{},finalize:async()=>[],purge:async()=>{},postPurge:async()=>{},externalChanges:async()=>[],prePurge:async()=>{}};
 require('../src/index').init({api:{getState:()=>state,store:{dispatch:()=>{}}},once:f=>{once=f;},registerInstaller:(...a)=>{install=a;},registerModType:()=>{}},{util:{getActivator:()=>stock,getCurrentActivator:()=>stock},selectors:{},actions:{}});once();
 const files=['experimental-reshade/ReShade64.dll','probe/fg-probe.exe'];await put(extracted,files[0],'reshade');await put(extracted,files[1],'probe');
 assert.equal((await install[2](files,GAME)).supported,true);
 const result=await install[3](files,extracted,GAME);assert.deepEqual(result.instructions.filter(i=>i.type==='copy'),[{type:'copy',source:files[0],destination:ASI}]);
 assert.equal(result.instructions.find(i=>i.key==='mcd2PackageRole').value,'ReShade');assert.equal(result.instructions.find(i=>i.key==='customFileName').value,'MCD2 Graphics requirement: ReShade pr');
 await put(extracted,files[0],'other build');await assert.rejects(install[3](files,extracted,GAME),/not one complete/);
});

test('one-click setup installs the bundle, fetches each requirement route, then enables and deploys once',async t=>{
 const root=await fixture(t),temp=await fixture(t),home=await fixture(t),c=contract();await put(root,c.editionProfiles.Steam.shipping,'game');
 const bundle=await put(temp,'bundle/MCD2-Graphics-Vortex.zip',zip({'mcd2-install.json':Buffer.from(JSON.stringify(c))}));
 const mods={},profile={id:'prof',gameId:GAME,modState:{}};const state={settings:{gameMode:{discovered:{[GAME]:{path:root}}},mods:{activator:{[GAME]:'hardlink_activator'}}},persistent:{mods:{[GAME]:mods},downloads:{files:{}}}};
 const events=new EventEmitter(),log=[];let n=0;
 const addMod=(role)=>{const id='mod'+(++n);const dep=c.dependencies.find(d=>d.id===role);mods[id]={id,state:'installed',type:'mcd2-graphics-root',attributes:{mcd2PackageRole:role,mcd2InstallContract:c,mcd2Edition:'Steam',mcd2Files:dep?dep.releases[0].files:c.payload}};return id;};
 events.on('import-downloads',(paths,cb)=>{log.push('import:'+path.basename(paths[0]));cb(['dl'+(++n)]);});
 let installs=0;events.on('start-install-download',(id,opts,cb)=>{installs++;assert.equal(opts.allowAutoEnable,false);log.push('install');cb(null,addMod(installs===1?'payload':installs===2?'DLSSRuntime':'ReShade'));});
 events.on('start-download',(urls,info,name,cb,redownload,opts)=>{log.push('nexus:'+urls[0]+':'+opts.allowInstall);addMod('BlueprintLoader');cb(null,'nx');});
 events.on('deploy-mods',cb=>{log.push('deploy');cb(null);});
 const api={events,getState:()=>state,store:{dispatch:()=>{}},sendNotification:x=>{if(x.type==='warning'&&x.title.includes('paused'))log.push('paused:'+x.message);},dismissNotification:()=>{},showErrorNotification:(t,e)=>{throw e;},showDialog:async()=>({action:'Install'})};
 const enabled=[];const opened=[];
 const setup=createSetup(api,{util:{getCurrentActivator:()=>({id:'hardlink_activator'}),opn:async u=>{opened.push(u);await put(home,'Downloads/fg-windows-candidate.zip',zip({'experimental-reshade/ReShade64.dll':Buffer.from('reshade')}));}},
  selectors:{activeGameId:()=>GAME,activeProfile:()=>profile,downloadPathForGame:()=>temp},actions:{setModsEnabled:async(a,p,ids,on)=>{if(on)enabled.push(...ids);}}},
  {bundle,home,tempRoot:path.join(temp,'work'),editionFor:async()=>'Steam',pollMs:10,watchMs:5000,fetch:async(u,accepted,file)=>{await fs.writeFile(file,'runtime');return hash('runtime');}});
 assert.equal(await setup.run(),true,JSON.stringify(log));
 assert.deepEqual(log,['import:MCD2-Graphics-Vortex-candidate.setup-'+identity(c).slice(0,8)+'.zip','install','import:MCD2 Graphics requirement - DLSSRuntime 1','install','import:fg-windows-candidate.zip','install','nexus:nxm://minecraftdungeons2/mods/2/files/588:true','deploy']);
 assert.deepEqual(opened,['https://github.com/o/r/actions/runs/1/artifacts/2']);assert.equal(enabled.length,4);
});

test('the install offer is shown once even when startup and game activation both ask',async t=>{
 const root=await fixture(t),temp=await fixture(t),c=contract();await put(root,c.editionProfiles.Steam.shipping,'game');
 const bundle=await put(temp,'b.zip',zip({'mcd2-install.json':Buffer.from(JSON.stringify(c))}));let dialogs=0;
 const state={settings:{gameMode:{discovered:{[GAME]:{path:root}}},mods:{activator:{[GAME]:'hardlink_activator'}}},persistent:{mods:{[GAME]:{}},downloads:{files:{}}}};
 const api={events:new EventEmitter(),getState:()=>state,store:{dispatch:()=>{}},sendNotification:()=>{},showDialog:async()=>{dialogs++;await new Promise(r=>setTimeout(r,20));return {action:'Not now'};}};
 const setup=createSetup(api,{util:{},selectors:{activeGameId:()=>GAME},actions:{}},{bundle,editionFor:async()=>'Steam'});
 await Promise.all([setup.offer(),setup.offer()]);assert.equal(dialogs,1);
});

test('an update keeps requirements the new package still accepts and disables the old package',async t=>{
 const root=await fixture(t),temp=await fixture(t),c=contract();await put(root,c.editionProfiles.Steam.shipping,'game');
 for(const d of c.dependencies)for(const [p] of Object.entries(d.files))if(d.id!=='DLSSRuntime')await put(root,p,d.id==='ReShade'?'reshade':'loader');
 const old={...c,packageVersion:'candidate.old'};const next={...c,packageVersion:'candidate.next'};
 const bundle=await put(temp,'b.zip',zip({'mcd2-install.json':Buffer.from(JSON.stringify(next))}));
 const mods={old:{id:'old',state:'installed',type:'mcd2-graphics-root',attributes:{mcd2PackageRole:'payload',mcd2InstallContract:old,mcd2Edition:'Steam',mcd2Files:old.payload,installTime:'2026-12-01T00:00:00Z'}},
  dlss:{id:'dlss',state:'installed',type:'mcd2-graphics-root',attributes:{mcd2PackageRole:'DLSSRuntime',mcd2InstallContract:old,mcd2Edition:'Steam',mcd2Files:{[RUNTIME]:hash('runtime')}}}};
 const profile={id:'p',gameId:GAME,modState:{old:{enabled:true},dlss:{enabled:true}}};
 const state={settings:{gameMode:{discovered:{[GAME]:{path:root}}},mods:{activator:{[GAME]:'hardlink_activator'}}},persistent:{mods:{[GAME]:mods},downloads:{files:{}}}};
 const events=new EventEmitter();let fetched=0;events.on('import-downloads',(p,cb)=>cb(['d']));events.on('start-install-download',(id,o,cb)=>{mods.next={id:'next',state:'installed',type:'mcd2-graphics-root',attributes:{mcd2PackageRole:'payload',mcd2InstallContract:next,mcd2Edition:'Steam',mcd2Files:next.payload,installTime:'2026-12-05T00:00:00Z'}};cb(null,'next');});
 events.on('deploy-mods',cb=>cb(null));const changes=[];
 const api={events,getState:()=>state,store:{dispatch:()=>{}},sendNotification:()=>{},showErrorNotification:(x,e)=>{throw e;},showDialog:async()=>({action:'Install'})};
 const setup=createSetup(api,{util:{getCurrentActivator:()=>({id:'hardlink_activator'})},selectors:{activeGameId:()=>GAME,activeProfile:()=>profile,downloadPathForGame:()=>temp},actions:{setModsEnabled:async(a,p,ids,on)=>changes.push([on,[...ids].sort()])}},
  {bundle,tempRoot:path.join(temp,'w'),editionFor:async()=>'Steam',pollMs:5,watchMs:2000,fetch:async()=>{fetched++;}});
 assert.equal(await setup.run(),true);assert.equal(fetched,0);
 assert.deepEqual(changes,[[false,['old']],[true,['dlss','next']]]);
});

test('an earlier import of the same package build is installed again, never re-imported under the same name',async t=>{
 const root=await fixture(t),temp=await fixture(t),c=contract();c.dependencies=[];await put(root,c.editionProfiles.Steam.shipping,'game');
 const bundle=await put(temp,'b.zip',zip({'mcd2-install.json':Buffer.from(JSON.stringify(c))}));const name='MCD2-Graphics-Vortex-candidate.setup-'+identity(c).slice(0,8)+'.zip';
 const mods={},state={settings:{gameMode:{discovered:{[GAME]:{path:root}}},mods:{activator:{[GAME]:'hardlink_activator'}}},persistent:{mods:{[GAME]:mods},downloads:{files:{earlier:{state:'finished',localPath:name}}}}};
 const events=new EventEmitter(),log=[];events.on('import-downloads',()=>log.push('import'));
 events.on('start-install-download',(id,o,cb)=>{log.push('install:'+id);mods.p={id:'p',state:'installed',type:'mcd2-graphics-root',attributes:{mcd2PackageRole:'payload',mcd2InstallContract:c,mcd2Edition:'Steam',mcd2Files:c.payload}};cb(null,'p');});
 events.on('deploy-mods',cb=>cb(null));
 const api={events,getState:()=>state,store:{dispatch:()=>{}},sendNotification:()=>{},showErrorNotification:(x,e)=>{throw e;}};
 const setup=createSetup(api,{util:{getCurrentActivator:()=>({id:'hardlink_activator'})},selectors:{activeGameId:()=>GAME,activeProfile:()=>({id:'q',gameId:GAME,modState:{}}),downloadPathForGame:()=>temp},actions:{setModsEnabled:async()=>{}}},{bundle,editionFor:async()=>'Steam',pollMs:5,watchMs:1000});
 assert.equal(await setup.run(),true);assert.deepEqual(log,['install:earlier']);
});

test('setup stops with the standalone handoff instead of installing over it',async t=>{
 const root=await fixture(t),temp=await fixture(t),c=contract();await put(root,c.editionProfiles.Steam.shipping,'game');
 await put(root,'Dungeons/Binaries/Win64/MCD2Graphics/install-manifest.json',JSON.stringify({version:c.packageVersion,files:c.payload}));
 const bundle=await put(temp,'b.zip',zip({'mcd2-install.json':Buffer.from(JSON.stringify(c))}));const events=new EventEmitter();let dialog=null;events.on('import-downloads',()=>assert.fail('must not import'));
 const state={settings:{gameMode:{discovered:{[GAME]:{path:root}}},mods:{activator:{[GAME]:'hardlink_activator'}}},persistent:{mods:{[GAME]:{}},downloads:{files:{}}}};
 const api={events,getState:()=>state,store:{dispatch:()=>{}},sendNotification:()=>{},showDialog:async(type,title,content)=>{dialog=content.text;return {action:'Close'};}};
 const setup=createSetup(api,{util:{getCurrentActivator:()=>({id:'hardlink_activator'})},selectors:{activeGameId:()=>GAME},actions:{}},{bundle,editionFor:async()=>'Steam'});
 assert.equal(await setup.run(),false);assert.match(dialog,/Uninstall/);
});
