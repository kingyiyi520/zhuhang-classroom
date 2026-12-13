<script setup>
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { ArrowUpRight, Cpu, FileCode2, LoaderCircle, Play, SquareTerminal } from 'lucide-vue-next'
import { motion, useReducedMotion } from 'motion-v'
import CodeEditor from './CodeEditor.vue'

const props = defineProps({
  catalog: { type: Object, required: true },
  initial: { type: Object, default: null },
})
const emit = defineEmits(['edit-source'])
const reducedMotion = useReducedMotion()
const modes = [
  { id: 'console', label: '运行控制台', icon: SquareTerminal },
  { id: 'assembly', label: '汇编视图', icon: Cpu },
]
const assemblyLanguages = ['c', 'cpp']
const optimizations = ['O0', 'O1', 'O2']
const storageKey = 'zhuhang.tool-workbench.v1'
const languages = Object.keys(props.catalog.languages)
const { console: consoleExample, assembly: assemblyExamples, examples: languageExamples = {} } = props.catalog.tools

function loadSession() {
  try {
    return JSON.parse(sessionStorage.getItem(storageKey)) || {}
  } catch {
    return {}
  }
}

function exampleDraft(kind, lang, upstream = true) {
  const consoleSample = upstream && lang === consoleExample.language ? consoleExample : languageExamples[lang]
  if (kind === 'console' && consoleSample) {
    const { code, filename, stdin } = consoleSample
    return { code, filename, stdin }
  }
  return {
    code: kind === 'assembly' ? assemblyExamples[lang] || '' : '',
    filename: props.catalog.languages[lang].file,
    stdin: '',
  }
}

function modeDrafts(kind, supported, savedDrafts) {
  return Object.fromEntries(supported.map(lang => {
    const fallback = exampleDraft(kind, lang)
    const saved = savedDrafts?.[lang]
    return [lang, {
      code: typeof saved?.code === 'string' ? saved.code : fallback.code,
      filename: typeof saved?.filename === 'string' ? saved.filename : fallback.filename,
      stdin: typeof saved?.stdin === 'string' ? saved.stdin : fallback.stdin,
    }]
  }))
}

const session = loadSession()
const mode = ref(session.mode === 'assembly' ? 'assembly' : 'console')
const selection = reactive({
  console: languages.includes(session.selection?.console) ? session.selection.console : consoleExample.language,
  assembly: assemblyLanguages.includes(session.selection?.assembly) ? session.selection.assembly : 'c',
})
const drafts = reactive({
  console: modeDrafts('console', languages, session.drafts?.console),
  assembly: modeDrafts('assembly', assemblyLanguages, session.drafts?.assembly),
})
const optimization = ref(optimizations.includes(session.optimization) ? session.optimization : 'O1')
const language = computed({
  get: () => selection[mode.value],
  set: value => { selection[mode.value] = value },
})
const draft = computed(() => drafts[mode.value][language.value])
const isAssembly = computed(() => mode.value === 'assembly')
const modeLanguages = computed(() => isAssembly.value ? assemblyLanguages : languages)
const result = ref(null)
const requestError = ref('')
const busy = ref(false)
const editor = ref(null)
const sourcePosition = ref(null)
let currentRequest = null

watch([mode, selection, drafts, optimization], () => {
  try {
    sessionStorage.setItem(storageKey, JSON.stringify({
      mode: mode.value, selection, drafts, optimization: optimization.value,
    }))
  } catch {}
})

function resetResult() {
  currentRequest?.abort()
  currentRequest = null
  result.value = null
  requestError.value = ''
  sourcePosition.value = null
  busy.value = false
}

watch([mode, language, optimization, () => draft.value.code, () => draft.value.stdin], resetResult)
onBeforeUnmount(() => currentRequest?.abort())

