// Canvas renderer for a rotating three-dimensional parametric knot.
let active=null;
export function mountOrb(canvas){
 if(active)active();
 if(!canvas)return;
 const ctx=canvas.getContext('2d');if(!ctx)return;
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 let frame=0,alive=true,angle=0,px=0,py=0,tx=0,ty=0,last=0;
 const points=Array.from({length:420},(_,i)=>{
  const t=i/420*Math.PI*2, r=2+Math.cos(3*t);
  return [r*Math.cos(2*t),r*Math.sin(2*t),Math.sin(3*t)];
 });
 function draw(time){
  if(!alive)return;
  const dt=Math.min(40,time-last||16);last=time;
  if(!reduced.matches)angle+=dt*.00038;
  px+=(tx-px)*.06;py+=(ty-py)*.06;
  const size=canvas.clientWidth||200,ratio=Math.min(devicePixelRatio||1,2);
  if(canvas.width!==Math.round(size*ratio)){canvas.width=Math.round(size*ratio);canvas.height=Math.round(size*ratio);}
  ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,size,size);
  const a=angle+.4+px,b=.75+py,ca=Math.cos(a),sa=Math.sin(a),cb=Math.cos(b),sb=Math.sin(b);
  const projected=points.map(([x,y,z])=>{
   const u=x*ca-z*sa,w=x*sa+z*ca,v=y*cb-w*sb,d=y*sb+w*cb;
   const scale=size*.112*9/(9+d*.35);
   return [size/2+u*scale,size/2+v*scale,d];
  });
  const glow=ctx.createRadialGradient(size/2,size/2,0,size/2,size/2,size*.48);
  glow.addColorStop(0,'rgba(137,88,255,.22)');glow.addColorStop(1,'rgba(95,55,225,0)');
  ctx.fillStyle=glow;ctx.fillRect(0,0,size,size);
  for(let i=0;i<projected.length;i++){
   const [x,y,z]=projected[i],[nx,ny]=projected[(i+1)%projected.length];
   const light=Math.max(0,Math.min(1,(z+3)/6));
   ctx.strokeStyle='hsla('+(253+light*21)+',90%,'+(48+light*35)+'%,'+(.42+light*.55)+')';
   ctx.lineWidth=1.4+light*2.4;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(nx,ny);ctx.stroke();
   if(i%9===0){ctx.fillStyle='rgba(213,193,255,'+(.3+light*.6)+')';ctx.beginPath();ctx.arc(x,y,1+light*1.2,0,Math.PI*2);ctx.fill();}
  }
  if(!reduced.matches&&!document.hidden)frame=requestAnimationFrame(draw);
 }
 function move(e){const r=canvas.getBoundingClientRect();tx=((e.clientX-r.left)/r.width-.5)*.65;ty=((e.clientY-r.top)/r.height-.5)*.5;}
 function leave(){tx=0;ty=0;}
 function visibility(){cancelAnimationFrame(frame);last=0;if(!document.hidden)frame=requestAnimationFrame(draw);}
 canvas.addEventListener('pointermove',move);canvas.addEventListener('pointerleave',leave);
 document.addEventListener('visibilitychange',visibility);reduced.addEventListener('change',visibility);
 frame=requestAnimationFrame(draw);
 active=()=>{alive=false;cancelAnimationFrame(frame);document.removeEventListener('visibilitychange',visibility);reduced.removeEventListener('change',visibility);canvas.removeEventListener('pointermove',move);canvas.removeEventListener('pointerleave',leave);};
}
