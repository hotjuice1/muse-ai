<script setup>
import { ref, computed, nextTick } from 'vue'
import {
  Heart,
  Plus,
  Search,
  Images,
  UsersRound,
  Folder,
  X,
  ArrowUpRight,
  Bookmark,
  Camera,
  LockKeyhole,
  ScanFace,
  Globe2,
} from 'lucide-vue-next'
import Fields from './Fields.vue'
import catalog from './catalog.json'
const sample = __PORTRAIT__,
  cafe = __CAFE__

const tabs = ['Галерея', 'Персонажи', 'Мои кадры', 'Избранное']
const icons = [Images, UsersRound, Folder, Heart]
const read = (k) => {
  try {
    return JSON.parse(localStorage.getItem(k)) || []
  } catch {
    return []
  }
}
const save = (k, v) => {
  try {
    localStorage.setItem(k, JSON.stringify(v))
  } catch {
    alert('Хранилище браузера недоступно')
  }
}
const defaults = (group) =>
  Object.fromEntries(
    Object.entries(catalog[group]).map(([k, v]) => [k, v.initial ?? Object.keys(v.options)[0]]),
  )
const online = import.meta.env.MODE !== 'preview'
const img = (id) =>
  id === 'sample' ? sample : id === 'cafe' ? cafe : '/api/image/' + encodeURIComponent(id)
const stateLabels = {
  pending: 'В очереди',
  sending: 'Отправка',
  denied: 'Нет доступа к RunPod',
  unknown: 'Проверьте статус в панели RunPod',
  invalid_image: 'Не удалось прочитать изображение',
  failed: 'Ошибка генерации',
}
const tab = ref(1),
  q = ref(''),
  fav = ref(read('likes')),
  drafts = ref(read('drafts-v3'))
const feed = ref([]),
  mine = ref([]),
  characters = ref([]),
  loadError = ref(''),
  loading = ref(false)
const dialog = ref(),
  mode = ref(''),
  detail = ref(null),
  form = ref({}),
  error = ref(''),
  busy = ref(false),
  locked = ref(false),
  dress = ref(false)
const current = computed(() => characters.value.find((c) => c.id === form.value.character_id))
const own = computed(() => mine.value.filter((c) => c.state === 'ready'))
const pending = computed(() => mine.value.filter((c) => c.state !== 'ready'))
const photos = computed(() => own.value.filter((c) => !c.portrait))
const items = computed(() => {
  const list = [
    feed.value,
    characters.value,
    photos.value,
    [...new Map([...feed.value, ...own.value, ...characters.value].map((c) => [c.id, c])).values()].filter(
      (c) => fav.value.includes(c.id),
    ),
  ][tab.value]
  return list.filter((c) => c.p.toLowerCase().includes(q.value.toLowerCase().trim()))
})
const fashionKeys = computed(() =>
  dress.value ? ['dresses', 'dresses_color'] : ['tops', 'tops_color', 'pants', 'pants_color'],
)
const label = (group, key, value) => catalog[group][key].options[value]
const describe = (c) =>
  [
    c.person.age + ' лет',
    label('person', 'hair_color', c.person.hair_color),
    label('person', 'eyes_color', c.person.eyes_color) + ' глаза',
  ].join(' · ')
const isCharacter = (c) => !!c.person || !!c.portrait
const photoOwner = (c) => characters.value.find((x) => x.id === (isCharacter(c) ? c.id : c.character_id))
const galleryInfo = (c) =>
  c.settings?.scene ? label('scene', 'preset_location', c.settings.scene.preset_location) : 'Публичный кадр'