watch(() => props.initial, initial => {
  if (!initial) return
  const requestedLanguage = initial.language
  mode.value = initial.mode === 'assembly' && (!requestedLanguage || assemblyLanguages.includes(requestedLanguage))
    ? 'assembly' : 'console'
  if (!modeLanguages.value.includes(requestedLanguage)) return
  language.value = requestedLanguage
  const sample = exampleDraft(mode.value, requestedLanguage)
  if (typeof initial.code === 'string' && draft.value.code && draft.value.code !== sample.code &&
      draft.value.code !== initial.code && !window.confirm('用调试工作台的代码替换这份工具草稿？')) return
  if (typeof initial.code === 'string') draft.value.code = initial.code
  if (typeof initial.filename === 'string') draft.value.filename = initial.filename
  if (typeof initial.stdin === 'string') draft.value.stdin = initial.stdin
}, { immediate: true })

function useExample(upstream = true) {
  const target = isAssembly.value || !upstream ? language.value : consoleExample.language
  const sample = exampleDraft(mode.value, target, upstream)
  // The default C++ draft and its input may have been edited before changing language.
  const previous = drafts[mode.value][target]
  const changed = (previous.code && previous.code !== sample.code) ||
    (previous.stdin && previous.stdin !== sample.stdin)
  if (changed && !window.confirm('载入示例并替换这个语言的工具草稿？')) return
  drafts[mode.value][target] = sample
  language.value = target
}

function openInEditor() {
  emit('edit-source', { language: language.value, code: draft.value.code, filename: draft.value.filename })
}

const canRun = computed(() => props.catalog.tools.available && !busy.value && !!draft.value.code.trim())

async function execute() {
  if (!canRun.value) return
  resetResult()
  busy.value = true
  const controller = new AbortController()
  currentRequest = controller
  const path = isAssembly.value ? 'assembly' : 'run'
  const input = isAssembly.value ? { optimization: optimization.value } : { stdin: draft.value.stdin }
  try {
    const response = await fetch('/api/' + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ language: language.value, code: draft.value.code, ...input }),
      signal: controller.signal,
    })
    const body = await response.json().catch(() => ({}))
    if (controller.signal.aborted) return
    if (!response.ok) {
      throw new Error(typeof body?.detail === 'string' ? body.detail : '提交未成功，请检查代码和输入后重试。')
    }
    if (path === 'assembly' ? !Array.isArray(body?.lines) : !body?.compile) {
      throw new Error('本机工具没有返回可读取的结果。')
    }
    result.value = body
  } catch (error) {
    if (!controller.signal.aborted) {
      requestError.value = error instanceof TypeError ? '无法连接本机工具，请稍后重试。' : error.message
    }
  } finally {
    if (currentRequest === controller) {
      currentRequest = null
      busy.value = false
    }
  }
}

const consoleStatus = computed(() => {
  if (!result.value || isAssembly.value) return null
  const { compile, run } = result.value
  if (compile?.timeout) return { text: '编译超时', failed: true }
  if (compile?.code) return { text: '编译失败', failed: true }
  if (!run) return { text: '程序未启动', failed: true }
  if (run.timeout) return { text: '运行超时', failed: true }
  if (run.truncated) return { text: '输出已截断', failed: true }
  if (run.code) return { text: '异常退出', failed: true }
  return { text: '运行完成', failed: false }
})

async function jumpSource(line, column) {
  sourcePosition.value = { line, column }
  await nextTick()
  editor.value?.jump()
}
</script>

