'use strict';
// Requirement acquisition for the one-click Vortex setup. Nothing here writes
// to the game folder: verified files are handed to Vortex as ordinary
// downloads and still pass through the contract installer before deployment.
const https=require('node:https');const {requirementMatches}=require('./contract');const crypto=require('node:crypto');const fs=require('node:fs');const fsp=require('node:fs/promises');const path=require('node:path');const {mapPath}=require('./contract');const io=require('./filesystem');
const LIMIT=512*1024*1024;
// Redirect targets each approved publisher host may use. Anything else is refused.
const REDIRECTS={'github.com':['objects.githubusercontent.com','release-assets.githubusercontent.com'],'raw.githubusercontent.com':[],'api.nuget.org':[]};
// Exact Nexus files whose archive bytes are pinned by the dependency lock.
// Verified by downloading each file id and comparing the archive SHA-256.
const NEXUS={
 '5531f449e54d898a5a10a767dcbfa22b0c19e883fdb43aa9ff60133aa068fd12':'nxm://minecraftdungeons2/mods/2/files/588',
 '6ff1ff8fab240557cbee48a7ae67e08264d42b435b3b0bd24bcdea9903ade9f7':'nxm://site/mods/757/files/9301'
};
function nexusUrl(dep){
 for(const r of dep.releases)if(r.archiveSHA256&&NEXUS[r.archiveSHA256])return NEXUS[r.archiveSHA256];
 let u;try{u=new URL(dep.acquisition.url);}catch{return null;}
 const m=/^\/([a-z0-9]+)\/mods\/(\d+)\/?$/.exec(u.pathname),file=u.searchParams.get('file_id');
 return u.hostname==='www.nexusmods.com'&&m&&/^\d+$/.test(file??'')?`nxm://${m[1]}/mods/${m[2]}/files/${file}`:null;
}
// Hashes that identify a complete download of this requirement.
function acceptedHashes(dep){const out=new Set();for(const r of dep.releases){if(r.archiveSHA256)out.add(r.archiveSHA256);else{const v=Object.values(r.files);if(v.length===1)out.add(v[0]);}}return out;}
function route(dep){
 if(nexusUrl(dep))return 'nexus';
 if(dep.acquisition.method==='direct'){const u=new URL(dep.acquisition.url);if(u.protocol==='https:'&&Object.hasOwn(REDIRECTS,u.hostname))return 'direct';}
 return 'browser';
}
async function currentHash(root,relative){const p=await io.target(root,relative);return await io.exists(p)?io.digest(p):null;}
// A requirement is already satisfied when every file of one supported release
// is present: either deployed in the game folder (shared requirements kept by
// the standalone "Prepare for Vortex") or staged by a matching Vortex package.
async function missingRequirements({contract,edition,root,mods,identity}){
 const missing=[];
 for(const dep of contract.dependencies.filter(d=>d.editions.includes(edition))){
  const staged=Object.values(mods).some(m=>m.attributes?.mcd2PackageRole===dep.id&&m.state==='installed'&&m.attributes?.mcd2Edition===edition&&requirementMatches(contract,dep.id,m.attributes.mcd2Files));
  if(staged)continue;
  let onDisk=false;for(const r of dep.releases){let all=true;for(const [p,h] of Object.entries(r.files))if(await currentHash(root,mapPath(contract,edition,p))!==h){all=false;break;}if(all){onDisk=true;break;}}
  if(!onDisk)missing.push(dep);
 }
 return missing;
}
function fetchVerified(url,accepted,destination,{get=https.get,limit=LIMIT}={}){
 const start=new URL(url);if(start.protocol!=='https:'||start.username||start.password||!Object.hasOwn(REDIRECTS,start.hostname))return Promise.reject(Error('Only approved publisher downloads can be fetched automatically'));
 return new Promise((resolve,reject)=>{
  const attempt=(u,redirects)=>{
   const req=get(u,{headers:{'user-agent':'mcd2-graphics-vortex-companion'}},res=>{
    if(res.statusCode>=300&&res.statusCode<400){res.resume();if(redirects>=5||!res.headers.location)return reject(Error('Publisher redirect refused'));const next=new URL(res.headers.location,u);
     if(next.protocol!=='https:'||next.username||next.password||(next.hostname!==start.hostname&&!REDIRECTS[start.hostname].includes(next.hostname)))return reject(Error('Publisher redirected outside its approved hosts'));return attempt(next,redirects+1);}
    if(res.statusCode!==200){res.resume();return reject(Error('Publisher download failed with HTTP '+res.statusCode));}
    const h=crypto.createHash('sha256');let size=0;const out=fs.createWriteStream(destination,{flags:'wx'});
    res.on('data',b=>{size+=b.length;if(size>limit){res.destroy(Error('Download exceeds the size limit'));return;}h.update(b);});
    res.on('error',e=>{out.destroy();reject(e);});res.pipe(out);
    out.on('error',reject);out.on('finish',()=>{const digest=h.digest('hex');if(!accepted.has(digest))return fsp.rm(destination,{force:true}).then(()=>reject(Error('Downloaded file does not match a supported release')),reject);resolve(digest);});
   });req.on('error',reject);req.setTimeout(120000,()=>req.destroy(Error('Publisher download timed out')));
  };attempt(start,0);
 });
}
// Single files are wrapped in a folder: Vortex refuses to install bare .dll
// downloads and packs an imported folder into a normal archive.
async function stageDirect(dep,tempRoot,fetch=fetchVerified){
 const u=new URL(dep.acquisition.url),name=decodeURIComponent(path.posix.basename(u.pathname));
 if(!/^[A-Za-z0-9._-]+$/.test(name))throw Error('Unexpected publisher file name');
 const label=`MCD2 Graphics requirement - ${dep.id} ${dep.releases[0].version}`.replace(/[^A-Za-z0-9 ._-]/g,'_');
 const folder=path.join(tempRoot,label);await fsp.rm(folder,{recursive:true,force:true});await fsp.mkdir(folder,{recursive:true});
 const file=path.join(folder,name);await fetch(dep.acquisition.url,acceptedHashes(dep),file);
 // Archives are imported as-is; single files as their wrapping folder.
 return /\.(zip|7z|nupkg)$/i.test(name)?file:folder;
}
module.exports={NEXUS,REDIRECTS,nexusUrl,acceptedHashes,route,missingRequirements,fetchVerified,stageDirect};
