'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const Lab=require('../src/core.js'),Rig=require('../src/rig.js'),model=require('../src/model.json');
const demo=path.resolve(__dirname,'../demo');
const raw=fs.readFileSync(path.join(demo,'fixture.bin'));
const tests=[];
function check(name,f){f();tests.push(name)}
function fragments(packet){
 return [0,1,2,3,4].map(i=>new Uint8Array([203,packet[4],i,5,...packet.slice(i*16,i*16+16)]));
}
check('C++ 固件头与 JS 字节序、CRC、温度换算',()=>{
 let data=[];const p=new Lab.Parser(f=>data.push(f));
 p.push(raw);assert.equal(data.length,1);const f=data[0];
 assert.equal(f.seq,0x11223344);assert.equal(f.ms,0x55667788);assert.equal(f.mg[7],-7);
 assert.ok(Lab.environment(f.adc).temps.every(t=>Math.abs(t-25)<.00001));
 assert.deepEqual(Buffer.from(Lab.encode(f.seq,f.ms,f.mg,f.adc)),raw);
 assert.equal(Lab.crc(Buffer.from('123456789')),0x29b1);
});
check('串口分段、启动杂字节、单比特损坏后重新同步',()=>{
 let n=0;const p=new Lab.Parser(()=>n++);
 let a=Buffer.from(raw);a[31]^=4;
 const all=Buffer.concat([Buffer.from('boot'),a,raw,raw]);
 for(let i=0;i<all.length;i+=11)p.push(all.subarray(i,i+11));
 assert.equal(n,2);assert.equal(p.crcErrors,1);
});
check('BLE 默认 MTU 五分片、乱序丢弃、整帧接收',()=>{
 let n=0;const p=new Lab.Parser(()=>n++);
 const parts=fragments(raw);[0,2,1,3,4].forEach(i=>p.ble(parts[i]));
 assert.equal(n,0);parts.forEach(v=>p.ble(v));p.ble(raw);assert.equal(n,2);
});
check('输入开路或短路不可当成正常温度',()=>{
 for(const v of [-32768,26400,0]){
   let a=Array(12).fill(13200);a[3]=26400;a[0]=v;
   assert.ok(Number.isNaN(Lab.environment(a).temps[0]));
 }
});
check('四个标准姿势与 NumPy 参考输出一致',()=>{
 assert.deepEqual(model.templates.map(x=>Lab.classify(x,model)),model.expected.map(i=>Lab.names[i]));
});
let engine,rig,parser;
const binary=[],summary=[],snap=[];
function restart(){
 engine=new Lab.Engine(model);rig=new Rig(model,Lab);parser=new Lab.Parser(f=>engine.ingest(f));engine.calibrate();
}
function run(cmd,s,save=false){
 if(cmd)rig.act(cmd);
 for(let i=0;i<s*25;i++){
  let a=rig.next();parser.push(a);
  if(save){
   binary.push(a);
   if(i%25===24)summary.push([engine.t.toFixed(2),engine.pose,...engine.temps.map(x=>x.toFixed(2)),...engine.strain.map(v=>Number.isFinite(v)?v.toFixed(2):''),engine.heat.map(v=>v===null?'?':v?'1':'0').join(''),(1000*engine.lastEnergy).toFixed(2)].join(','));
  }
 }
 if(save)snap.push({stimulus:cmd||'flat',seconds:s,at_s:+engine.t.toFixed(2),pose:engine.pose,heat:engine.heat.slice(),turns:engine.log.filter(x=>x.kind==='turn').length});
}
check('断点、缺失传感器、非水平放置阻止标定',()=>{
 restart();run('close',26);assert.equal(engine.base,null);
 restart();run(null,15);rig.next();run(null,10);assert.equal(engine.loss,1);assert.equal(engine.base,null);
 run('fault',2);assert.equal(engine.pose,'加速度缺数');assert.equal(engine.invalid,50);
});
check('完整台架脚本，平铺、覆盖、翻身、拉被、掀膝、完全掀开及回盖',()=>{
 restart();run(null,21,true);assert.ok(engine.base);
 run('close',32,true);assert.equal(engine.pose,'仰卧');
 run('left',12,true);assert.equal(engine.pose,'左侧卧');
 run('pull',10,true);assert.equal(engine.log.filter(x=>x.kind==='turn').length,1);
 run('knee',58,true);assert.deepEqual(engine.heat,[true,true,false]);
 run('open',62,true);assert.equal(engine.pose,'覆盖未确认');
 run('close',35,true);assert.equal(engine.pose,'左侧卧');
 run('back',12,true);assert.equal(engine.pose,'仰卧');
 assert.equal(engine.log.filter(x=>x.kind==='turn').length,2);
});
check('掀开后温度尚未下降，布面趋平时已停止给出姿势',()=>{
 const at=summary[139].split(',');
 assert.equal(at[1],'覆盖未确认');assert.equal(at[11],'110');
});
check('同一批模拟字节经 BLE 五分片重放得到一致的事件',()=>{
 let e=new Lab.Engine(model);e.calibrate();
 const p=new Lab.Parser(f=>e.ingest(f));
 for(const a of binary)for(const v of fragments(a))p.ble(v);
 assert.equal(p.parts,0);assert.equal(e.frames,binary.length);assert.deepEqual(e.log,engine.log);
});
fs.writeFileSync(path.join(demo,'exercise.bin'),Buffer.concat(binary));
fs.writeFileSync(path.join(demo,'exercise.csv'),'\ufefftime_s,pose,t02,t03,t06,t07,t10,t11,chest_pct,hip_pct,knee_pct,heat,motion_mg\n'+summary.join('\n')+'\n');
const result={type:'合成信号台架脚本，不是实物或真人测试',tests,frames:engine.frames,seconds:binary.length/25,trace:snap,
 events:engine.log.map(v=>({...v,time:+v.time.toFixed(2),start:+v.start.toFixed(2)}))};
fs.writeFileSync(path.join(demo,'checks.json'),JSON.stringify(result,null,2));
console.log(JSON.stringify({passed:tests.length,frames:engine.frames,seconds:result.seconds,trace:snap}));
