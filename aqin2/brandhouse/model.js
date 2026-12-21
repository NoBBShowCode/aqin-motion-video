/* All geometry uses world units. The points below calibrate a perspective view
   from the display gate. Swivelling the model changes occlusion and highlights. */
const Sculpture=(()=>{
 const T=THREE,F=1090,W=540,H=960,cache=new Map();
 const camera=new T.PerspectiveCamera(2*Math.atan(480/F)*180/Math.PI,W/H,10,4000);
 camera.position.z=F;
 const world=(x,y,z)=>new T.Vector3((x-270)*(1-z/F),(480-y)*(1-z/F),z);
 const point=p=>world(...p);
 let renderer,previous,stage;
 const vertex=`
 varying vec2 st;varying vec3 viewN;varying vec3 eye;varying vec3 local;
 void main(){
   st=uv;local=position;viewN=normalize(normalMatrix*normal);
   vec4 mv=modelViewMatrix*vec4(position,1.0);eye=-mv.xyz;
   gl_Position=projectionMatrix*mv;
 }`;
 const fragment=`
 uniform sampler2D occlusion;uniform float occlusionStrength;uniform vec3 a,b,c,d,tint;uniform float change,mode,gloss,amount;
 varying vec2 st;varying vec3 viewN;varying vec3 eye;varying vec3 local;
 float gauss(vec2 v){return exp(-dot(v,v));}
 float noise(vec3 v){return fract(sin(dot(floor(v*1.14),vec3(12.9898,78.233,53.32)))*43758.5453)-.5;}
 void main(){
   vec3 n=normalize(viewN),v=normalize(eye);
   if(dot(n,v)<0.)n=-n;
   float rim=pow(1.0 - clamp(dot(n,v), 0.0, 1.0),3.);
   float L=max(0.,dot(n,normalize(vec3(-.54,.7,.72))));
   float spec=pow(max(0.,dot(n,normalize(v+vec3(-.65,.35,.6)))),22.);
   float u=st.x,w=st.y;
   vec3 col=mix(mix(a,b,u),mix(c,d,u),w);
   float edge=1.-smoothstep(.0,.017,min(min(u,1.-u),min(w,1.-w)));
   if(mode==1.){ // glazed roof
     float z=max(.001,w);float x=(u-.5)/z+.5;
     col+=vec3(.029,.052,.053)*pow(w,7.)+vec3(.21,.24,.24)*exp(-23.*abs(x)*z);
     col*=.975+.035*smoothstep(.83,1.,w);col+=vec3(.042,.012,.01)+vec3(.01,.042,.021)*pow(w,2.);
     col+=vec3(.13,.17,.18)*(1.-smoothstep(.0,.062,w));
     col+=vec3(.13,.14,.13)*exp(-230.*abs(1.-w));
   }else if(mode==2.){
     col+=vec3(.27,.22,.23)*exp(-11.*abs((u-.5)+w*.5));
   }else if(mode==3.){ // blue enamel
     col-=vec3(.035,.015,.025);col+=vec3(.001,.039,.09)*gauss(vec2((u-.31)*1.7,(w-.42)*2.5));
     col+=vec3(.12,.21,.24)*exp(-63.*u)+vec3(.18,.29,.29)*exp(-85.*w);
   }else if(mode==4.){ // close-up, two strip lights and a hard top flag
     col+=vec3(.23,.41,.39)*gauss(vec2(u*2.4,(w-.068)*6.9));
     col+=vec3(.0,.07,.14)*gauss(vec2((u-.34)*2.,(w-.49)*2.2));
     col*=.32+.68*smoothstep(0.,.053,w);
     col+=vec3(.07,.42,.54)*(exp(-78.*u)+.67*exp(-70.*(1.-u)));
     col+=vec3(.89,.95,1.)*exp(-144.*u);
     col*=1.-.66*occlusionStrength*texture2D(occlusion,st).a;
     col*=.58+.42*smoothstep(0.,.01,1.-w);
   }else if(mode==5.){
     col-=vec3(.038,.028,.014);col+=vec3(.03,.07,.23)*exp(-13.*(1.-u));
     col+=vec3(.05,.39,1.)*exp(-110.*(1.-u));
     col*=.28+.72*smoothstep(0.,.15,w);
   }else if(mode==6.){ // ground stone
     col+=.013*noise(local)+.008*noise(local/5.)+.009*noise(local/14.);
     col+=vec3(.06,.07,.08)*gauss(vec2((u-.43)*2.,(w-.14)*2.));
     col+=vec3(.24)*exp(-85.*w);
   }else if(mode==7.){
     col-=vec3(.55)*gauss(vec2((u-.60)*1.72,(w-.22)*2.3));
     col+=vec3(.11)*smoothstep(.92,1.,w);
   }else if(mode==8.){
     col*=.34+.66*smoothstep(.22,.93,w);
     col+=vec3(.11,.13,.16)*gauss(vec2((u-.8)*3.,(w-.44)*3.));
     col+=vec3(.32,.35,.42)*exp(-110.*(1.-w));
     col+=.012*noise(local);
     col*=1.-.6*gauss(vec2((u-.62)*3.1,(w-.69)*5.4));
   }else if(mode==9.){
     col+=vec3(.076,.036,.033)+vec3(.46,.38,.42)*exp(-93.*(1.-w))+.21*exp(-19.*abs((u-.5)-w*.5));
     col+=vec3(.19,.12,.18)*pow(w,5.);
   }
   if(mode==10.){ // moulded, frosted acrylic raised numerals
     float facing=abs(dot(n,v));
     float band=gauss(vec2(0.,(st.y-.055)*7.))+.68*gauss(vec2(0.,(st.y-.98)*9.));
     float falloff=pow(abs(2.*st.x-1.),4.);
     col=vec3(.117,.361,.67)+vec3(.108,.076,.082)*band+vec3(.12,.11,.09)*falloff;
     col+=vec3(.047)*cos(st.y*3.8+.22);
     col=mix(vec3(.03,.14,.36)+.31*L,col,smoothstep(.12,.88,facing));
     col+=vec3(.42,.53,.56)*smoothstep(.16,.62,facing)*(1.-smoothstep(.76,.96,facing));
     col+=vec3(.11)*spec+vec3(.45,.56,.6)*rim;
   }else{
     if(change>.5){
       float val=max(col.r,max(col.g,col.b));float low=min(col.r,min(col.g,col.b));
       col=mix(tint*val,vec3(val),clamp(low*.72,0.,.75));
     }
     col*=.942+.10*L;col+=gloss*(.095*spec+.023*rim);
   }
   col+=.009*noise(local);
   gl_FragColor=vec4(clamp(col,0.,1.),amount);
 }`;
 const rgb=hex=>new T.Vector3(...hex.match(/../g).map(v=>parseInt(v,16)/255));
 function surface(palette,mode=0,gloss=1){
   const cols=palette.split(' ').map(rgb);
   const u={occlusion:{value:null},occlusionStrength:{value:1},mode:{value:mode},gloss:{value:gloss},change:{value:0},amount:{value:1},tint:{value:new T.Vector3()}};
   ['a','b','c','d'].forEach((k,i)=>u[k]={value:cols[i]||cols[0]});
   return new T.ShaderMaterial({uniforms:u,vertexShader:vertex,fragmentShader:fragment,side:T.DoubleSide});
 }
 // Render the outward shell only. Depth occlusion prevents the rear faces bleeding
 // through during fades. Each physical part has indexed material ranges.
 function solid(root,name,channel,vertices,faces){
   let verts=[],uv=[],mats=[];const geo=new T.BufferGeometry(),V=vertices.map(point);
   const centre=V.reduce((s,p)=>s.add(p),new T.Vector3()).divideScalar(V.length);
   for(let [ids,color,mode,gloss] of faces){
     const coords=ids.length===4?[[0,0],[1,0],[1,1],[0,1]]:[[.5,0],[1,1],[0,1]];
     let first=verts.length/3;
     for(let j=1;j<ids.length-1;j++){
       let tri=[0,j,j+1], [p,q,r]=tri.map(k=>V[ids[k]]);
       if(q.clone().sub(p).cross(r.clone().sub(p)).dot(p.clone().sub(centre))<0)tri.reverse();
       for(let k of tri){verts.push(...V[ids[k]].toArray());uv.push(...coords[k])}
     }
     geo.addGroup(first,verts.length/3-first,mats.length);
     let mat=surface(color,mode,gloss);mat.side=T.FrontSide;mats.push(mat)
   }
   geo.setAttribute('position',new T.Float32BufferAttribute(verts,3));
   geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));geo.computeVertexNormals();
   let mesh=new T.Mesh(geo,mats);mesh.name=name;mesh.userData.channel=channel;root.add(mesh);
   return mesh
 }
 function box(root,name,channel,points,front,right,top,left,back,below){
   return solid(root,name,channel,points,[
    [[0,1,5,4],...front],[[1,2,6,5],...right],[[3,2,1,0],...top],[[3,0,4,7],...(left||right)],
    [[2,3,7,6],...(back||front)],[[4,5,6,7],...(below||['19171d'])]])
 }
 function roof(root,v,close){
   solid(root,'Crown',0,v,[
    [[8,1,0],close?'860009 c0000b e30015 c5000d':'c00114 b20010 f11524 d30318',close?9:1],
    [[8,2,1],'b4010c 830011 d40316 9f0011',2],
    [[8,3,2],'a40311 b8001a cd0e1d 970012',1],[[8,0,3],'a2000d d50618 e01624 b4000e',1],
    [[0,1,5,4],'b8000b 950008 8d000a 700009'],[[1,2,6,5],'860009 840014 5e0007 580007'],
    [[2,3,7,6],'8d000b'],[[3,0,4,7],'95000e'],[[4,5,6,7],'620000 420002 230000 170209']])
 }
 function house(root,count){
   roof(root,[[117,487,57],[426,457,148],[500,479,12],[218,504,-79],
     [117,500,57],[426,471,148],[500,492,12],[218,515,-79],[310,339,38]],false);
   for(let k=0;k<count;k++){
     const fraction=k/(count-1),i=Math.round(3*fraction);
     const w=47+12*fraction+14*(4-count),x=count===4?[157,232,310,395][i]:157+(321-w-23)*fraction;
     const y=537-12*fraction,t=640+5*fraction,z=12+69*fraction,b=z-69,X=x+w+23;
     let obj=box(root,'Pillar '+(k+1),1,[[x,y,z-11],[x+w,y-5,z],[X,y+1,b],[x+24,y+6,b-11],
        [x,t,z-11],[x+w,t+1,z],[X,t-2,b],[x+24,t-2,b-11]],
       [['1a65e2 0d4ccb 0a54c8 0644bc','175dd9 0a48c7 0954cf 0c43b6','105cd5 0a4cca 0d4bcd 0945bd','1054c8 0846c4 0c4cc6 0a3fb2'][i],3],
       ['09266d 061747 082467 021138',0,.2],['488bef']);
     obj.userData.order=k
   }
   box(root,'Foundation',2,[[121,674,30],[442,690,124],[503,665,-10],[215,657,-104],
     [121,743,30],[442,772,124],[503,736,-10],[215,720,-104]],
     ['a39e9d 6f6b6b 787575 525054',6,.2],['4c4948 2c2c2e 333334 1a191d',6,0],
     ['827f80 757273 ffffff e1dfdf',7,0]);
 }
 function digitPath(n){
   const p=new T.Shape();
   function ring(shape,x,y,w,h,r){
     shape.moveTo(x,y+r);shape.bezierCurveTo(x,y-r/3,x+w,y-r/3,x+w,y+r);
     shape.lineTo(x+w,y+h-r);shape.bezierCurveTo(x+w,y+h+r/3,x,y+h+r/3,x,y+h-r);
     shape.closePath()
   }
   if(n===0){
     ring(p,0,0,54,255,47);const hole=new T.Path();ring(hole,15,23,24,209,25);p.holes.push(hole)
   }else if(n===1){
     p.moveTo(0,22);p.quadraticCurveTo(14,16,18,0);p.lineTo(31,1);p.lineTo(31,239);
     p.lineTo(16,240);p.lineTo(16,34);p.lineTo(0,41);p.closePath()
   }else if(n===2){
     p.moveTo(0,49);p.lineTo(0,34);p.bezierCurveTo(0,-14,43,-10,43,34);
     p.bezierCurveTo(43,73,23,120,15,224);p.lineTo(43,222);p.lineTo(43,242);
     p.lineTo(0,246);p.bezierCurveTo(0,157,28,89,28,38);p.bezierCurveTo(28,16,15,16,15,36);
     p.lineTo(15,50);p.closePath()
   }else if(n===3){
     p.moveTo(0,48);p.lineTo(0,35);p.bezierCurveTo(0,-14,42,-10,42,34);
     p.lineTo(42,67);p.quadraticCurveTo(42,91,28,98);p.quadraticCurveTo(42,104,42,130);
     p.lineTo(42,211);p.bezierCurveTo(42,267,0,266,0,211);p.lineTo(0,171);p.lineTo(13,171);
     p.lineTo(13,211);p.bezierCurveTo(13,231,29,232,29,211);p.lineTo(29,131);
     p.quadraticCurveTo(29,110,15,110);p.lineTo(15,87);p.quadraticCurveTo(29,89,29,67);
     p.lineTo(29,36);p.bezierCurveTo(29,15,14,15,14,36);p.lineTo(14,48);p.closePath()
   }else if(n===4){
     [[0,158],[23,0],[38,1],[38,158],[45,158],[45,182],[38,182],[38,239],[24,240],[24,183],[0,185]].forEach(([x,y],j)=>j?p.lineTo(x,y):p.moveTo(x,y));
     p.closePath();const hole=new T.Path();hole.moveTo(10,162);hole.lineTo(26,47);hole.lineTo(26,161);hole.closePath();p.holes.push(hole)
   }else throw Error('Missing digit profile '+n);
   return p
 }
 function numeral(root,n,x,y,ctx,index){
   let shape=digitPath(n);
   const mesh=new T.ExtrudeGeometry(shape,{depth:10,steps:1,bevelEnabled:true,bevelSegments:5,bevelSize:2.05,bevelThickness:2.2,curveSegments:20});
   mesh.computeBoundingBox();
   const bounds=mesh.boundingBox,sz=bounds.getSize(new T.Vector3()),pos=mesh.attributes.position,uv=mesh.attributes.uv;
   for(let i=0;i<pos.count;i++){
     let u=pos.getX(i),v=pos.getY(i),z=pos.getZ(i);
     uv.setXY(i,(u-bounds.min.x)/sz.x,(v-bounds.min.y)/sz.y);
     let screen=x+u+.36*z;
     let q=world(screen,y+v,80-(screen-70)*.62+z+2);
     pos.setXYZ(i,q.x,q.y,q.z)
   }
   // Screen-space Y points downwards. Reverse winding once after reflection.
   for(let i=0;i<pos.count;i+=3){
     const p=new T.Vector3().fromBufferAttribute(pos,i),q=new T.Vector3().fromBufferAttribute(pos,i+2);
     pos.setXYZ(i,...q.toArray());pos.setXYZ(i+2,...p.toArray());
     const t=uv.getX(i),s=uv.getY(i);uv.setXY(i,uv.getX(i+2),uv.getY(i+2));uv.setXY(i+2,t,s);
   }
   mesh.computeVertexNormals();mesh.computeBoundingBox();mesh.computeBoundingSphere();
   const obj=new T.Mesh(mesh,surface('a4cafe',10));obj.name='Numeral '+n;obj.userData.channel=3;obj.userData.order=index;root.add(obj);
   ctx.save();ctx.beginPath();
   for(let path of [shape,...shape.holes]){
     path.getPoints(36).forEach((p,i)=>{
       const U=(x+p.x-70)/130;
       const V=(y+p.y-103-40*U)/(650-77*U);
       if(i===0)ctx.moveTo(U*260,V*1300);else ctx.lineTo(U*260,V*1300)
     });ctx.closePath()
   }
   ctx.shadowColor='#010616';ctx.shadowOffsetX=-7;ctx.shadowOffsetY=25;ctx.shadowBlur=26;ctx.fill('evenodd');ctx.restore()
 }
 function chapter(root,number){
   const cv=document.createElement('canvas');cv.width=260;cv.height=1300;
   const ctx=cv.getContext('2d');ctx.fillStyle='#000';
   numeral(root,0,82,256,ctx,0);
   numeral(root,number,number===1?149:number===4?143:144,262,ctx,1);
   const shadow=new T.CanvasTexture(cv);shadow.flipY=false;
   const column=box(root,'Monolith',1,[[70,103,80],[200,143,-1],[48,174,-140],[-106,141,-59],
      [70,753,80],[200,716,-1],[48,679,-140],[-106,708,-59]],
      ['056ff5 04389b 033db8 033087',4],['06143f'],['043c99'],['000822 041c60 010b24 041747',5],['061443']);
   column.material[0].uniforms.occlusion.value=shadow;
   box(root,'Plinth',2,[[-126,843,173],[297,707,-13],[82,660,-197],[-283,723,-12],
       [-126,983,173],[297,806,-13],[82,740,-197],[-283,830,-12]],
     ['70717c 707481 2b303a 30343e',6,.25],['232932'],['888c98 c7cdd5 717984 d9dfe7',8,0]);
   roof(root,[[-191,-24,201],[229,128,2],[61,181,-184],[-310,47,12],
     [-191,22,201],[229,139,2],[61,192,-184],[-310,86,12],[17,-99,25]],true);
 }
 function build(n,count){
   const scene=new T.Scene(),pivot=new T.Group(),root=new T.Group();scene.add(pivot);pivot.add(root);
   if(n)chapter(root,n);else house(root,count);
   const center=new T.Box3().setFromObject(root).getCenter(new T.Vector3());
   root.position.copy(center).negate();pivot.position.copy(center);
   return {scene,root,pivot,center}
 }
 // Calibrated diffuse studio lighting. A tensor-product cubic spline describes
 // the floor and cyc. Control points are fitted only on unobstructed background.
 const studioLight=[{"x":[0,108,216,324,432,540],"y":[0,150,320,480,620,684,720,776,812,872,960],"c":[[[14.79,14.44,16.35],[16.27,13.34,16.53],[15.12,15.63,17.53],[15.49,20.78,20.72],[17.26,21.35,22.09],[17.55,21.95,22.3],[16.3,20.44,20.58],[13.67,17.61,17.85]],[[13.59,13.93,16.39],[15.42,15.72,17.41],[19.53,23.11,23.2],[24.01,28.24,30.58],[25.82,28.48,32.3],[22.97,26.34,29.12],[18.6,22.45,24.98],[15.51,19.71,21.09]],[[13.62,18.52,18.34],[18.76,24.2,24.03],[19.66,23.51,25.81],[21.28,24.62,27.37],[30.25,36.23,38.99],[28.63,33.66,36.91],[24.73,28.16,31.25],[22.62,26.16,29.21]],[[20.32,24.28,26.39],[25.13,28.44,31.6],[34.7,38.28,41.9],[87.15,95.05,100.08],[120.23,127.48,134.75],[76.42,83.96,90.81],[47.09,53.11,56.78],[36.12,40.67,44.5]],[[28.03,31.81,35.07],[35.05,39.08,42.5],[64.25,70.67,73.63],[124.02,133.74,140.07],[138.61,143.62,152.31],[93.84,97.74,103.05],[59.95,64.45,68.01],[42.87,48.01,52.15]],[[32.28,36.54,38.97],[37.99,43.04,46.6],[58.76,63.35,67.54],[83.1,88.59,92.23],[82.15,88.93,93.52],[61.05,67.7,70.6],[43.85,48.56,52.77],[35.02,40.09,44.19]],[[34.81,39.36,42.03],[38.89,43.52,46.94],[52.59,57.67,61.26],[63.9,68.44,72.35],[63.97,67.75,71.62],[55.63,59.8,63.42],[46.25,50.7,54.73],[39.8,44.73,48.66]],[[59.2,65.04,70.05],[69.11,75.29,80.64],[84.83,92.65,97.34],[93.28,101.16,107.6],[93.48,101.24,107.97],[83.89,91.22,97.19],[71.26,78.55,82.25],[60.14,68.47,71.02]],[[82.49,89.55,95.78],[102.01,109.85,116.97],[130.06,137.48,144.13],[143.33,149.9,155.82],[136.12,143.05,148.73],[108.85,116.33,123.01],[82.91,90.44,97.32],[67.41,75.33,80.01]],[[68.01,72.51,76.92],[76.76,81.79,86.45],[93.28,99.2,104.52],[102.63,110.22,116.85],[99.21,106.26,112.62],[80.25,85.99,91.19],[64.16,68.86,74.44],[55.31,60.25,64.15]],[[50.78,55.93,59.77],[58.11,62.85,66.43],[66.82,70.75,74.08],[72.16,76.92,80.2],[70.98,75.22,78.56],[60.75,64.89,68.18],[50.76,55.76,59.25],[44.05,48.76,52.47]],[[41.0,46.04,49.47],[46.42,51.9,55.68],[54.18,59.47,63.51],[58.9,63.87,67.94],[56.81,61.85,66.06],[48.44,53.85,57.59],[39.6,45.36,48.18],[34.57,38.53,41.55]],[[36.67,40.13,42.73],[38.99,42.76,45.13],[46.22,51.03,54.24],[49.94,55.05,59.35],[48.12,53.19,56.91],[42.75,47.41,50.49],[34.88,39.18,41.89],[29.07,32.4,35.24]]]},{"x":[0,180,264,336,432,540],"y":[0,90,178,300,436,530,633,701,745,781,814,854,913,960],"c":[[[13.67,17.69,19.59],[13.62,18.44,22.29],[16.35,21.97,28.07],[21.71,27.83,35.69],[19.35,25.63,33.19],[11.9,18.95,26.6],[9.01,16.44,24.94],[8.17,14.98,22.42]],[[40.47,46.63,54.5],[37.97,45.24,53.36],[30.16,38.11,46.15],[19.77,27.73,35.86],[22.68,30.32,39.05],[19.35,25.62,33.59],[11.62,18.31,26.62],[7.92,15.29,21.41]],[[63.4,71.38,84.77],[64.19,73.81,86.99],[57.76,67.95,79.54],[32.07,40.84,48.97],[19.57,30.02,39.08],[19.76,27.81,36.45],[12.63,18.41,26.19],[9.51,16.85,24.3]],[[80.66,89.78,107.46],[83.01,94.0,112.44],[85.83,98.02,116.11],[63.87,71.74,84.38],[29.3,36.98,45.87],[20.89,31.5,40.12],[15.12,22.37,30.52],[11.01,17.52,25.5]],[[92.59,102.22,122.53],[86.39,96.25,117.93],[68.68,78.23,99.37],[40.81,51.52,64.97],[33.42,41.17,52.33],[23.7,32.98,43.08],[17.7,26.17,34.85],[14.49,20.72,28.55]],[[92.64,102.15,122.63],[91.75,101.62,123.84],[76.66,85.43,106.27],[41.39,50.24,60.21],[30.27,38.36,47.29],[25.2,34.28,44.24],[18.9,27.31,35.58],[15.95,22.05,30.17]],[[78.31,86.84,104.59],[94.73,106.29,126.13],[107.81,122.38,142.6],[84.62,97.31,112.63],[44.89,53.19,63.22],[29.28,38.6,47.11],[22.57,31.24,40.27],[17.8,25.45,33.13]],[[53.96,61.07,74.2],[74.95,85.4,100.81],[84.83,97.48,114.12],[68.08,78.69,93.63],[47.75,55.75,66.2],[33.13,42.11,51.2],[25.98,35.49,45.08],[20.22,29.62,37.78]],[[20.95,26.02,33.94],[43.17,50.62,61.02],[60.81,69.62,81.86],[67.43,76.36,88.22],[53.43,62.48,71.58],[34.26,42.79,50.86],[35.24,44.09,52.93],[31.26,40.39,49.54]],[[-12.51,-9.75,-6.33],[9.84,14.59,20.45],[41.68,48.76,57.93],[91.35,101.58,115.87],[111.79,122.75,139.74],[69.53,78.45,90.1],[51.38,59.53,69.07],[45.73,53.44,64.28]],[[-35.35,-34.14,-33.27],[-16.71,-13.64,-10.7],[6.74,11.96,17.45],[40.43,47.85,57.13],[82.07,90.48,104.8],[89.64,98.88,114.03],[73.69,84.02,96.02],[59.89,69.24,78.97]],[[-44.97,-44.13,-43.7],[-27.73,-25.17,-22.98],[-11.38,-7.04,-3.27],[6.29,12.48,17.78],[37.3,45.72,52.87],[66.58,74.61,85.03],[70.27,79.01,90.28],[61.39,71.45,81.23]],[[-40.74,-39.03,-37.37],[-13.82,-10.16,-6.41],[25.79,31.77,38.46],[81.22,89.32,100.2],[102.91,111.18,123.34],[80.33,88.15,99.45],[62.0,70.06,80.34],[52.77,61.7,70.92]],[[-17.64,-13.9,-9.62],[26.48,32.7,39.56],[77.55,86.65,96.26],[96.14,104.96,116.0],[70.7,79.93,88.01],[54.63,64.36,72.17],[49.72,58.54,67.12],[45.01,53.96,62.73]],[[14.27,20.31,27.0],[51.17,58.64,67.99],[70.42,80.22,89.53],[54.34,63.25,71.69],[46.42,56.39,64.58],[47.04,55.34,64.94],[43.42,48.89,59.65],[35.99,43.42,53.22]],[[33.8,41.06,47.92],[46.34,53.68,63.52],[45.91,53.38,63.47],[43.55,47.9,58.83],[45.74,51.49,62.17],[42.85,50.04,60.06],[38.13,44.37,54.55],[30.97,38.03,47.91]]]}];
 function basisAt(knots,l){
   const t=[knots[0],knots[0],knots[0],...knots,...Array(3).fill(knots.at(-1))];
   let b=t.slice(1).map((v,i)=>Number(t[i]<=l&&l<v));
   for(let k=1;k<=3;k++){
     b=b.slice(1).map((_,i)=>(l-t[i])/(t[i+k]-t[i]||1)*b[i]+(t[i+k+1]-l)/(t[i+k+1]-t[i+1]||1)*b[i+1]);
   }
   return b.map((w,i)=>[w,i]).filter(v=>v[0]>0)
 }
 function backdrop(detail){
   const cv=document.createElement('canvas');cv.width=W;cv.height=H;
   const c=cv.getContext('2d'),img=c.createImageData(W,H),g=studioLight[detail];
   const X=Array.from({length:W},(_,x)=>basisAt(g.x,x));
   let s=5123,offset=0;
   for(let y=0;y<H;y++){
     const Y=basisAt(g.y,y);
     const bands=g.c[0].map((_,j)=>[0,1,2].map(k=>Y.reduce((sum,[w,i])=>sum+w*g.c[i][j][k],0)));
     for(let x=0;x<W;x++){
       s=(Math.imul(s,1664525)+1013904223)>>>0;
       const grain=3.45*(s/4294967296-.5);
       for(let k=0;k<3;k++){
         let value=grain;
         for(const [w,j] of X[x])value+=w*bands[j][k];
         img.data[offset++]=value;
       }
       img.data[offset++]=255;
     }
   }
   c.putImageData(img,0,0);return cv
 }
 const backs=[];
 function draw(c,n,values={},fades=[1,1,1],opt={}){
   if(!renderer){
     renderer=new T.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true,powerPreference:'low-power'});
     renderer.setSize(W,H,false);renderer.autoClear=true;renderer.setClearColor(0,0)
   }
   const {yaw=0,pitch=0,exploded=0,wire=false,viewer=false,scale=1,zoom=1}=opt;
   let key=JSON.stringify([n,values.roofTint,values.pierTint,values.baseTint,fades,opt]);
   let ix=n?1:0;
   if(!backs[ix])backs[ix]=backdrop(ix);
   c.save();c.translate(270*(1-zoom),480*(1-zoom));c.scale(zoom,zoom);
   if(viewer)c.clearRect(0,0,H,H);else c.drawImage(backs[ix],0,0);
   if(!viewer&&n){c.save();c.globalAlpha=.51;c.strokeStyle="#0b1019";c.shadowColor="#090e14";c.shadowBlur=12;c.lineWidth=3;c.beginPath();c.moveTo(-6,935);c.lineTo(297,806);c.stroke();c.restore()}
   if(!viewer&&!n){
     c.save();c.globalAlpha=fades[2]*.95;c.fillStyle='#090a0e';c.shadowColor='#03040a';c.shadowBlur=3;
     c.beginPath();c.moveTo(121,743);c.lineTo(442,772);c.lineTo(503,752);c.lineTo(503,736);c.lineTo(442,770);c.lineTo(121,741);c.fill();c.restore()
   }
   c.restore();
   if(previous!==key){
     const width=viewer?H:W;
     if(renderer.domElement.width!==width)renderer.setSize(width,H,false);
     camera.zoom=zoom;camera.aspect=width/H;camera.updateProjectionMatrix();
     const id=n||-opt.count;
     if(!cache.has(id))cache.set(id,build(n,opt.count));
     const {scene,root,pivot,center}=cache.get(id);
     pivot.position.copy(viewer?new T.Vector3():center);pivot.rotation.set(pitch,yaw,0,'YXZ');
     pivot.scale.setScalar(viewer?scale*(n?.69:1.37):1);
     for(let mesh of root.children){
       const {channel,order}=mesh.userData;
       const alpha=channel===1 && !n && opt.focus!=null && order!==opt.focus ? .25 : fades[channel]??1;
       mesh.visible=alpha>.0001;
       mesh.position.set(0,0,0);
       if(channel===0)mesh.position.y=exploded*90;
       if(channel===1&&!n)mesh.position.x=exploded*(order-1.5)*37;
       if(channel===2)mesh.position.y=-exploded*90;
       if(channel===3){mesh.position.z=exploded*120;mesh.position.x=exploded*(order?.5:-.5)*64}
       const tint=[values.roofTint,values.pierTint,values.baseTint][channel];
       for(let mat of [mesh.material].flat()){
         if(mat.transparent!==(alpha<1)||mat.wireframe!==wire){
           mat.transparent=alpha<1;mat.wireframe=wire;mat.needsUpdate=true;
           mat.forceSinglePass=true
         }
         mat.uniforms.amount.value=alpha;mat.uniforms.change.value=/^#[0-9a-f]{6}$/i.test(tint)?1:0;
         if(mat.uniforms.change.value)mat.uniforms.tint.value.copy(rgb(tint.slice(1)))
         mat.uniforms.occlusionStrength.value=exploded?0:1;
       }
     }
     renderer.render(scene,camera);previous=key
   }
   c.drawImage(renderer.domElement,0,0);
   return n?0:cache.get(-opt.count).root.children.filter(m=>m.visible&&m.name.startsWith('Pillar ')).length
 }
 return {draw,build}
})();