async function get(path) {
  const r = await fetch('/api/' + path)
  if (!r.ok) throw Error()
  return r.json()
}
async function refresh() {
  if (!online) {
    const person = defaults('person')
    person.hair_color = 'Auburn'
    person.eyes_color = Object.keys(catalog.person.eyes_color.options).find((v) =>
      v.startsWith('Natural Green'),
    )
    characters.value = [{ id: 'sample', p: 'Мира', person }]
    mine.value = [
      {
        id: 'cafe',
        p: 'Мира',
        state: 'ready',
        portrait: 0,
        hidden: 1,
        character_id: 'sample',
        use_reference: 1,
        settings: {
          scene: { ...defaults('scene'), camera_shot: 'medium close up', time_of_day: 'Afternoon' },
          fashion: { tops: 'Sweater', tops_color: 'Emerald', pants: 'Jeans', pants_color: 'Blue' },
        },
      },
    ]
    return
  }
  loading.value = true
  try {
    // Establish one session before parallel reads.
    const personal = await get('mine')
    const [roster, publicPhotos] = await Promise.all([get('characters'), get('gallery')])
    mine.value = personal
    characters.value = roster
    feed.value = publicPhotos
    loadError.value = ''
  } catch {
    loadError.value = 'Не удалось загрузить данные студии.'
  } finally {
    loading.value = false
  }
}
refresh()
function go(i) {
  tab.value = i
  q.value = ''
  window.scrollTo(0, 0)
}
function like(id) {
  fav.value = fav.value.includes(id) ? fav.value.filter((x) => x !== id) : [...fav.value, id]
  save('likes', fav.value)
}
const formRequest = ref('')
function openScreen(m) {
  if (m === 'photo' || m === 'portrait')
    formRequest.value = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) =>
      b.toString(16).padStart(2, '0'),
    ).join('')
  mode.value = m
  error.value = ''
  locked.value = false
  if (!dialog.value.open) dialog.value.showModal()
  nextTick(() => {
    dialog.value.scrollTop = 0
    dialog.value.querySelector('input:not([type=checkbox])')?.focus({ preventScroll: true })
  })
}
function show(c) {
  detail.value = c
  openScreen('detail')
}
function edit(kind, character, source) {
  const old = source?.settings
  form.value =
    kind === 'portrait'
      ? { kind, name: '', person: defaults('person') }
      : {
          kind,
          character_id: character?.id || characters.value[0]?.id,
          private: source ? !!source.hidden : false,
          use_reference: source ? !!source.use_reference : true,
          scene: { ...defaults('scene'), ...old?.scene },
          fashion: { ...defaults('fashion'), ...old?.fashion },
        }
  dress.value = !!old?.fashion?.dresses
  openScreen(kind)
}
function create() {
  if (tab.value === 1 || !characters.value.length) edit('portrait')
  else edit('photo')
}
function restore(d) {
  form.value = JSON.parse(JSON.stringify(d.data))
  dress.value = d.dress
  openScreen(form.value.kind)
}
function saveDraft() {
  drafts.value = [
    {
      data: JSON.parse(JSON.stringify(form.value)),
      dress: dress.value,
      title: form.value.name || current.value?.p || 'Без имени',
    },
    ...drafts.value,
  ]
  save('drafts-v3', drafts.value)
  openScreen('drafts')
}
async function checkJob(id) {
  if (busy.value) return
  busy.value = true
  try {
    await get('jobs/' + encodeURIComponent(id))
    await refresh()
  } catch {
    loadError.value = 'Не удалось получить статус. Новое задание не создавалось.'
  } finally {
    busy.value = false
  }
}
async function generate() {
  if (busy.value || locked.value) return
  if (!online) {
    error.value = 'Это просмотр интерфейса. Генерация доступна в приложении с подключённым сервером.'
    return
  }
  const f = form.value
  if (f.kind === 'photo' && !current.value) {
    error.value = 'Выберите готового персонажа'
    return
  }
  busy.value = true
  error.value = ''
  try {
    const request_id = formRequest.value
    const body = { ...f, request_id }
    if (f.kind === 'photo')
      body.fashion = Object.fromEntries(fashionKeys.value.map((k) => [k, f.fashion[k]]))
    const result = await fetch('/api/jobs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    const data = await result.json()
    if (!result.ok) {
      locked.value = [409, 502, 504].includes(result.status)
      error.value = typeof data.detail === 'string' ? data.detail : 'Проверьте заполненные поля'
      await refresh()
      return
    }
    locked.value = true
    await refresh()
    dialog.value.close()
    go(f.kind === 'portrait' ? 1 : 2)
    if (data.state === 'ready') {
      const created = own.value.find((c) => c.id === data.id)
      if (created) show(created)
    }
  } catch {
    locked.value = true
    error.value = 'Нет ответа. Проверьте задание перед повтором.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <header>
    <div class="wrap bar">
      <button class="logo" @click="go(0)">muse<i>.</i></button>
      <nav>
        <button v-for="(label, i) in tabs" :key="i" :class="{ active: tab === i }" @click="go(i)">
          <component :is="icons[i]" />{{ label }}
        </button>
      </nav>
      <button class="draft" aria-label="Черновики" @click="openScreen('drafts')"><Bookmark /></button>
      <button class="primary" :disabled="loading" @click="create">
        <Plus />{{ tab === 1 ? 'Новый персонаж' : 'Создать' }}
      </button>
    </div>
  </header>
  <main class="wrap">
    <div class="row heading">
      <h1>{{ tabs[tab] }}</h1>
      <label class="search"
        ><Search /><input type="search" v-model="q" placeholder="Поиск" aria-label="Поиск"
      /></label>
    </div>
    <p v-if="!online" class="demo">Демо · Пример съёмки доступен в «Моих кадрах»</p>
    <p v-if="loadError" role="alert">{{ loadError }} <button @click="refresh">Обновить</button></p>
    <div v-if="tab === 1 || tab === 2">
      <div v-for="c in pending.filter((c) => !!c.portrait === (tab === 1))" :key="c.id" class="job">
        {{ c.p }} · {{ stateLabels[c.state] }}
        <button v-if="c.state === 'pending'" :disabled="busy" @click="checkJob(c.id)">
          Проверить статус
        </button>
      </div>
    </div>
    <section v-if="tab === 1" class="roster">
      <article v-for="c in items" :key="c.id" class="person">
        <button class="cover" @click="show(c)"><img :src="img(c.id)" :alt="c.p" /></button>
        <div>
          <h2>{{ c.p }}</h2>
          <small>{{ describe(c) }}</small>
          <button class="primary" @click="edit('photo', c)"><Camera />Создать кадр</button>
        </div>
        <button
          class="like"
          :aria-pressed="fav.includes(c.id)"
          :aria-label="'Избранное ' + c.p"
          @click="like(c.id)"
        >
          <Heart :fill="fav.includes(c.id) ? 'currentColor' : 'none'" />
        </button>
      </article>
      <button v-if="!q" class="add" @click="edit('portrait')">
        <Plus />Создать персонажа<small>Начните с приватного портрета</small>
      </button>
    </section>
    <section v-else>
      <article v-for="c in items" :key="c.id">
        <button class="photo" @click="show(c)">
          <img :src="img(c.id)" alt="" /><span
            >{{ c.p
            }}<small>{{
              isCharacter(c)
                ? 'Портрет'
                : tab === 2
                  ? c.hidden
                    ? 'Приватный'
                    : c.approved
                      ? 'Опубликован'
                      : 'На проверке'
                  : galleryInfo(c)
            }}</small></span
          ><ArrowUpRight />
        </button>
        <button
          class="like"
          :aria-pressed="fav.includes(c.id)"
          :aria-label="'Избранное ' + c.p"
          @click="like(c.id)"
        >
          <Heart :fill="fav.includes(c.id) ? 'currentColor' : 'none'" />
        </button>
      </article>
    </section>
    <div class="empty" v-if="!loading && !items.length && (tab !== 1 || q)">
      <Images />
      <h2>
        {{
          q
            ? 'Нет совпадений'
            : [
                'Пока нет публичных кадров',
                'Нет персонажей',
                'Здесь появятся ваши кадры',
                'Нет избранного',
              ][tab]
        }}
      </h2>
      <p>
        {{
          tab === 0
            ? 'В галерею попадают только проверенные работы участников.'
            : tab === 3
              ? 'Нажмите на сердце, чтобы сохранить работу.'
              : 'Выберите персонажа и настройте съёмку.'
        }}
      </p>
      <button class="primary" @click="go(1)">К персонажам</button>
    </div>
  </main>
  <dialog
    ref="dialog"
    :class="{ studio: mode === 'photo' }"
    @cancel="busy && $event.preventDefault()"
    @click.self="!busy && dialog.close()"
  >
    <div class="panel">
      <button class="close" :disabled="busy" aria-label="Закрыть" @click="dialog.close()"><X /></button>
      <template v-if="mode === 'detail'">
        <img :src="img(detail.id)" :alt="detail.p" />
        <h2>{{ detail.p }}</h2>
        <p v-if="isCharacter(detail)">Приватный портрет · Основа для новых кадров</p>
        <p v-else>
          {{ galleryInfo(detail) }} ·
          {{ detail.hidden ? 'Приватный снимок' : detail.approved === 0 ? 'На проверке' : 'Опубликован' }}
        </p>
        <button
          v-if="photoOwner(detail)"
          class="primary"
          @click="edit('photo', photoOwner(detail), isCharacter(detail) ? null : detail)"
        >
          <Camera />{{ isCharacter(detail) ? 'Создать кадр' : 'Сделать вариацию' }}
        </button>
      </template>
      <template v-else-if="mode === 'drafts'"
        ><h2>Черновики</h2>
        <p v-if="!drafts.length">Здесь появятся сохранённые настройки.</p>
        <button class="entry" v-for="(d, i) in drafts" :key="i" @click="restore(d)">
          {{ d.title }} · {{ d.data.kind === 'photo' ? 'Кадр' : 'Персонаж' }} <ArrowUpRight /></button
      ></template>
      <form v-else-if="mode === 'photo' || mode === 'portrait'" @submit.prevent="generate">
        <h2>{{ mode === 'portrait' ? 'Новый персонаж' : 'Создать кадр' }}</h2>
        <fieldset :disabled="busy">
          <template v-if="mode === 'portrait'">
            <label
              >Имя персонажа<input
                required
                maxlength="60"
                v-model.trim="form.name"
                placeholder="Например, Мира"
            /></label>
            <Fields group="person" :keys="Object.keys(catalog.person)" :values="form.person" />
            <p class="notice">
              <LockKeyhole />Портрет виден только вам. Одежду и сцену можно выбрать после создания
              персонажа.
            </p>
          </template>
          <div v-else class="shoot">
            <aside>
              <img v-if="current" :src="img(current.id)" :alt="current.p" />
              <label
                >Персонаж<select required v-model="form.character_id">
                  <option v-for="c in characters" :key="c.id" :value="c.id">{{ c.p }}</option>
                </select></label
              >
              <label class="privacy"
                ><input type="checkbox" v-model="form.use_reference" /><ScanFace />Референс лица</label
              >
              <small>{{
                form.use_reference
                  ? 'ReActor перенесёт лицо с первого портрета на новый кадр.'
                  : 'Используем описание внешности. Лицо может измениться.'
              }}</small>
            </aside>
            <div>
              <h3>Одежда</h3>
              <div class="switch">
                <button type="button" :aria-pressed="!dress" @click="dress = false">Комплект</button
                ><button type="button" :aria-pressed="dress" @click="dress = true">Платье</button>
              </div>
              <Fields group="fashion" :keys="fashionKeys" :values="form.fashion" />
              <h3>Сцена</h3>
              <Fields group="scene" :keys="Object.keys(catalog.scene)" :values="form.scene" />
            </div>
          </div>
          <template v-if="mode === 'photo'">
            <label class="privacy"><input type="checkbox" v-model="form.private" />Приватный снимок</label>
            <p class="notice">
              <component :is="form.private ? LockKeyhole : Globe2" />{{
                form.private
                  ? 'Снимок останется в «Моих кадрах».'
                  : 'После проверки кадр и имя появятся в общей галерее.'
              }}
            </p>
          </template>
        </fieldset>
        <p role="alert" v-if="error">{{ error }}</p>
        <div class="submitArea">
          <div class="actions">
            <button type="button" class="secondary" :disabled="busy" @click="saveDraft">
              <Bookmark />В черновики
            </button>
            <button
              class="primary"
              :disabled="busy || locked || (mode === 'photo' && !current)"
              type="submit"
            >
              {{ busy ? 'Отправка…' : mode === 'portrait' ? 'Создать портрет' : 'Сгенерировать' }}
            </button>
          </div>
          <small class="cost">{{
            online
              ? (mode === 'portrait' || form.private ? 'Приватно' : 'Для публикации') +
                ' · 1 платный запрос · 512 × 720'
              : 'Демонстрация · Запросы в RunPod отключены'
          }}</small>
        </div>
      </form>
    </div>
  </dialog>
</template>
