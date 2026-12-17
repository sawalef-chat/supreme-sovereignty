from pathlib import Path
import re, sys
p=Path(sys.argv[1])
s=p.read_text(encoding='utf-8')
if 'NABD_CITY_RENDERER_V12' in s:
    raise SystemExit('renderer already upgraded')

def replace_once(old,new,label):
    global s
    if old not in s:
        raise SystemExit(f'patch failed: cannot find {label}')
    s=s.replace(old,new,1)

# iPhone-first quality defaults: cap pixel ratio and avoid costly full-scene shadows in auto/balanced.
replace_once("let selectedQuality='auto',effectiveQuality='balanced',currentPixel=Math.min(devicePixelRatio,isMobile?1.12:1.5),autoMinPixel=isMobile?.82:1.0,autoMaxPixel=isMobile?1.22:1.5,adaptiveSamples=0,adaptiveTotal=0,lastAdaptiveTime=0,slowWindows=0,fastWindows=0;",
"let selectedQuality='auto',effectiveQuality='balanced',currentPixel=Math.min(devicePixelRatio,isMobile?1.0:1.5),autoMinPixel=isMobile?.72:1.0,autoMaxPixel=isMobile?1.05:1.5,adaptiveSamples=0,adaptiveTotal=0,lastAdaptiveTime=0,slowWindows=0,fastWindows=0;",
"mobile quality limits")
replace_once("economy:{pixel:isMobile?.82:1.0,shadows:false,shadowSize:512,soft:false},\n balanced:{pixel:isMobile?1.12:1.35,shadows:true,shadowSize:isMobile?1024:1536,soft:false},\n high:{pixel:isMobile?1.35:1.7,shadows:true,shadowSize:isMobile?1536:2048,soft:!isMobile}",
"economy:{pixel:isMobile?.72:1.0,shadows:false,shadowSize:512,soft:false},\n balanced:{pixel:isMobile?1.0:1.35,shadows:!isMobile,shadowSize:isMobile?512:1536,soft:false},\n high:{pixel:isMobile?1.16:1.7,shadows:true,shadowSize:isMobile?1024:2048,soft:!isMobile}",
"quality presets")
replace_once("else if(fastWindows>=4&&!renderer.shadowMap.enabled){", "else if(fastWindows>=4&&!renderer.shadowMap.enabled&&!isMobile){", "keep auto shadows disabled on iPhone")
replace_once("root.traverse(o=>{if(o.isMesh){o.castShadow=true;o.receiveShadow=true;}});models.set(id,wrap);",
"root.traverse(o=>{if(o.isMesh){o.castShadow=false;o.receiveShadow=false;}});models.set(id,wrap);",
"model shadow defaults")

