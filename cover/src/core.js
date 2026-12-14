'use strict';
// Protocol implementation, 1-second aggregation, thermal hysteresis and
// 5-second motion/pose checks. Shared by Edge, Chrome and Node test rig.
const Lab = (() => {
const hz=25, size=74, bad=-32768, names=['仰卧','左侧卧','右侧卧','俯卧'];
const idx=['02','03','06','07','10','11'];
const vec=(n,f)=>Array.from({length:n},(_,i)=>f(i));
const mean=a=>a.reduce((x,y)=>x+y,0)/a.length;
const avg=a=>vec(a[0].length,i=>mean(a.map(x=>x[i])));
const mag=a=>Math.hypot(...a);
const rms=a=>Math.sqrt(a.reduce((s,x)=>s+x*x,0)/a.length);
function crc(a) {
 let c=65535;
 for(const b of a) {
  c^=b<<8;
  for(let k=0;k<8;k++)c=((c&32768)?(c<<1)^0x1021:c<<1)&65535;
 }
 return c;
}
function encode(seq,ms,mg,adc,mask=63) {
 const a=new Uint8Array(size), v=new DataView(a.buffer);
 a.set([67,86,1,mask]);v.setUint32(4,seq,true);v.setUint32(8,ms,true);
 [...mg,...adc].forEach((x,i)=>v.setInt16(12+i*2,x,true));
 v.setUint16(72,crc(a.subarray(0,72)),true);
 return a;
}
class Parser {
 constructor(cb){this.on=cb;this.buf=new Uint8Array();this.crcErrors=0;this.discard=0;this.parts=0;this.frag=null}
 push(bytes) {
  let a=new Uint8Array(this.buf.length+bytes.length);
  a.set(this.buf);a.set(bytes,this.buf.length);
  let i=0;
  while(i+size<=a.length) {
   if(a[i]!==67||a[i+1]!==86||a[i+2]!==1){ i++;this.discard++;continue }
   let v=new DataView(a.buffer,i,size);
   if(v.getUint16(72,true)!==crc(a.subarray(i,i+72))){this.crcErrors++;i++;continue}
   let data=vec(30,k=>v.getInt16(12+2*k,true));
   this.on({seq:v.getUint32(4,true),ms:v.getUint32(8,true),mask:a[i+3],
     mg:data.slice(0,18),adc:data.slice(18)},a.slice(i,i+size));
   i+=size;
  }
  this.buf=a.slice(i);
 }
 ble(a){
  if(a.length===size){this.push(a);return}
  if(a[0]!==203||a[3]!==5||a[2]>4||a.length!==(a[2]===4?14:20)){this.parts++;return}
  if(a[2]===0){if(this.frag)this.parts++;this.frag={id:a[1],next:0,data:new Uint8Array(size)}}
  let f=this.frag;
  if(!f||a[1]!==f.id||a[2]!==f.next){this.frag=null;this.parts++;return}
  f.data.set(a.subarray(4),f.next++*16);
  if(f.next===5){this.frag=null;this.push(f.data)}
 }
}
// Same feature order as detector.design(...,6) and detector.expand().
function classify(a,model) {
 let norm=[],u=[],az=[],slope=[],center=[],zmin=[],zavg=[];
 for(let i=0;i<18;i+=3) {
  const v=a.slice(i,i+3),m=mag(v);
  norm.push(...v.map(x=>x/Math.max(.1,m)));
 }
 for(let r=0;r<3;r++){
  let [x,,z,y,,w]=norm.slice(6*r,6*r+6);
  let l=Math.max(1-z,0),h=Math.max(1-w,0);
  u.push((x+y)/2);az.push((Math.abs(x)+Math.abs(y))/2);
  slope.push((y-x)/6);center.push((h-l)/3/(h+l+.04));
  zmin.push(Math.min(z,w));zavg.push((z+w)/2);
 }
 let f=[...norm,...u,...az,...slope,...center,...zmin,...zavg,u[1]-u[0],u[2]-u[1],
   center[1]-center[0],center[2]-center[1]].map((v,i)=>(v-model.mean[i])/model.sd[i]);
 const expanded=[1,...f];for(let i=0;i<f.length;i++)for(let j=i;j<f.length;j++)expanded.push(f[i]*f[j]);
 const scores=vec(4,j=>expanded.reduce((s,v,i)=>s+v*model.weights[i][j],0));
 return names[scores.indexOf(Math.max(...scores))];
}
function environment(adc) {
 const temps=[],stretch=[];
 for(let r=0;r<3;r++){
  const [l,h,s,v]=adc.slice(4*r,4*r+4);
  const ratio=x=>v>23500&&v<29000&&x>v*.015&&x<v*.985?x/(v-x):NaN;
  for(let x of [l,h]){
    const t=1/(1/298.15+Math.log(ratio(x))/3950)-273.15;
    temps.push(t>=0&&t<=55?t:NaN);
  }
  stretch.push(ratio(s));
 }
 return {temps,stretch};
}
class Engine {
 constructor(model){
  this.model=model;this.log=[];this.markers=[];this.series=[];
  this.prev=null;this.frames=0;this.loss=0;this.breaks=0;this.invalid=0;
  this.base=null;this.cal=null;this.temps=Array(6).fill(NaN);this.strain=Array(3).fill(NaN);
  this.fullReset();this.t=0;
 }
 fullReset(){
  this.window=[];this.history=[];this.pending=null;this.pose='等待稳定';
  this.heat=[null,null,null];this.streak=[0,0,0];this.lastEnergy=0;
  if(this.cal)this.cal=[];
 }
 logEvent(kind,text,start=this.t){
  this.log.push({time:this.t,start,kind,text});
 }
 calibrate(){this.fullReset();this.cal=[];this.base=null;this.logEvent('cal','保持展开、静置 20 秒')}
 get covered(){return this.heat[0]===true&&this.heat[1]===true}
 ingest(p){
  const prev=this.prev;
  let gap=0,ms=40;
  if(prev){
   const d=(p.seq-prev.seq)>>>0;
   ms=(p.ms-prev.ms)>>>0;
   if(d>1&&d<0x80000000)gap=d-1;
   if(d!==1||ms<20||ms>60){
    this.loss+=gap;this.breaks++;this.fullReset();
    if(d===0||d>=0x80000000){this.base=null;this.logEvent('fault','重复帧或设备重启，需重标')}
    if(this.breaks<=5)this.logEvent('gap','采样不连续，已丢弃跨段窗口');
   }
   this.t+=ms>0&&ms<600000?ms/1000:.04;
  }
  this.prev=p;this.frames++;
  const env=environment(p.adc);this.temps=env.temps;
  this.strain=env.stretch.map((s,i)=>this.base?100*(s/this.base.stretch[i]-1):NaN);
  const valid=p.mask===63 && p.mg.every(x=>Math.abs(x)<=2001);
  if(!valid){this.invalid++;this.fullReset();this.pose='加速度缺数';return}
  this.window.push(p.mg.map(x=>x/1000));
  if(this.window.length===hz){
   this.onSecond(env);this.window=[];
  }
 }
 onSecond(env) {
  const a=avg(this.window);
  const local=vec(6,i=>Math.sqrt(mean(this.window.map(row=>
    [0,1,2].reduce((s,j)=>s+(row[3*i+j]-a[3*i+j])**2,0)))));
  const e=rms(local);
  this.lastEnergy=e;this.series.push({t:this.t,e});
  if(this.series.length>100)this.series.shift();
  const ok=env.temps.every(Number.isFinite)&&env.stretch.every(Number.isFinite);
  if(this.cal){
   const flat=vec(6,i=>Math.hypot(...a.slice(3*i,3*i+2))<.20&&Math.abs(a[3*i+2]-1)<.12).every(Boolean);
   if(flat&&ok&&e<.017)this.cal.push(env);
   else this.cal=[];
   this.pose=!ok?'检查温度和拉伸':!flat?'请平放并检查朝向':e>=.017?'请保持静止':'标定中';
   if(this.cal.length===20){
    this.base={temps:avg(this.cal.map(v=>v.temps)),stretch:avg(this.cal.map(v=>v.stretch))};
    this.cal=null;this.logEvent('cal','展开基线已保存，可以盖上被套');this.pose='等待升温';
   }
   return;
  }
  // Slow thermal signal gates posture. Strain also helps veto a flat cover.
  for(let r=0;r<3;r++){
   let t=env.temps.slice(r*2,r*2+2);
   if(!this.base||!t.every(Number.isFinite)){this.heat[r]=null;this.streak[r]=0;continue}
   let delta=mean(t)-mean(this.base.temps.slice(r*2,r*2+2));
   let dir=delta>=2.5?1:delta<=1.2?-1:0;
   this.streak[r]=dir===0?0:dir*this.streak[r]>0?this.streak[r]+dir:dir;
   if(Math.abs(this.streak[r])>=5&&this.heat[r]!== (dir===1)){
     let was=this.heat[r];this.heat[r]=dir===1;
     if(was!==null||dir===1)this.logEvent(dir===1?'warm':'cool',
       ['胸','髋','膝'][r]+(dir===1?'区升温':'区降温，检查是否掀开'));
   }
  }
  const plausible=vec(6,i=>{let n=mag(a.slice(i*3,i*3+3));return n>.75&&n<1.25}).every(Boolean);
  // A warm, recently opened cover can stay warm for tens of seconds.
  // Veto a nearly flat upper panel, with a wider tolerance if both
  // resistance bands have returned to within 2% of their unloaded values.
  const lateral=rms(vec(4,i=>Math.hypot(a[3*i],a[3*i+1])));
  const relaxed=this.strain.slice(0,2).every(x=>Number.isFinite(x)&&Math.abs(x)<2);
  const flat=lateral<(relaxed ? .20 : .12);
  const sample={a,e,local,t:this.t,usable:this.covered&&plausible&&!flat};
  const past=this.history.slice(-5);
  if(e>=.017){
   if(!this.pending)this.pending={start:Math.max(0,this.t-.96),before:past,peak:0,peaks:Array(6).fill(0),quiet:[]};
   const p=this.pending;p.peak=Math.max(p.peak,e);p.peaks=local.map((v,i)=>Math.max(v,p.peaks[i]));p.quiet=[];
  } else if(this.pending) {
   let p=this.pending;p.quiet.push(sample);
   if(p.quiet.length===5){
    if(p.peaks.filter(x=>x>=.036).length>=2) {
     const safe=p.before.length===5&&[...p.before,...p.quiet].every(x=>x.usable&&x.e<.017);
     let kind='motion',text='被面动作，缺少稳定覆盖前后窗';
     if(safe){
      const b=avg(p.before.map(x=>x.a)),c=avg(p.quiet.map(x=>x.a));
      const d=mag(b.map((x,i)=>x-c[i]))/Math.sqrt(6);
      const from=classify(b,this.model),to=classify(c,this.model);
      kind=d>=.12&&from!==to?'turn':'motion';
      text=(kind==='turn'?'疑似翻身 '+from+' → '+to:'一般被面动作')+' · '+d.toFixed(3)+' g';
     }
     this.logEvent(kind,text,p.start);
    }
    this.pending=null;
   }
  }
  this.history.push(sample);if(this.history.length>5)this.history.shift();
  this.pose=!this.base?'请先标定':!this.covered||flat?'覆盖未确认':!plausible?'检查传感器':
   this.pending||this.history.some(x=>x.e>=.017)?'动作中':
   this.history.length<5||this.history.some(x=>!x.usable)?'等待稳定':
   classify(avg(this.history.map(x=>x.a)),this.model);
 }
}
return {hz,size,idx,names,bad,Parser,Engine,crc,encode,environment,classify};
})();
if(typeof module!=='undefined')module.exports=Lab;
