// Render the site's own share templates without storing user judgments or weekly counts.
const fs=require('node:fs'),path=require('node:path');
const {execFileSync}=require('node:child_process');
const {createCanvas,GlobalFonts}=require('@napi-rs/canvas');
const sharp=require('sharp');
const base=path.resolve(__dirname,'..');
const data=JSON.parse(execFileSync(process.env.PYTHON||'python',['-B','-X','utf8','-c',`
import server, json, view_directory as vd
site=server.PLATES
jobs={}
for slug,d in site['devices'].items():
    for p in d['plates']:
        if p.get('model'):
            jobs[vd.model_cover(slug,p['model'])]=[d['kind'],p['name'],p['model'],d['licence']]
for slug,label in vd.topics(site).items():
    jobs['topic-'+slug]=['기기 분류',label,'허가 정보와 AI 질문','의료기기 찾기']
print(json.dumps(jobs))
`],{cwd:base,encoding:'utf8'}));
data.directory=['의료 AI 연구','기기와 질문 찾기','모델명과 허가번호','기기별 관찰 기록'];
data.continuity=['의료 AI 연구','이름이 바뀐 기기','4주 기록 잇기','관찰 기록 검토'];
data['scope-check']=['의료 AI 연구','질문과 AI를 고정해도','4주가 이어질까요?','모델별 검산'];
data.trial=['의료 AI 연구','3주 내내 보인 기기','4주째도 나올까요?','한 주 가리고 검산'];
if(!GlobalFonts.registerFromPath(path.join(base,'static','pretendard.woff2'),'Plate')) throw Error('missing font');
async function render(){
let largest=0;
for(const [key,[kind,name,model,licence]] of Object.entries(data)){
  if(process.argv[2] && key!==process.argv[2]) continue;
  const c=createCanvas(1200,630),x=c.getContext('2d');
  const ink='#112f37',accent='#00645e',warm='#ad3d21';
  function box(a,b,w,h,color){x.fillStyle=color;x.fillRect(a,b,w,h)}
  function type(text,left,y,em,maxWidth,color,weight=700){
    for(let sz=em;sz>=20;sz-=1) {
      x.font=weight+' '+sz+'px Plate';
      if(x.measureText(text).width<=maxWidth) {x.fillStyle=color;x.fillText(text,left,y);return;}
    }
    throw Error('too long '+key);
  }
  box(0,0,1200,630,'#f4f6f4');
  box(68,58,44,44,warm);box(82,72,44,44,accent);box(82,72,30,30,ink);
  box(88,80,18,3,'white');box(88,89,18,3,'white');
  type('한 기기, 두 이름',148,101,38,470,ink,800);
  x.textAlign='right';type(kind,1132,101,34,495,accent,600);x.textAlign='left';
  box(68,155,1064,4,ink);
  type(name,67,292,83,1060,ink,800);
  type(model,67,422,103,1060,accent,800);
  box(68,486,1064,2,'#9db7b0');
  type(licence,68,563,39,740,ink,700);
  for(let i=0;i<4;i++){box(895+62*i,527,48,37,accent);box(898+62*i,530,42,31,'#f4f6f4')}
  const file=await sharp(c.toBuffer('image/png')).png({palette:true,colours:96,dither:0,compressionLevel:9}).toBuffer();
  largest=Math.max(largest,file.length);
  fs.writeFileSync(path.join(base,'static','og-'+key+'.png'),file);
}
console.log(Object.keys(data).length+' previews. Largest file '+largest+' bytes.');
}
render().catch(e=>{console.error(e);process.exitCode=1;});
