<script setup>
import {ref,computed} from 'vue'
import {Heart,Plus,Search,SlidersHorizontal,Images,UsersRound,Mountain,X,ArrowUpRight,Bookmark,Check} from 'lucide-vue-next'
const files=import.meta.glob('./photos/*.jpg',{eager:true,import:'default'})
const img=id=>files['./photos/'+id+'.jpg']
const tabs=['Галерея','Персонажи','Сцены','Избранное']
const icons=[Images,UsersRound,Mountain,Heart]
const people=['Эва','Ника','Лея','Соня','Лина','Алиса','Ада','Мира','Юна','Анна']
const places=['Терракота','Полдень','Синий свет','Летний сад','В студии','Улицы Берлина','Ателье','Майами','В зелени','Милан','Киото','Ночной город','Озеро Брайес','На рассвете','Лес','У моря']
const cards=[5,3,1,9,2,7,4,6,10,8,13,14,15,16,17,18].map((id,i)=>({id,p:people[i],s:places[i],n:[328,195,476,87,224,132,91,380,176,292,40,89,101,50,189,72][i]}))
const read=k=>{try{return JSON.parse(localStorage.getItem(k))||[]}catch{return []}}
const save=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v))}catch{alert('Хранилище браузера недоступно')}}
const fav=ref(read('likes')),drafts=ref(read('drafts')),tab=ref(0),sort=ref(0),q=ref(''),filter=ref(false),scene=ref(''),person=ref('')
const dialog=ref(),detail=ref(null),mode=ref(''),form=ref({})
const items=computed(()=>{
 let list=cards.filter(c=>tab.value===3?fav.value.includes(c.id):tab.value===2||c.p)
 if(sort.value) list.sort((a,b)=>b.n-a.n)
 return list.filter(c=>(!scene.value||scene.value===c.s)&&(!person.value||person.value===c.p)&&[c.p,c.s].join(' ').toLowerCase().includes(q.value.toLowerCase().trim()))
})
function go(i){tab.value=i;scene.value=person.value=q.value='';filter.value=false;window.scrollTo(0,0)}
function like(id){fav.value=fav.value.includes(id)?fav.value.filter(x=>x!==id):[...fav.value,id];save('likes',fav.value)}
function show(c){detail.value=c;mode.value='';dialog.value.showModal()}
function edit(m,c={},draft=null){
 mode.value=m;detail.value=null
 form.value=draft?{...draft}:{p:c.p||'',s:c.s||'',text:'',ratio:'2:3'}
 dialog.value.showModal()
}
function submit(){
 drafts.value=[{...form.value,mode:mode.value},...drafts.value]; save('drafts',drafts.value)
 edit('Черновики')
}
const createLabel=computed(()=>['Создать кадр','Новый персонаж','Новая сцена','Создать кадр'][tab.value])
</script>
<template>
<header><div class="wrap bar">
<button class="logo" @click="go(0)">muse<i>.</i></button>
<nav><button v-for="(label,i) in tabs" :key="i" :class="{active:tab===i}" @click="go(i)"><component :is="icons[i]"/>{{label}}</button></nav>
<button class="draft" aria-label="Черновики" @click="edit('Черновики')"><Bookmark/></button>
<button class="primary" @click="edit(createLabel)"><Plus/>{{tab===1||tab===2?createLabel:'Создать'}}</button>
</div></header>
<main class="wrap">
<div class="row heading"><h1>{{tabs[tab]}}</h1>
<label class="search"><Search/><input type="search" v-model="q" placeholder="Поиск" aria-label="Поиск"></label></div>
<div class="row tools"><button v-for="(label,i) in ['Новые','Популярные']" :class="{chosen:sort===i}" @click="sort=i">{{label}}</button>
<button class="filters" :class="{accent:filter||scene||person}" @click="filter=!filter"><SlidersHorizontal/>Фильтры</button></div>
<div v-if="filter" class="row selectors"><select v-model="person" aria-label="Персонаж"><option value="">Все персонажи</option><option v-for="p in people">{{p}}</option></select>
<select v-model="scene" aria-label="Сцена"><option value="">Все сцены</option><option v-for="s in places">{{s}}</option></select>
<button @click="go(tab)">Сбросить</button></div>
<section :class="{land:tab===2}">
<article v-for="c in items" :key="c.id">
<button class="photo" @click="show(c)"><img :src="img(c.id)" alt=""><span>{{tab===2||!c.p?c.s:c.p}}<small v-if="tab!==2&&tab!==1&&c.p">{{c.s}}</small></span><ArrowUpRight/></button>
<button class="like" :aria-pressed="fav.includes(c.id)" :aria-label="'Избранное '+c.s" @click="like(c.id)"><Heart :fill="fav.includes(c.id)?'currentColor':'none'"/>{{c.n+Number(fav.includes(c.id))}}</button>
</article></section>
<p v-if="!items.length">{{tab===3&&!fav.length?'Нажмите на сердце, чтобы сохранить работу':'Ничего не найдено'}} <button @click="go(0)">В галерею</button></p>
<footer>Демонстрационные фотографии · Unsplash</footer>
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
<label v-if="mode!=='Новая сцена'">Персонаж<input required v-model="form.p" list="people" placeholder="Имя героини"><datalist id="people"><option v-for="p in [...people,...drafts.map(d=>d.p).filter(Boolean)]">{{p}}</option></datalist></label>
<label v-if="mode!=='Новый персонаж'">Сцена<input required v-model="form.s" list="places" placeholder="Название сцены"><datalist id="places"><option v-for="s in [...places,...drafts.map(d=>d.s).filter(Boolean)]">{{s}}</option></datalist></label>
<label>Описание<textarea v-model="form.text" :placeholder="mode==='Новый персонаж'?'Внешность взрослой героини, причёска, стиль':'Свет, настроение, детали кадра'"></textarea></label>
<label v-if="mode==='Создать кадр'">Формат<select v-model="form.ratio"><option>2:3</option><option>1:1</option><option>3:2</option></select></label>
<p>Прототип · Сохранение на этом устройстве без генерации</p>
<button class="primary"><Check/>Сохранить черновик</button></form>
</div></dialog>
</template>