# Replace the single-object helper with shared-geometry instancing for repeated static assets.
pat=r"function place\(parent,kind,name,x,z,foot,angle=0,height=0\)\{.*?\}\nconst list="
new_place=r'''function place(parent,kind,name,x,z,foot,angle=0,height=0){let proto=getModel(kind,name);if(!proto)return null;let o=proto.clone(true),sz=proto.userData.dim,scale=foot/Math.max(sz.x,sz.z,.001);o.scale.set(scale,height?height/Math.max(sz.y,.001):scale,scale);o.position.set(x,.025,z);o.rotation.y=angle;let canCast=!isMobile&&(kind==='commercial'||kind==='industrial'||kind==='suburban');o.traverse(q=>{if(q.isMesh){q.castShadow=canCast;q.receiveShadow=canCast;}});parent.add(o);return o;}
const instanceDefinitions=new Map(),instanceBatches=new Map(),instanceDummy=new T.Object3D();
function addInstance(parent,kind,name,x,z,foot,angle=0,height=0){if(parent!==world)return place(parent,kind,name,x,z,foot,angle,height);let proto=getModel(kind,name);if(!proto)return null;let id=kind+'/'+name,defs=instanceDefinitions.get(id);if(!defs){proto.updateMatrixWorld(true);defs=[];proto.traverse(o=>{if(o.isMesh)defs.push({geometry:o.geometry,material:o.material,matrix:o.matrixWorld.clone()});});instanceDefinitions.set(id,defs);}if(!defs.length)return null;let sz=proto.userData.dim,scale=foot/Math.max(sz.x,sz.z,.001);instanceDummy.position.set(x,.025,z);instanceDummy.rotation.set(0,angle,0);instanceDummy.scale.set(scale,height?height/Math.max(sz.y,.001):scale,scale);instanceDummy.updateMatrix();for(let i=0;i<defs.length;i++){let key=id+'#'+i,batch=instanceBatches.get(key);if(!batch){batch={...defs[i],matrices:[],castShadow:!isMobile&&(kind==='commercial'||kind==='suburban'||kind==='industrial')};instanceBatches.set(key,batch);}batch.matrices.push(instanceDummy.matrix.clone().multiply(defs[i].matrix));}return null;}
function flushInstances(){for(let batch of instanceBatches.values()){if(!batch.matrices.length)continue;let mesh=new T.InstancedMesh(batch.geometry,batch.material,batch.matrices.length);mesh.instanceMatrix.setUsage(T.StaticDrawUsage);for(let i=0;i<batch.matrices.length;i++)mesh.setMatrixAt(i,batch.matrices[i]);mesh.instanceMatrix.needsUpdate=true;mesh.castShadow=batch.castShadow;mesh.receiveShadow=batch.castShadow;mesh.frustumCulled=true;world.add(mesh);}instanceBatches.clear();}
const list='''
s,n=re.subn(pat,new_place,s,count=1,flags=re.S)
if n!=1: raise SystemExit('patch failed: place helper block')

