'use strict';
// A driven bench fixture. The classifier never sees the command or its label.
class Rig {
 constructor(model,lab) {
  this.model=model;this.lab=lab;this.tick=0;this.pose=0;this.cover=0;
  this.base=[22.5,22.8,22.4,22.7,22.3,22.6];this.temp=this.base.slice();
  this.state=43413;this.adc=new Array(12).fill(-32768);this.working=null;
  this.failed=false;this.last=this.target();
 }
 noise(){this.state=(Math.imul(1664525,this.state)+1013904223)>>>0;return this.state/4294967296-.5}
 target(){
  return this.model.templates[this.pose].map((x,j)=>this.cover===0||
    (this.cover===1&&j>=12)?Number(j%3===2):x);
 }
 act(cmd){
  if(cmd==='fault'){this.failed=!this.failed;return}
  this.last=this.current();let length=75;
  if(['back','left','right','front'].includes(cmd)) {
    this.pose=['back','left','right','front'].indexOf(cmd);
    if(!this.cover)this.cover=2;
  }
  if(cmd==='open')this.cover=0;
  if(cmd==='knee')this.cover=1;
  if(cmd==='close')this.cover=2;
  if(cmd==='pull')length=42;
  this.working={start:this.tick,length,cmd};
 }
 current(){
  const c=this.working;if(!c)return this.target();
  let t=Math.min(1,(this.tick-c.start)/c.length),p=(1-Math.cos(Math.PI*t))/2;
  const u=this.target();
  if(t>=1){this.working=null;return u}
  return this.last.map((x,j)=>{
   const wave=c.cmd==='knee'&&j<12 ? 0 : c.cmd==='pull' ? .17 : .10;
   return x*(1-p)+p*u[j]+wave*Math.sin(Math.PI*t)*Math.sin(5*Math.PI*t+j*.63);
  });
 }
 next(){
  let tick=this.tick,mg=this.current().map((x,j)=>Math.round(1000*x+this.noise()*8+
    3*Math.sin(tick*.06+j*.41)));
  const exposed=i=>this.cover===0||(this.cover===1&&i>=4);
  for(let i=0;i<6;i++){
   const aim=this.base[i]+(exposed(i)?0:8.5-.4*i+this.pose*.13);
   this.temp[i]+=(aim-this.temp[i])/(25*(exposed(i)?21:16));
  }
  const v=26400;
  for(let r=0;r<3;r++){
    for(let j=0;j<4;j++)if(tick%25===(j*6+1)||tick===0){
      let f;
      if(j<2)f=Math.exp(3950*(1/(273.15+this.temp[2*r+j]+this.noise()*.06)-1/298.15));
      else if(j===2) f=1+(exposed(2*r)?0:[.09,.06,.04][r]+[0,.03,.04,.01][this.pose])+
       (this.working?.cmd==='pull' ? .22 : 0)+this.noise()*.004;
      this.adc[4*r+j]=j===3?v:Math.round(v*f/(1+f));
    }
  }
  if(this.failed)mg.fill(-32768,0,3);
  this.tick++;return this.lab.encode(tick,tick*40,mg,this.adc,this.failed?62:63);
 }
}
if(typeof module!=='undefined')module.exports=Rig;
