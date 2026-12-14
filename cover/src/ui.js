'use strict';
const $=id=>document.getElementById(id),put=(id,s)=>$(id).textContent=s;
const fmt=x=>Number.isFinite(x)?x.toFixed(1):'—';
const tm=x=>new Date(Math.max(0,Math.round(x))*1000).toISOString().slice(11,19);
const svc='a48d1200-cc34-4ff0-a559-c6ce8e76b572',tx='a48d1201-cc34-4ff0-a559-c6ce8e76b572';
let mode,sim,engine,parser,packets,rows,paused,stopper=null,lastFrame=0,started,closed=false,busy=false;
let label='',note='',lastRendered=-1;
function message(s){put('alert',s)}
function map(){
 let s='<defs><pattern id="cloth" width="18" height="18" patternUnits="userSpaceOnUse"><rect width="18" height="18" fill="#f8fcfd"/><path d="M0 9H18 M9 0V18" stroke="#e1edf0" stroke-width="0.8"/></pattern></defs>';
 s+='<g font-size="13" fill="#31546c" text-anchor="middle"><text x="232" y="23" font-size="15">可拆内衬　42 × 96 cm</text><rect x="68" y="38" width="330" height="406" rx="17" fill="#b1cbd8"/><rect x="65" y="34" width="330" height="406" rx="17" fill="url(#cloth)" stroke="#9ab6c5"/><rect x="75" y="44" width="310" height="386" rx="10" fill="none" stroke="#9ab6c5" stroke-dasharray="4 3"/><path d="M230 44V430" stroke="#90afbf" stroke-dasharray="5 6"/>';
 s+='<path d="M16 220H86V105M86 220V362" stroke="#769caf" stroke-width="4" fill="none" stroke-linejoin="round"/><rect x="9" y="210" width="30" height="20" fill="#264d69" rx="4"/><text x="26" y="202" font-size="12">出线</text>';
 for(let r=0;r<3;r++){
  const y=105+r*128;
  s+='<g transform="translate(0 '+y+')"><path d="M86 0H368" stroke="#8eaebb" stroke-width="2.5"/><path d="M110 0V-20H350V0" fill="none" stroke="#95b4c0" stroke-dasharray="3 4"/><text x="423" y="0" font-size="15">'+['胸','髋','膝'][r]+'</text><text x="423" y="17" font-size="12">'+[18,48,78][r]+' cm</text><rect x="187" y="-8" width="86" height="16" rx="7" fill="#34726f"/>';
  for(let x=195;x<270;x+=6)s+='<path d="M'+x+' -5v10" stroke="#cce7d9"/>';
  s+='<text x="230" y="36" id="b'+r+'" font-size="14" fill="#0b6660"></text>';
  for(let c=0;c<2;c++){
   const i=r*2+c,x=c?300:160,t=c?351:109;
   s+='<g transform="translate('+x+' 0)"><circle r="26" stroke="#326783" fill="#e9f6fc" stroke-width="1.5"/><path id="a'+i+'" d="M-16 0H16" stroke-linecap="round" stroke-width="3" stroke="#1c5e79"/><text id="deg'+i+'" y="19" font-size="12"></text><text y="-33">S'+Lab.idx[i]+'</text></g><g transform="translate('+t+' 0)"><circle id="h'+i+'" r="19" fill="#ecbb76"/><text id="t'+i+'" y="5" font-size="13" font-weight="600" fill="#63340c"></text></g>';
  }
  s+='</g>';
 }
 $('bed').innerHTML=s+'<text y="464" x="230">向脚端 ↓　·　距被头尺寸见右侧</text></g>';
}
function chart(){
 const c=$('wave'),w=c.clientWidth,h=c.clientHeight,d=devicePixelRatio||1;
 c.width=w*d;c.height=h*d;
 const ctx=c.getContext('2d');ctx.scale(d,d);
 const values=engine.series.filter(o=>engine.t-o.t<=60);
 const max=Math.max(50,...values.map(o=>o.e*1170));
 const y=k=>h-3-(h-10)*k/max;
 ctx.fillStyle='#f1f7fa';ctx.fillRect(0,0,w,h);
 ctx.strokeStyle='#ba6236';ctx.setLineDash([4,4]);ctx.beginPath();ctx.moveTo(0,y(17));ctx.lineTo(w,y(17));ctx.stroke();
 ctx.setLineDash([]);ctx.lineWidth=2;ctx.strokeStyle='#0b786f';ctx.beginPath();
 let last=-10;for(let v of values){
  let x=w*(1-(engine.t-v.t)/60);if(v.t-last>1.6)ctx.moveTo(x,y(v.e*1000));else ctx.lineTo(x,y(v.e*1000));
  last=v.t;
 }
 ctx.stroke();
}
function render(){
 const e=engine,real=mode!=='demo',stale=real&&(closed||performance.now()-lastFrame>1800);
 const ready=e.prev&&!stale;
 put('source',real?mode+(closed?' · 已结束':' · 实物采集'):'模拟数据');
 put('clock',tm(e.t));put('quality',e.frames.toLocaleString()+' 帧 · 丢失 '+e.loss+' 帧');
 put('calstate',e.cal?'标定 '+e.cal.length+' / 20 s':e.base?'平铺基线已载入':'未标定');
 put('pose',ready?e.pose:closed?'采集结束':'等待数据');
 put('cover',ready&&e.base&&e.heat.some(v=>v!==null)?e.heat.filter(x=>x===true).length+' / 3':'—');
 put('turns',e.log.filter(v=>v.kind==='turn').length+' 次');
 put('energy','当前 '+(ready?fmt(e.lastEnergy*1000):'—')+' mg');
 const connected=ready?Lab.idx.filter((_,i)=>e.prev.mask&(1<<i)).length:0;
 put('valid','加速度计 '+connected+'/6 · 温度 '+(ready?e.temps.filter(Number.isFinite).length:0)+'/6');
 $('valid').classList.toggle('warn',connected!==6);
 put('err','校验错误 '+parser.crcErrors+' · 分片异常 '+parser.parts);
 let msg=note;
 if(real&&!closed){
  if(!ready)msg='等待连续数据。请确认固件版本、115200 波特率和连接状态。';
  else if(connected<6)msg='请检查 '+Lab.idx.filter((_,i)=>!(e.prev.mask&(1<<i))).map(i=>'S'+i).join('、')+' 的朝向、电源和接线。';
  else if(!e.base&&!e.cal)msg='完全摊开空被套，温度稳定后点击“平铺标定”。';
 }
 if(e.cal)msg='20 秒内保持空载平放。遇到运动、缺数或反装时重新计时。';
 put('hint',msg);
 let table='';
 for(let i=0;i<6;i++){
  let g=ready?e.prev.mg.slice(i*3,i*3+3):[],ok=ready&&(e.prev.mask&(1<<i));
  let a=ok?Math.round(Math.atan2(g[0],Math.hypot(g[1],g[2]))*180/Math.PI):0;
  $('a'+i).setAttribute('transform','rotate('+(-a)+')');put('deg'+i,ok?a+'°':'—');
  const t=ready?e.temps[i]:NaN;
  put('t'+i,fmt(t));$('h'+i).setAttribute('fill',!Number.isFinite(t)?'#d5dde0':t>=28?'#ffc382':t>=25?'#ffe0ac':'#d0e4ec');
  if(i%2){
   let r=(i-1)/2,stretch=ready&&Number.isFinite(e.strain[r])?fmt(e.strain[r])+'%':'—';
   put('b'+r,stretch);
   table+='<tr><td>'+['胸','髋','膝'][r]+'</td><td>'+fmt(ready?e.temps[i-1]:NaN)+'</td><td>'+fmt(t)+'</td><td>'+stretch+'</td><td>'+(!ready||e.heat[r]===null?'待确认':e.heat[r]?'升温':'偏凉')+'</td></tr>';
  }
 }
 $('rows').innerHTML=table;chart();
 if(lastRendered!==e.log.length){
  $('events').replaceChildren();lastRendered=e.log.length;
  for(const ev of e.log.slice(-60).reverse()){
   const item=document.createElement('div'),stamp=document.createElement('span');stamp.textContent=tm(ev.start);
   item.className='event '+ev.kind;item.append(stamp,ev.text);$('events').append(item);
  }
 }
}
function reset(next,preload=true){
 mode=next;closed=false;lastFrame=0;lastRendered=-1;packets=[];rows=[];paused=false;message('');
 engine=new Lab.Engine(MODEL);started=new Date().toISOString().slice(0,19).replaceAll(':','-');
 parser=new Lab.Parser((p,bytes)=>{
  lastFrame=performance.now();engine.ingest(p);packets.push(bytes);
  const e=engine;
  rows.push([e.t.toFixed(3),p.seq,p.ms,p.mask,...p.mg.map(v=>v===Lab.bad?'':v/1000),
   ...e.temps.map(x=>Number.isFinite(x)?x.toFixed(3):''),...e.strain.map(x=>Number.isFinite(x)?x.toFixed(3):''),
   ...p.adc,e.pose,e.heat.map(v=>v===null?'?':v?'1':'0').join('')].join(','));
 });
 const real=mode!=='demo';note='';
 for(const id of ['pause','speed','fault','scripted','usb','ble'])$(id).hidden=real;
 $('stop').hidden=!real;$('calibrate').disabled=false;
 put('actionTitle',real?'记录实际动作':'模拟动作');put('pause','暂停');put('fault','模拟 S02 断线');
 put('helpTitle',real?'同步标记真实动作':'先试一次翻身');
 put('help',real?'动作开始时点击上方对应按钮。标记只用于事后核对，不会改变算法。结束后导出读数和事件。':'点击左侧卧，等待动作结束后 5 秒，再试只拉被子。掀开膝区后，可用 15 倍速观察温度延迟。');
 if(!real){
  sim=new Rig(MODEL,Lab);engine.calibrate();
  if(preload){advance(525);sim.act('close');advance(850)}
  note='已模拟空载标定和盖好被套。点击上方动作，观察测量值变化。';
 }
 render();
}
function advance(n){for(let i=0;i<n;i++)parser.push(sim.next())}
$('scripted').onclick=()=>{
 if(mode!=='demo'||busy)return;
 reset('demo',false);
 for(const [cmd,label,s] of [[null,'空载',21],['close','盖好',32],['left','左侧卧',12],
   ['pull','只拉被子',10],['knee','掀开膝区',58],['open','全部掀开',62],['close','回盖',35],['back','转回仰卧',12]]){
  if(cmd)sim.act(cmd);
  engine.logEvent('stimulus','模拟输入 · '+label,sim.tick/25);
  advance(s*25);
 }
 paused=true;put('pause','继续');
 note='已跑完 242 秒合成数据。可向下浏览实验记录，或导出读数与事件。';
 render();$('events').scrollTop=0;
};
function cap(){
 if(packets.length<45000)return false;
 if(!closed){message('已达到单次 30 分钟记录上限。请先导出记录。');if(mode==='demo')paused=true;else end()}
 return true;
}
function mark(text){engine.logEvent('mark','手动标记 · '+text)}
$('actions').onclick=e=>{
 const b=e.target.closest('button');if(!b||closed||cap())return;
 if(mode==='demo'){
  if(engine.cal){message('请等待平铺标定结束');return}
  sim.act(b.dataset.act);paused=false;put('pause','暂停');
  note='已施加“'+b.textContent+'”。温度变化较慢，动作结束后还需 5 秒稳定读数。';
  engine.logEvent('stimulus','模拟输入 · '+b.textContent);
 }else mark(b.textContent);
 render();
};
$('pause').onclick=()=>{paused=!paused;put('pause',paused?'继续':'暂停')};
$('fault').onclick=()=>{sim.act('fault');put('fault',sim.failed?'恢复 S02':'模拟 S02 断线');note=sim.failed?'S02 信号中断，已暂停姿势分类。':'已恢复 S02，等待信号稳定。'};
$('calibrate').onclick=()=>{
 if(closed||cap())return;
 if(mode==='demo'){sim.act('open');sim.failed=false;put('fault','模拟 S02 断线');advance(2400);paused=false;put('pause','暂停');note='已模拟摊开放凉。标定完成后点击“重新盖好”。'}
 engine.calibrate();message('');render();
};
function download(kind,data,type){
 let a=document.createElement('a');a.href=URL.createObjectURL(new Blob(data,{type}));a.download=mode+'_'+started+'_'+kind;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
$('export').onclick=()=>{
 const h=['time_s','seq','ms','mask',...Lab.idx.flatMap(id=>['x','y','z'].map(s=>'s'+id+'_'+s+'_g')),
  ...Lab.idx.map(id=>'t'+id+'_C'),'chest_pct','hip_pct','knee_pct',...Array.from({length:12},(_,i)=>'adc'+i),'pose','heat'];
 download('sensors.csv',['\ufeff'+h.join(',')+'\r\n'+rows.join('\r\n')+'\r\n'],'text/csv;charset=utf-8');
};
$('log').onclick=()=>download('events.json',[JSON.stringify({mode,started,frames:packets.length,dropped:engine.loss,
 gaps:engine.breaks,missing:engine.invalid,crc:parser.crcErrors,fragments:parser.parts,baseline:engine.base,events:engine.log},null,2)],'application/json');
$('raw').onclick=()=>download('frames.bin',packets,'application/octet-stream');
async function end(){
 if(closed)return;closed=true;
 const fn=stopper;stopper=null;
 $('stop').hidden=true;$('calibrate').disabled=true;
 note='记录已停止。请导出数据和事件，重置模拟后可以重新连接。';render();
 if(fn)try{await fn()}catch(err){message(String(err))}
}
$('stop').onclick=end;
$('demo').onclick=async()=>{
 if(busy)return;
 if(mode!=='demo'&&!confirm('切换到模拟会清除本轮实物记录，请确认已经导出。'))return;
 if(stopper)await end();reset('demo');
};
async function connect(type){
 if(busy||mode!=='demo')return;
 busy=true;let port,device;
 try{
  if(type==='USB'){
   if(!navigator.serial)throw Error('请在 Windows 的 Edge 或 Chrome 中打开本页，允许访问串口。');
   port=await navigator.serial.requestPort();await port.open({baudRate:115200});
   const reader=port.readable.getReader();
   reset('USB');let done;
   stopper=async()=>{await reader.cancel().catch(()=>{});await done;await port.close().catch(()=>{})};
   done=(async()=>{
    try{while(!closed){let {value,done}=await reader.read();if(done||closed)break;parser.push(value);if(cap())break}}
    catch(err){if(!closed)message('串口中断 '+err.message)}
    finally{reader.releaseLock();if(!closed)setTimeout(()=>{if(mode==='USB'&&!closed)end()},0)}
   })();
  }else{
   if(!navigator.bluetooth)throw Error('当前环境没有 Web Bluetooth。用 Windows Edge 或 Chrome 打开，或接台架串口。');
   device=await navigator.bluetooth.requestDevice({filters:[{services:[svc]}]});
   const server=await device.gatt.connect(),service=await server.getPrimaryService(svc),ch=await service.getCharacteristic(tx);
   await ch.startNotifications();
   reset('BLE');
   const listen=ev=>{if(!closed){let v=ev.target.value;parser.ble(new Uint8Array(v.buffer,v.byteOffset,v.byteLength));cap()}};
   const lost=()=>{if(!closed){message('蓝牙连接中断');end()}};
   stopper=async()=>{ch.removeEventListener('characteristicvaluechanged',listen);device.removeEventListener('gattserverdisconnected',lost);if(device.gatt.connected)device.gatt.disconnect()};
   ch.addEventListener('characteristicvaluechanged',listen);device.addEventListener('gattserverdisconnected',lost);
  }
 }catch(err){
  if(device?.gatt?.connected)device.gatt.disconnect();
  if(port?.readable)await port.close().catch(()=>{});
  message(err.name==='NotFoundError'?'未选择设备，保留当前模拟。':err.message);
 }finally{busy=false}
}
$('usb').onclick=()=>connect('USB');$('ble').onclick=()=>connect('BLE');
window.addEventListener('beforeunload',e=>{if(mode!=='demo'&&packets.length){e.preventDefault();e.returnValue=''}});
map();reset('demo');
setInterval(()=>{if(mode==='demo'&&!paused&&!cap())advance(+$('speed').value)},40);
setInterval(render,200);