<template>
  <div class="page-title tool-heading">
    <div><h1>运行与汇编</h1><p>运行 {{ languages.length }} 种语言的源码，查看实际输出或 C、C++ 汇编。</p></div>
    <button type="button" class="primary tool-run" :disabled="!canRun" @click="execute">
      <LoaderCircle v-if="busy" class="spin" :size="15" aria-hidden="true"/>
      <Play v-else :size="14" fill="currentColor" aria-hidden="true"/>
      {{ busy ? (isAssembly ? '正在编译' : '正在运行') : (isAssembly ? '生成汇编' : '运行代码') }}
    </button>
  </div>

  <section class="tool-studio" aria-label="运行与汇编工作区">
    <div class="tool-toolbar">
      <div class="tool-switch" role="group" aria-label="运行工具">
        <button v-for="tool in modes" :key="tool.id" type="button"
          :aria-pressed="mode === tool.id" @click="mode = tool.id">
          <motion.span v-if="mode === tool.id" :layout-id="reducedMotion ? undefined : 'active-run-tool'" class="mode-line"
            :transition="{ duration: 0.21, ease: 'easeOut' }" aria-hidden="true"/>
          <component :is="tool.icon" :size="16" aria-hidden="true"/> {{ tool.label }}
        </button>
      </div>
      <div class="tool-settings">
        <label class="tool-option">语言
          <select v-model="language">
            <option v-for="lang in modeLanguages" :key="lang" :value="lang">{{ catalog.languages[lang].name }}</option>
          </select>
        </label>
        <label v-if="isAssembly" class="tool-option">优化级别
          <select v-model="optimization">
            <option v-for="level in optimizations" :key="level" :value="level">-{{ level }}</option>
          </select>
        </label>
      </div>
    </div>

    <div class="tool-grid">
      <section class="editor-panel tool-editor" aria-labelledby="tool-code-title">
        <div class="panel-title tool-editor-title">
          <div class="tool-file">
            <FileCode2 :size="15" aria-hidden="true"/><h2 id="tool-code-title">源码</h2>
            <span class="tool-filename" :title="draft.filename">{{ draft.filename }}</span>
          </div>
          <button type="button" class="text-button compact" :disabled="!draft.code.trim()" @click="openInEditor">
            去检查代码 <ArrowUpRight :size="14" aria-hidden="true"/>
          </button>
        </div>
        <div class="editor-surface">
          <CodeEditor ref="editor" v-model:value="draft.code" :language="catalog.languages[language].monaco || language" run-shortcut
            :line="sourcePosition?.line" :column="sourcePosition?.column" @run="execute"/>
        </div>
        <div class="tool-examples">
          <button type="button" class="text-button compact" @click="useExample()">
            {{ isAssembly ? '载入 Compiler Explorer 示例' : '载入 Judge0 IDE 示例' }}
          </button>
          <button v-if="!isAssembly && languageExamples[language]" type="button" class="text-button compact" @click="useExample(false)">
            载入当前语言示例
          </button>
        </div>
      </section>

      <div class="tool-io">
        <section v-if="!isAssembly && language !== 'sql'" class="tool-input" aria-labelledby="tool-input-title">
          <div class="panel-title"><div><h2 id="tool-input-title"><label for="tool-stdin">标准输入</label></h2></div></div>
          <textarea id="tool-stdin" v-model="draft.stdin" rows="3" maxlength="4096" spellcheck="false"
            placeholder="输入程序需要读取的数据"/>
        </section>
        <p v-if="!isAssembly && language === 'sql'" class="tool-note tool-input tool-sql-note">每次执行使用新的 SQLite 内存数据库。</p>

        <section class="tool-output" aria-labelledby="tool-result-title">
          <div class="panel-title tool-output-title">
            <div>
              <Cpu v-if="isAssembly" :size="15" aria-hidden="true"/>
              <SquareTerminal v-else :size="15" aria-hidden="true"/>
              <h2 id="tool-result-title">{{ isAssembly ? '汇编结果' : '运行结果' }}</h2>
            </div>
          </div>
          <div class="tool-result" :aria-busy="busy">
            <p v-if="!catalog.tools.available" class="tool-note tool-result-message" role="status">本机沙箱未就绪。</p>
            <p v-else-if="requestError" class="tool-error tool-result-message" role="alert">{{ requestError }}</p>
            <p v-else-if="busy" class="tool-note tool-result-message" role="status">{{ isAssembly ? '正在生成汇编…' : '正在运行代码…' }}</p>
            <p v-else-if="!result" class="tool-note tool-result-message">
              {{ isAssembly ? '生成汇编后，点击行号可定位到源码。' : '运行后可在这里查看程序输出或报错。' }}
            </p>

            <motion.div v-else :initial="{ opacity: 0.72, y: 4 }" :animate="{ opacity: 1, y: 0 }"
              :transition="{ duration: 0.19, ease: 'easeOut' }">
              <template v-if="isAssembly">
                <div class="result-details" role="status">
                  <span :class="{ 'tool-status-error': result.failed }">
                    {{ result.timeout ? '编译超时' : result.failed ? '编译失败' : '生成完成' }}
                  </span>
                  <small v-if="!result.failed">{{ result.lines.length }} 行汇编 · -{{ optimization }}</small>
                </div>
                <div v-if="result.lines.length" class="assembly-scroll" tabindex="0" role="region" aria-label="汇编列表">
                  <table class="assembly-table">
                    <thead><tr><th scope="col">源码</th><th scope="col">汇编</th></tr></thead>
                    <tbody>
                      <tr v-for="(row, index) in result.lines" :key="index"
                        :class="{ 'active-source': row.line && row.line === sourcePosition?.line }">
                        <td>
                          <button v-if="row.line" type="button" class="assembly-loc"
                            :aria-label="'定位到源码第 ' + row.line + ' 行'" @click="jumpSource(row.line, row.column)">
                            {{ row.line }}
                          </button>
                          <span v-else>—</span>
                        </td>
                        <td><code>{{ row.text }}</code></td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <p v-else-if="!result.failed" class="tool-note tool-result-message">当前源码编译后没有生成可显示的指令。</p>
                <p v-if="result.truncated" class="tool-notice">已显示沙箱限制内的部分汇编。</p>
                <div v-if="result.diagnostics" class="stream-block">
                  <h3>编译器信息</h3><pre>{{ result.diagnostics }}</pre>
                </div>
              </template>

              <template v-else-if="consoleStatus">
                <div class="result-details" role="status">
                  <span :class="{ 'tool-status-error': consoleStatus.failed }">{{ consoleStatus.text }}</span>
                  <small v-if="result.run?.ms != null">
                    {{ result.run.ms }} 毫秒<span v-if="result.run.code"> · 退出码 {{ result.run.code }}</span>
                  </small>
                </div>
                <div v-if="result.run" class="stream-block">
                  <h3>标准输出</h3>
                  <pre v-if="result.run.stdout">{{ result.run.stdout }}</pre>
                  <p v-else class="tool-note">程序没有写入标准输出。</p>
                </div>
                <div v-if="result.compile?.stderr" class="stream-block">
                  <h3>编译器信息</h3><pre>{{ result.compile.stderr }}</pre>
                </div>
                <div v-if="result.run?.stderr" class="stream-block">
                  <h3>标准错误</h3><pre>{{ result.run.stderr }}</pre>
                </div>
              </template>
            </motion.div>
          </div>
        </section>
      </div>
    </div>
  </section>
