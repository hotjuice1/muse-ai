<script setup>
import {ref,computed} from 'vue'
import {Heart,Plus,Search,SlidersHorizontal,Images,UsersRound,Folder,X,ArrowUpRight,Bookmark,Check} from 'lucide-vue-next'
const files=import.meta.glob('./photos/*.jpg',{eager:true,import:'default'})
const img=id=>typeof id==='string'?'/api/image/'+encodeURIComponent(id):files['./photos/'+id+'.jpg']
const tabs=['Галерея','Персонажи','Мои кадры','Избранное']
const icons=[Images,UsersRound,Folder,Heart]
const people=['Эва','Ника','Лея','Соня','Лина','Алиса','Ада','Мира','Юна','Анна']
const places=['Терракота','Полдень','Синий свет','Летний сад','В студии','Улицы Берлина','Ателье','Майами','В зелени','Милан']
const cards=[5,3,1,9,2,7,4,6,10,8].map((id,i)=>({id,p:people[i],s:places[i],n:[328,195,476,87,224,132,91,380,176,292,40,89,101,50,189,72][i]}))
const read=k=>{try{return JSON.parse(localStorage.getItem(k))||[]}catch{return []}}
const save=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v))}catch{alert('Хранилище браузера недоступно')}}
const fav=ref(read('likes')),drafts=ref(read('drafts-v2')),tab=ref(0),sort=ref(0),q=ref(''),filter=ref(false),scene=ref(''),person=ref('')
const dialog=ref(),detail=ref(null),mode=ref(''),form=ref({})
const feed=ref([]),mine=ref([]),error=ref(''),busy=ref(false)
const placesMap={studio:'Студия',garden:'Сад',city:'Город',beach:'Пляж'}
const hairMap={black:'Чёрные',blonde:'Светлые',brown:'Каштановые',auburn:'Рыжие'}
const online=location.protocol.startsWith('http')
async function refresh(){
 if(!online)return
 try{
  const personal=await (await fetch('/api/mine')).json()
  mine.value=personal
  feed.value=await (await fetch('/api/gallery')).json()
  const pending=personal.filter(c=>c.state==='pending')
  if(pending.length){
   setTimeout(refresh,5000)
   await Promise.all(pending.map(c=>fetch('/api/jobs/'+encodeURIComponent(c.id))))
  }
 }catch{error.value='Сервер недоступен'}
}
refresh()
const items=computed(()=>{
 const own=mine.value.filter(c=>c.state==='ready')
 const list=[feed.value,[...own.filter(c=>c.portrait),...cards],own,[...new Map([...feed.value,...cards,...own].map(c=>[c.id,c])).values()].filter(c=>fav.value.includes(c.id))][tab.value]
 return list.filter(c=>(!person.value||person.value===c.p)&&c.p.toLowerCase().includes(q.value.toLowerCase().trim()))
})
async function generate(){
 if(!online){error.value='Запустите локальный сервер для генерации';return}
 busy.value=true
 try{
  const f=form.value
  const result=await fetch('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:f.p,private:f.private,portrait:mode.value==='Новый персонаж',hair:f.hair,place:f.place})})
  if(!result.ok){error.value=(await result.json()).detail||'Ошибка сервера';return}
  dialog.value.close();go(2);await refresh()
 }catch{error.value='Нет соединения с сервером'}finally{busy.value=false}
}
function go(i){tab.value=i;scene.value=person.value=q.value='';filter.value=false;window.scrollTo(0,0)}
function like(id){fav.value=fav.value.includes(id)?fav.value.filter(x=>x!==id):[...fav.value,id];save('likes',fav.value)}
function show(c){detail.value=c;mode.value='';dialog.value.showModal()}
function edit(m,c={},draft=null){
 error.value='';mode.value=m;detail.value=null
 form.value={p:c.p||'',place:c.place||'studio',hair:c.hair||'brown',private:m==='Новый персонаж'||!!c.hidden,...draft}
 dialog.value.showModal()
}
function submit(){
 drafts.value=[{...form.value,mode:mode.value},...drafts.value]; save('drafts-v2',drafts.value)
 edit('Черновики')
}
const createLabel=computed(()=>['Создать кадр','Новый персонаж','Создать кадр','Создать кадр'][tab.value])
</script>
<template>
<header><div class="wrap bar">
<button class="logo" @click="go(0)">muse<i>.</i></button>
<nav><button v-for="(label,i) in tabs" :key="i" :class="{active:tab===i}" @click="go(i)"><component :is="icons[i]"/>{{label}}</button></nav>
<button class="draft" aria-label="Черновики" @click="edit('Черновики')"><Bookmark/></button>
<button class="primary" @click="edit(createLabel)"><Plus/>{{tab===1?createLabel:'Создать'}}</button>
</div></header>
<main class="wrap">
<div class="row heading"><h1>{{tabs[tab]}}</h1>
<label class="search"><Search/><input type="search" v-model="q" placeholder="Поиск" aria-label="Поиск"></label></div>
<p v-if="tab===1">Примеры персонажей · Фотографии Unsplash используются только для макета</p>
<p v-if="tab===2" v-for="c in mine.filter(x=>x.state!=='ready')">{{c.p}} · {{c.state==='pending'?'Генерация…':'Ошибка генерации'}}</p>
<section>
<article v-for="c in items" :key="c.id">
<button class="photo" @click="show(c)"><img :src="img(c.id)" alt=""><span>{{c.p}}<small>{{c.s || (tab===2?(c.hidden?'Приватный':'Для публикации'):'')}}</small></span><ArrowUpRight/></button>
<button class="like" :aria-pressed="fav.includes(c.id)" :aria-label="'Избранное '+c.s" @click="like(c.id)"><Heart :fill="fav.includes(c.id)?'currentColor':'none'"/></button>
</article></section>
<div class="empty" v-if="!items.length">
<Images/><h2>{{q?'Нет совпадений':['Пока нет публичных кадров','Нет персонажей','Здесь появятся ваши кадры','Нет избранного'][tab]}}</h2>
<p>{{tab===0?'Здесь будут фотографии, сгенерированные участниками и прошедшие проверку.':tab===3?'Нажмите на сердце, чтобы сохранить работу.':''}}</p>
<button class="primary" @click="tab===0?go(1):go(0)">{{tab===0?'К персонажам':'В галерею'}}</button></div>
</main>
<dialog ref="dialog" @click.self="dialog.close()">
<div class="panel"><button class="close" aria-label="Закрыть" @click="dialog.close()"><X/></button>
<template v-if="detail">
<img :src="img(detail.id)" alt="">
<h2>{{[detail.p,detail.s].filter(Boolean).join(' · ')}}</h2>
<button class="primary" @click="edit('Создать кадр',detail)">Сделать вариацию <ArrowUpRight/></button>
</template>
<template v-else-if="mode==='Черновики'"><h2>Черновики</h2><p v-if="!drafts.length">Здесь появятся сохранённые настройки.</p>
<button class="entry" v-for="d in drafts" @click="edit(d.mode,{},d)">{{[d.p,d.s].filter(Boolean).join(' · ')}} <ArrowUpRight/></button></template>
<form v-else @submit.prevent="submit"><h2>{{mode}}</h2>
<label>Имя персонажа<input required maxlength="60" v-model.trim="form.p" placeholder="Имя героини"></label>
<label>Цвет волос<select v-model="form.hair"><option v-for="(v,k) in hairMap" :value="k">{{v}}</option></select></label>
<label>Место съёмки<select v-model="form.place"><option v-for="(v,k) in placesMap" :value="k">{{v}}</option></select></label>
<label class="privacy" v-if="mode==='Создать кадр'"><input type="checkbox" v-model="form.private"> Приватный снимок</label>
<p>{{mode==='Новый персонаж'?'Портрет взрослой героини будет доступен только вам.':form.private?'Снимок останется в «Моих кадрах».':'После проверки снимок и имя появятся в общей галерее.'}}</p>
<p role="alert" v-if="error">{{error}}</p>
<button class="primary" :disabled="busy" @click.prevent="form.p&&generate()" type="button">{{busy?'Отправка…':'Сгенерировать'}}</button>
<button class="secondary"><Check/>Сохранить черновик</button></form>
</div></dialog>
</template>
