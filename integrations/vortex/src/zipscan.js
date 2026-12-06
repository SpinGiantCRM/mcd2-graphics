'use strict';
// Read-only ZIP member hashing, used only to recognise a browser download
// (for example a GitHub artifact) before handing it to Vortex. Stored and
// deflated members only; anything unusual is skipped rather than guessed.
const zlib=require('node:zlib');const crypto=require('node:crypto');
function memberHashes(buffer,{maxMember=128*1024*1024}={}){
 const out=new Map();if(buffer.length<22)return out;
 let eocd=-1;for(let i=buffer.length-22;i>=Math.max(0,buffer.length-65557);i--)if(buffer.readUInt32LE(i)===0x06054b50){eocd=i;break;}
 if(eocd<0)return out;
 const count=buffer.readUInt16LE(eocd+10);let p=buffer.readUInt32LE(eocd+16);
 for(let n=0;n<count&&p+46<=buffer.length;n++){
  if(buffer.readUInt32LE(p)!==0x02014b50)break;
  const method=buffer.readUInt16LE(p+10),csize=buffer.readUInt32LE(p+20),usize=buffer.readUInt32LE(p+24),nlen=buffer.readUInt16LE(p+28),elen=buffer.readUInt16LE(p+30),clen=buffer.readUInt16LE(p+32),local=buffer.readUInt32LE(p+42);
  const name=buffer.subarray(p+46,p+46+nlen).toString('utf8');p+=46+nlen+elen+clen;
  if(name.endsWith('/')||usize>maxMember||local+30>buffer.length||buffer.readUInt32LE(local)!==0x04034b50)continue;
  const start=local+30+buffer.readUInt16LE(local+26)+buffer.readUInt16LE(local+28);if(start+csize>buffer.length)continue;
  let data;try{data=method===0?buffer.subarray(start,start+csize):method===8?zlib.inflateRawSync(buffer.subarray(start,start+csize),{maxOutputLength:maxMember}):null;}catch{data=null;}
  if(data&&data.length===usize)out.set(name,crypto.createHash('sha256').update(data).digest('hex'));
 }
 return out;
}
function readMember(buffer,wanted,{maxMember=4*1024*1024}={}){
 if(buffer.length<22)return null;let eocd=-1;for(let i=buffer.length-22;i>=Math.max(0,buffer.length-65557);i--)if(buffer.readUInt32LE(i)===0x06054b50){eocd=i;break;}
 if(eocd<0)return null;const count=buffer.readUInt16LE(eocd+10);let p=buffer.readUInt32LE(eocd+16);
 for(let n=0;n<count&&p+46<=buffer.length;n++){
  if(buffer.readUInt32LE(p)!==0x02014b50)return null;
  const method=buffer.readUInt16LE(p+10),csize=buffer.readUInt32LE(p+20),usize=buffer.readUInt32LE(p+24),nlen=buffer.readUInt16LE(p+28),elen=buffer.readUInt16LE(p+30),clen=buffer.readUInt16LE(p+32),local=buffer.readUInt32LE(p+42);
  const name=buffer.subarray(p+46,p+46+nlen).toString('utf8');p+=46+nlen+elen+clen;
  if(name!==wanted||usize>maxMember||local+30>buffer.length)continue;
  const start=local+30+buffer.readUInt16LE(local+26)+buffer.readUInt16LE(local+28);if(start+csize>buffer.length)return null;
  const data=method===0?buffer.subarray(start,start+csize):method===8?zlib.inflateRawSync(buffer.subarray(start,start+csize),{maxOutputLength:maxMember}):null;
  return data&&data.length===usize?Buffer.from(data):null;
 }
 return null;
}
module.exports={memberHashes,readMember};
