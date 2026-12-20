<script setup>
import catalog from './catalog.json'
const props = defineProps(['group', 'keys', 'values'])
</script>

<template>
  <div class="fields">
    <label v-for="key in keys" :key="key" :class="{ wide: key === 'preset_location' }">
      {{ catalog[group][key].title }}
      <input
        v-if="key === 'age'"
        type="number"
        v-model.number="values.age"
        :min="catalog.person.age.min"
        :max="catalog.person.age.max"
        required
      />
      <select v-else v-model="values[key]" required :name="key">
        <option v-for="(label, value) in catalog[group][key].options" :key="value" :value="value">
          {{ label }}
        </option>
      </select>
    </label>
  </div>
</template>