</template>

<style scoped>
.tool-run { flex: 0 0 auto }
.tool-studio {
  --tool-bar: var(--bar);
  --tool-success: var(--success);
}
.tool-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  padding-inline: 0;
  gap: 0 12px;
  border-bottom: 1px solid var(--line);
  margin-bottom: var(--gap);
}
.tool-switch { display: flex; align-self: stretch; gap: 20px }
.tool-switch button {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 43px;
  padding: 0 2px;
  color: var(--muted);
  font-size: 14px;
  white-space: nowrap;
}
.mode-line { position: absolute; inset: auto 0 -1px; height: 2px; background: var(--accent) }
.tool-switch button:hover, .tool-switch button[aria-pressed="true"] { color: var(--ink) }
.tool-switch button[aria-pressed="true"] svg { color: var(--accent) }
.tool-settings { display: flex; align-items: center; flex-wrap: wrap; gap: 7px 15px; padding-block: 6px }
.tool-option { display: flex; align-items: center; gap: 7px; color: var(--muted); font-size: 12px; white-space: nowrap }
.tool-option select {
  max-width: 36vw;
  min-height: 29px;
  padding: 0 5px 0 7px;
  border: 1px solid var(--control, var(--line));
  border-radius: 4px;
  color: var(--ink);
  background: var(--paper);
  font: inherit;
}
.tool-option select:focus-visible,
.tool-switch button:focus-visible,
.tool-input textarea:focus-visible,
.assembly-scroll:focus-visible { outline: 2px solid var(--accent); outline-offset: -2px }
.tool-grid { display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr); gap: var(--gap) }
.tool-editor, .tool-input, .tool-output { min-width: 0; border: 1px solid var(--line); border-radius: var(--radius); background: var(--paper) }
.tool-studio .panel-title { min-height: 52px; padding: 7px 16px }
.tool-studio .panel-title > div { gap: 7px; color: var(--muted) }
.tool-studio .panel-title h2 { font-size: 15px }
.tool-editor .editor-surface { border-radius: 0 }
.tool-file { min-width: 0 }
.tool-filename { min-width: 0; overflow: hidden; color: var(--muted); font: 12px var(--mono); white-space: nowrap; text-overflow: ellipsis }
.tool-editor-title .text-button { min-height: 28px; padding-inline: 5px; color: var(--accent); font-size: 12px }
.tool-examples {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 2px 6px;
  padding: 4px 7px;
  border-top: 1px solid var(--line);
  padding-block: 9px;
}
.tool-examples .text-button { min-height: 29px; padding-inline: 6px; color: var(--muted); font-size: 12px }
.tool-examples .text-button:hover { color: var(--ink) }
.tool-io { display: flex; flex-direction: column; min-width: 0; gap: var(--gap) }
.tool-input textarea {
  display: block;
  width: 100%;
  min-height: 128px;
  padding: 15px 16px;
  resize: vertical;
  color: var(--ink);
  background: var(--code);
  border-radius: 0 0 var(--radius) var(--radius);
  border: 0;
  font: 13px/1.6 var(--mono);
}
.tool-input textarea::placeholder { color: var(--muted) }
.tool-sql-note, .tool-result-message { padding: 16px }
.tool-output { flex: 1; min-width: 0 }
.tool-result { min-height: 200px; overflow-wrap: anywhere }
.tool-note { color: var(--muted); font-size: 13px; line-height: 1.5 }
.tool-error { color: var(--danger); font-size: 13px }
.tool-notice { padding: 10px 12px; color: var(--warning); font-size: 12px }
.result-details {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 12px;
  border-bottom: 1px solid var(--line);
  color: var(--tool-success);
  font-size: 13px;
  font-weight: 650;
}
.result-details span:first-child::before { display: inline-block; width: 6px; height: 6px; margin: 0 7px 1px 0; border-radius: 50%; background: currentColor; content: '' }
.result-details small { color: var(--muted); font: 12px var(--mono) }
.tool-status-error { color: var(--danger) }
.stream-block { padding: 10px 12px 12px }
.stream-block + .stream-block { border-top: 1px solid var(--line) }
.stream-block h3 { margin: 0 0 6px; color: var(--muted); font-size: 12px; font-weight: 600 }
.stream-block pre { overflow: auto; max-height: 248px; margin: 0; color: var(--ink); font: 13px/1.6 var(--mono); white-space: pre-wrap }
.assembly-scroll { overflow: auto; max-height: 55vh; border-radius: 0 0 var(--radius) var(--radius) }
.assembly-table { width: 100%; border-collapse: collapse; text-align: left }
.assembly-table th { position: sticky; top: 0; background: var(--tool-bar); font-size: 12px; font-weight: 600 }
.assembly-table th, .assembly-table td { padding: 3px 9px; border-bottom: 1px solid var(--line); color: var(--muted) }
.assembly-table td:first-child { width: 54px; text-align: center; font: 12px var(--mono) }
.assembly-table th:first-child { text-align: center; white-space: nowrap }
.assembly-table tr:last-child td { border-bottom: 0 }
.assembly-table td:last-child { color: var(--ink); white-space: pre; font: 12px/1.4 var(--mono) }
.assembly-table .active-source td { background: color-mix(in srgb, var(--accent) 13%, var(--paper)) }
.assembly-loc { min-width: 26px; min-height: 26px; padding: 0 4px; color: var(--accent); border-radius: 4px; text-decoration: underline; text-underline-offset: 2px }
.assembly-loc:hover { background: color-mix(in srgb, var(--accent) 18%, var(--paper)) }
@media (min-width: 801px) {
  .tool-grid { min-height: calc(100svh - 226px) }
}
@media (max-width: 800px) {
  .tool-grid { grid-template-columns: minmax(0, 1fr) }
  .tool-result { min-height: 110px }
  .tool-input textarea { min-height: 86px }
}
@media (max-width: 520px) {
  .tool-heading { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: start }
  .tool-toolbar { display: block; padding: 0 }
  .tool-switch { padding-inline: 4px; border-bottom: 1px solid var(--line) }
  .tool-switch button { flex: 1 }
  .tool-settings { padding: 7px 10px }
}
</style>
