import * as T from 'three'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'

const el = id => document.getElementById(id)
const scene = new T.Scene()
const camera = new T.PerspectiveCamera(32, 1, 5, 9000)
camera.up.set(0,0,1)
const layers = {
  'Kapaklar':['Cover','Rim','Bridge'],
  'Tabla':['Deck','Grip'],
  'Kablolama':['Feed','Power','Signal','Terminals','Branch'],
  'Kaldırma':['Rod','Bushing','Flange','Ram','ScrewCase','LiftGear','LiftDrive','Sill','Cheek'],
  'Batarya':['Cell','Tray','Clamp'],
  'Tahrik':['Wheel','Motor','Bearing','Shaft','Gear','Truck','Pad'],
  'Elektronik':['MCU','IPC','Scan','DCDC','Marker','BMS','IO','Driver','LiftCtrl','Fuse'],
  'Şasi':[]
}
const layer = key => Object.keys(layers).find(name=>layers[name].includes(key)) ?? 'Şasi'
let renderer, controls
const stage = el('stage')
const inputs = {}
for(const name of Object.keys(layers)){
  const label=document.createElement('label')
  const input=document.createElement('input')
  input.type='checkbox'
  inputs[name]=input
  label.append(input,name)
  el('layers').append(label)
  input.onchange=()=>{ el('part').value=''; refresh() }
}
const items=window.ssdriveParts
const meshes=[]
const select=el('part')
select.add(new Option('Montajı incele',''))
for (const [index,p] of items.entries()){
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.Float32BufferAttribute(p.v,3))
  geo.setIndex(p.f)
  geo.computeVertexNormals()
  const mat=new T.MeshStandardMaterial({color:'#'+p.color,flatShading:true,roughness:.58,metalness:.22,side:T.DoubleSide})
  const mesh=new T.Mesh(geo,mat)
  mesh.userData={index,group:layer(p.key)}
  scene.add(mesh)
  meshes.push(mesh)
  select.add(new Option(String(index+1).padStart(3,'0')+' · '+p.name,index))
}
function paint(){ if(renderer) renderer.render(scene,camera) }
function refresh(){
  const stroke=Number(el('stroke').value)
  const idx=select.value===''?-1:Number(select.value)
  el('travel').textContent=stroke+' mm'
  el('height').textContent=225+stroke+' mm'
  el('engage').textContent=Math.min(78,115-stroke)+' mm'
  for(const [i,mesh] of meshes.entries()){
    const p=items[i], mat=mesh.material
    mesh.position.z=p.moving?stroke-55:0
    mesh.visible=inputs[mesh.userData.group].checked
    mat.emissive.setHex(i===idx?0xe04c08:0)
    mat.transparent=idx!==-1 && idx!==i
    mat.depthWrite=!mat.transparent
    mat.opacity=mat.transparent?.14:1
  }
  const p=items[idx]
  if(p){
    const [x,y,z]=p.xyz
    el('detail').innerHTML='<h2>'+p.name+'</h2><dl><dt>Merkez</dt><dd>'+[x,y,z+(p.moving?stroke:0)].map(n=>+n.toFixed(2)).join(' / ')+'</dd><dt>Ölçü</dt><dd>'+p.size+'</dd><dt>Birim kütle</dt><dd>'+(p.kg?p.kg+' kg':'Ayrılmış alan')+'</dd></dl>'
  }else{
    el('detail').innerHTML='<h2>'+meshes.filter(m=>m.visible).length+' / '+items.length+' katı görünür</h2><small>Bir parçayı seçince diğerleri saydamlaşır. Hareketli milleri görmek için tabla ve kapakları gizleyebilirsin.</small>'
  }
  paint()
}
function choose(){
  if(select.value!=='') inputs[meshes[select.value].userData.group].checked=true
  refresh()
}
select.onchange=choose
el('stroke').oninput=refresh
function view(x,y,z){
  if(!controls) return
  controls.target.set(0,0,101)
  const distance=1300/Math.min(1,camera.aspect/1.85)
  camera.position.set(x,y,z).setLength(distance).add(controls.target)
  controls.update()
  paint()
}
function show(all){
  for(const [key,input] of Object.entries(inputs))input.checked=all || !['Kapaklar','Tabla','Kablolama'].includes(key)
  select.value=''
  refresh()
}
el('inside').onclick=()=>show(false)
el('full').onclick=()=>show(true)
el('top').onclick=()=>view(0,-.0001,1)
el('side').onclick=()=>view(0,-1,0)
el('home').onclick=()=>{ el('stroke').value=55; show(false); view(.65,-1,1.18) }
show(false)
function start(){
  renderer=new T.WebGLRenderer({antialias:true})
  renderer.setPixelRatio(Math.min(2,window.devicePixelRatio))
  renderer.setClearColor(0xdfe6ee)
  const canvas=renderer.domElement
  stage.prepend(canvas)
  el('fallback').remove()
  el('help').textContent='Döndürmek için sürükle · Yakınlaştırmak için kaydır · Seçmek için dokun'
  controls=new OrbitControls(camera,canvas)
  controls.minDistance=290
  controls.maxDistance=5200
  controls.addEventListener('change',paint)
  scene.add(new T.HemisphereLight(0xffffff,0xb7c8db,2.1))
  for(const [x,y,z,intensity] of [[1,-2,4,2.4],[-3,2,1,1.4]]){
    const light=new T.DirectionalLight(0xffffff,intensity)
    light.position.set(x,y,z)
    scene.add(light)
  }
  const ray=new T.Raycaster()
  let down
  canvas.addEventListener('pointerdown',e=>{down=[e.clientX,e.clientY]})
  canvas.addEventListener('pointerup',e=>{
    if(!down || Math.hypot(e.clientX-down[0],e.clientY-down[1])>5)return
    const rect=canvas.getBoundingClientRect()
    ray.setFromCamera({x:2*(e.clientX-rect.left)/rect.width-1,y:1-2*(e.clientY-rect.top)/rect.height},camera)
    const pick=ray.intersectObjects(meshes.filter(m=>m.visible))[0]
    select.value=pick?String(pick.object.userData.index):''
    choose()
  })
  new ResizeObserver(()=>{
    camera.aspect=stage.clientWidth/stage.clientHeight
    camera.updateProjectionMatrix()
    renderer.setSize(stage.clientWidth,stage.clientHeight,false)
    view(.65,-1,1.18)
  }).observe(stage)
}
try {start()} catch(e){
  el('help').textContent='WebGL 2 kullanılamıyor. Sabit görünüm ve parça listesi açık.'
  console.warn(e)
}