# Replace building placement with original asset-pack details and invisible hit proxies.
pat=r"function building\(parent,t,d,x,z,i\)\{.*?function updateCamera\(\)\{"
new_building=r'''const pickMaterial=new T.MeshBasicMaterial({color:0x000000,transparent:true,opacity:0,depthWrite:false,colorWrite:false});
function registerPick(i,x,z,size,height=1){let g=new T.Group(),proxy=new T.Mesh(boxGeo,pickMaterial);g.position.set(x,0,z);proxy.position.y=.025+height/2;proxy.scale.set(size*.9,height,size*.9);g.add(proxy);g.userData.tile=i;world.add(g);pick.push(g);}
function building(parent,t,d,x,z,i){let size=d.size||1,st=d.style||'';box(world,x,0,z,size*.96,.025,size*.96,'#c4c4b3');let pickHeight=.95;
if(t.rem>0||t.b==='v5site'){box(world,x,.035,z,size*.8,.08,size*.8,'#b8a17d');for(let j of [-1,1])box(world,x+j*size*.3,.1,z,.045,.75,.045,'#dca02b');box(world,x,.82,z,size*.8,.04,.04,'#dca02b');pickHeight=1.1;}
else if(['park','plaza','eco','beach','corniche','marina','ferry','fish','cruise'].includes(st)){box(world,x,.035,z,size*.9,.025,size*.9,d.coast?'#e1c38b':'#8db66a');box(world,x,.06,z,size*.85,.012,.13,'#ded4b9');let trees=d.coast?['tree_palmDetailedTall','tree_palmDetailedShort','tree_palm']:['tree_detailed','tree_oak','tree_default','tree_fat'];for(let j=0;j<4;j++)addInstance(parent,'nature',choose(trees,i+j*13),x+(j%2-.5)*size*.62,z+(Math.floor(j/2)-.5)*size*.62,.34);if(d.coast)addInstance(parent,'watercraft',st==='cruise'?'ship-small':'boat-speed-a',x,z,.48);if(st==='beach'||st==='marina'){addInstance(parent,'commercial','detail-parasol-a',x-size*.24,z+size*.22,.22);addInstance(parent,'commercial','detail-parasol-b',x+size*.24,z-size*.22,.22);}for(let j=0;j<3;j++)addInstance(parent,'nature',choose(['plant_bushDetailed','plant_bushLarge','flower_yellowA','flower_redA'],i+j*17),x+(j-1)*size*.25,z-size*.34,.13);pickHeight=.18;}
else {let kind='commercial',pool=offices,height=0;if(['low','housing','guest'].includes(st)){kind='suburban';pool=houses;pickHeight=.95;}else if(['tower','office','hotel','lux','mid','shop','mall','culture','school','university','clinic','police','fire','stadium'].includes(st)){pool=(st==='tower'||st==='office'||st==='finance')?towers:offices;height=st==='tower'?2.7:st==='office'?1.7:st==='mid'?.85:st==='hotel'||st==='lux'?1.3:0;pickHeight=height||1.25;}else if(['solar','water','waterplant','desal','sewage','power','wind','factory','depot','busdepot','data','antenna','port'].includes(st)){kind='industrial';pool=factories;pickHeight=1.35;}
let chosen=choose(pool,i);addInstance(parent,kind,chosen,x,z,size*.82,Math.floor(rand(i,3)*4)*Math.PI/2,height?height*(1+.12*((t.level||1)-1)):0);
if(st==='clinic'||st==='hospital'){box(world,x,.04,z+size*.43,.25,.025,.09,'#b73535');box(world,x,.04,z+size*.43,.09,.026,.25,'#b73535');}
if(['shop','mall','hotel','office'].includes(st)){addInstance(parent,'commercial',size>1?'detail-awning-wide':'detail-awning',x,z+size*.38,.24);if(st==='mall')addInstance(parent,'commercial','detail-overhang-wide',x,z-size*.35,.24);}
if(['factory','logistics','power','water','solar','wind','antenna','port'].includes(st)){if(st==='solar'){addInstance(parent,'industrial','solar-panel-landscape',x-size*.22,z+size*.18,.34);addInstance(parent,'industrial','solar-panel-landscape',x+size*.22,z-size*.18,.34);}else if(st==='water'){addInstance(parent,'industrial','water-tower',x+size*.28,z-size*.2,.3);}else if(st==='wind'||st==='antenna'){addInstance(parent,'industrial','windmill-low',x+size*.24,z-size*.22,.32);}else if(st==='power'||st==='factory'||st==='logistics'){addInstance(parent,'industrial','chimney-small',x+size*.28,z-size*.2,.2);addInstance(parent,'industrial','detail-tank',x-size*.25,z+size*.2,.22);}else if(st==='port'){addInstance(parent,'watercraft','cargo-container-a',x+size*.25,z-size*.2,.28);}}
if(size>=1&&rand(i,8)>.22)addInstance(parent,'nature',choose(['tree_palmDetailedShort','tree_detailed','tree_oak','tree_default'],i+31),x-size*.41,z+size*.4,.23);
}
registerPick(i,x,z,size,pickHeight);}
function roadConnections(S,B,N,i){let x=i%N,z=Math.floor(i/N),out=[];for(let [dx,dz,name] of [[0,-1,'N'],[1,0,'E'],[0,1,'S'],[-1,0,'W']]){let nx=x+dx,nz=z+dz;if(b.inside(nx,nz)&&B[S.tiles[b.key(nx,nz)]?.b]?.road)out.push(name);}return out;}
function rotateQuarter(dir,q){let v={N:[0,-1],E:[1,0],S:[0,1],W:[-1,0]}[dir];for(let i=0;i<q;i++)v=[v[1],-v[0]];return Object.entries({N:[0,-1],E:[1,0],S:[0,1],W:[-1,0]}).find(([,p])=>p[0]===v[0]&&p[1]===v[1])[0];}
function roadShape(con){let set=new Set(con);if(con.length>=4)return ['road-crossroad',0];if(con.length===3){for(let q=0;q<4;q++)if(!set.has(rotateQuarter('N',q)))return ['road-intersection',q*Math.PI/2];return ['road-intersection',0];}if(con.length===2){let opposite=(set.has('N')&&set.has('S'))||(set.has('E')&&set.has('W'));if(opposite)return ['road-straight',set.has('E')?Math.PI/2:0];for(let q=0;q<4;q++){let base=new Set(['W','S'].map(d=>rotateQuarter(d,q)));if(base.size===set.size&&[...base].every(d=>set.has(d)))return ['road-bend',q*Math.PI/2];}return ['road-bend',0];}if(con.length===1){for(let q=0;q<4;q++)if(rotateQuarter('E',q)===con[0])return ['road-end',q*Math.PI/2];return ['road-straight',0];}return ['road-square',0];}
function rebuild(){let {S,B,N,layer}=b.state();if(!S)return;scene.remove(world);for(let g of terrainGeometries)g.dispose();terrainGeometries.length=0;boxBatches.clear();instanceBatches.clear();world=new T.Group();scene.add(world);pick=[];let sea=new T.Mesh(seaGeo,water);sea.rotation.x=-Math.PI/2;sea.position.set(N/2,-.13,N/2);world.add(sea);
for(let i=0;i<S.tiles.length;i++){let t=S.tiles[i],x=i%N+.5,z=Math.floor(i/N)+.5;if(t.terrain==='water')continue;tileMesh(world,x,z,t.terrain==='sand'?sand:grass);
if(t.b&&B[t.b]?.road){let con=roadConnections(S,B,N,i),[model,angle]=roadShape(con);addInstance(world,'roads',model,x,z,1,angle);if((i%7===0)||(t.b==='avenue'&&i%3===0)){let side=rand(i,22)>.5?1:-1;addInstance(world,'roads','light-curved',x+side*.39,z+(rand(i,23)-.5)*.24,.2,side<0?Math.PI:0);}if(con.length>=3&&i%2===0){addInstance(world,'roads','traffic-light',x+.34,z+.34,.15);addInstance(world,'roads','traffic-light',x-.34,z-.34,.15,Math.PI);}if(i%17===0)addInstance(world,'roads','road-sign-street',x+.36,z-.28,.18);if(i%23===0)addInstance(world,'roads','electricity-pole',x-.4,z+.22,.18);}
else if(t.b&&t.ref==null&&B[t.b]){let d=B[t.b],s=d.size||1;building(world,t,d,x+(s-1)/2,z+(s-1)/2,i);}
else if(!t.b&&t.tree){let trees=t.terrain==='sand'?['tree_palmDetailedTall','tree_palmDetailedShort','tree_palm']:['tree_detailed','tree_oak','tree_default','tree_fat','tree_pineTallA_detailed','tree_pineTallB_detailed'];addInstance(world,'nature',choose(trees,i),x,z,.42+rand(i,2)*.16);}
else if(!t.b&&t.terrain==='sand'&&rand(i,1)>.78)addInstance(world,'nature','tree_palmDetailedTall',x,z,.38);
if(layer!=='normal'){let col=b.overlay(i,t);if(col)box(world,x,.047,z,.93,.009,.93,col.slice(0,7));}}
flushTerrain();flushBoxes();flushInstances();}
function updateCamera(){'''
s,n=re.subn(pat,new_building,s,count=1,flags=re.S)
if n!=1: raise SystemExit('patch failed: building/rebuild block')

# Reduce animated vehicle count on iPhone and add more vehicle variety.
replace_once("let count=Math.min(people.length,32);while(cars.length<count){let c=place(moving,'cars',choose(['sedan','suv','taxi'],cars.length),0,0,.20);",
"let count=Math.min(people.length,isMobile?18:32);while(cars.length<count){let c=place(moving,'cars',choose(['sedan','suv','taxi','van','delivery-flat','hatchback-sports'],cars.length),0,0,.20);",
"mobile traffic budget")

s='// NABD_CITY_RENDERER_V12\n'+s
p.write_text(s,encoding='utf-8')
print('patched',p,'bytes',len(s),'lines',s.count('\n')+1)
