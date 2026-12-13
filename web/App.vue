<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick, watch } from 'vue'
import { AnimatePresence, Motion, MotionConfig, useReducedMotion } from 'motion-v'
import { SquareTerminal, BookOpen, NotebookPen, ChevronRight, ChevronDown, Activity, FileUp,
  FileCode2, ScanLine, Check, CircleCheck, CircleAlert, LocateFixed, GitCompareArrows,
  FlaskConical, LoaderCircle, ArrowLeft, Sparkles, Layers3, RotateCcw, TriangleAlert,
  Clock3, CircleDashed, Search, Code2, ListChecks, Lightbulb, Terminal, GraduationCap, ArrowRightLeft, Braces, Keyboard, X, ArrowUpRight } from 'lucide-vue-next'
import CodeEditor from './CodeEditor.vue'
import ToolWorkbench from './ToolWorkbench.vue'

const requestedView = new URLSearchParams(window.location.search).get('view')
const page = ref(['courses', 'notes', 'tools'].includes(requestedView) ? requestedView : 'work')
const catalog = ref(null), language = ref('python'), course = ref('maximum')
const source = ref(''), filename = ref(''), report = ref(null), selected = ref(0), mode = ref('source')
const loading = ref(false), startup = ref(true), error = ref(''), toast = ref(''), preview = ref(false)
const queued = ref(false)
const ai = ref(null), aiBusy = ref(false), aiNotice = ref(''), entries = ref([]), openGroup = ref('')
const cursor = ref({ lineNumber: 1, column: 1 }), editorRef = ref(null), upload = ref(null)
const editorPanel = ref(null)
const shortcuts = ref(null)
const mainContent = ref(null)
const notebookQuery = ref('')
const progress = ref([]), hintCount = ref(0), toolInitial = ref(null)
const reducedMotion = useReducedMotion()
const settle = { duration: 0.24, ease: [0.2, 0.7, 0.25, 1] }
const selectionSpring = { type: 'spring', stiffness: 360, damping: 32 }
const CHECK_DELAY = 800
let revision = 0, aiTicket = 0, toastTimer
let checkTimer = null
let checkInFlight = false
const views = [
  { id: 'work', name: '调试工作台', icon: SquareTerminal },
  { id: 'courses', name: '课程练习', icon: BookOpen },
  { id: 'notes', name: '错题本', icon: NotebookPen },
  { id: 'tools', name: '运行工具', icon: Terminal },
]
const levelLabels = { error: '错误', warning: '警告', hint: '提示' }
const current = computed(() => catalog.value?.courses[course.value])
const courseLanguages = computed(() => current.value?.languages || Object.keys(catalog.value?.languages || {}))
const languageCount = computed(() => Object.keys(catalog.value?.languages || {}).length)
const extensions = computed(() => new Map(Object.entries(catalog.value?.languages || {})
  .flatMap(([key, item]) => (item.extensions || [item.ext]).map(ext => [ext.replace(/^\./, '').toLowerCase(), key]))))
const acceptedFiles = computed(() => [...extensions.value.keys()].map(ext => '.' + ext).join(','))
const lang = computed(() => catalog.value?.languages[language.value])
const currentStarter = computed(() => current.value?.samples[language.value])
const issue = computed(() => report.value?.issues[selected.value])
const diagnosticState = computed(() => {
  if (loading.value) return 'running'
  if (queued.value) return 'queued'
  if (error.value) return 'error'
  if (issue.value) return 'issue'
  return report.value ? 'complete' : 'ready'
})
const liveStatus = computed(() => {
  if (loading.value) return '正在分析代码'
  if (queued.value) return '等待停笔'
  if (error.value) return '检查遇到问题'
  if (report.value) return '结果已更新'
  return '输入代码即可检查'
})
const candidate = computed(() => issue.value?.candidate || ai.value?.candidate || null)
// Only show a two-line excerpt when it describes the complete change.
const lineChange = computed(() => {
  const line = issue.value?.line
  if (!line || !candidate.value) return null
  const before = source.value.trimEnd().split(/\r?\n/)
  const after = candidate.value.trimEnd().split(/\r?\n/)
  const index = line - 1
  if (!before[index]?.trim() || !after[index]?.trim() || before.length !== after.length) return null
  if (before[index] === after[index] || before.some((value, i) => i !== index && value !== after[i])) return null
  return { before: before[index], after: after[index] }
})
const progressByCourse = computed(() => new Map(progress.value.filter(item => item.language === language.value)
  .map(item => [item.course, item])))
const recommended = computed(() => {
  const eligible = Object.entries(catalog.value?.courses || {})
    .filter(([id, task]) => (!task.languages || task.languages.includes(language.value)) && !progressByCourse.value.get(id)?.completed)
  const attempted = eligible.filter(([id]) => progressByCourse.value.has(id))
  const ratio = ([id, task]) => progressByCourse.value.get(id).best_score /
    task.cases.reduce((total, test) => total + (test.weight ?? 1), 0)
  return attempted.sort((a, b) => ratio(a) - ratio(b))[0] || eligible[0]
})
const testRows = computed(() => report.value?.cases.length ? report.value.cases : current.value?.cases || [])
const passed = computed(() => report.value?.cases.filter(c => c.state === 'passed').length || 0)
const failedCase = computed(() => {
  if (!/样例|用例/.test(issue.value?.evidence || '')) return null
  return report.value?.cases.find(row => row.state && row.state !== 'passed') || null
})
const caseSummary = computed(() => {
  if (loading.value) return '运行中'
  if (queued.value) return '等待检查'
  if (report.value?.cases.length) return passed.value + ' / ' + report.value.cases.length + ' 通过'
  if (report.value) return '本次未执行用例'
  return testRows.value.length + ' 个用例待运行'
})
const matchingEntries = computed(() => {
  const query = notebookQuery.value.trim().toLowerCase()
  if (!query) return entries.value
  return entries.value.filter(entry => [entry.topic, entry.title, catalog.value?.languages[entry.language]?.name,
    catalog.value?.courses[entry.course]?.title].some(value => value?.toLowerCase().includes(query)))
})
const searchingNotebook = computed(() => !!notebookQuery.value.trim())
const groups = computed(() => {
  const map = new Map()
  for (const entry of matchingEntries.value) {
    if (!map.has(entry.topic)) map.set(entry.topic, [])
    map.get(entry.topic).push(entry)
  }
  return [...map]
})
const draftsKey = (id = course.value, l = language.value) => 'zhuhang.draft.v1.' + id + '.' + l
function cached(key) { try { return localStorage.getItem(key) } catch { return null } }
function readDraft(id, l) {
  try { return JSON.parse(cached(draftsKey(id, l))) } catch { return null }
}
function mayReplace(id, l, replacement) {
  const previous = readDraft(id, l)?.code
  return !previous?.trim() || previous === replacement || previous === catalog.value.courses[id]?.samples[l] ||
    window.confirm('当前草稿有修改，要用选中的代码替换它吗？')
}
function inform(message) { toast.value = message; clearTimeout(toastTimer); toastTimer = setTimeout(() => toast.value = '', 3200) }
async function api(path, body) {
  const options = body ? {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)} : {}
  const resp = await fetch('/api/' + path, options)
  if (!resp.ok) {
    const message = await resp.json().catch(() => ({}))
    throw new Error(typeof message.detail === 'string' ? message.detail : '这次请求没有完成，请重试。')
  }
  return resp.json()
}
function invalidate() {
  revision++; aiTicket++; report.value = null; preview.value = false
  ai.value = null; aiBusy.value = false; aiNotice.value = ''; selected.value = 0; mode.value = 'source'
  loading.value = false; error.value = ''; hintCount.value = 0
}
function persist() {
  try { localStorage.setItem(draftsKey(), JSON.stringify({code:source.value,filename:filename.value})) } catch {}
}
function edit(value) { if (value === source.value) return; invalidate(); source.value = value; persist() }
function openEditor(id, l = language.value) {
  const supported = catalog.value.courses[id]?.languages
  if (supported && !supported.includes(l)) l = supported[0]
  invalidate(); course.value = id; language.value = l; page.value = 'work'
  const draft = readDraft(id, l)
  filename.value = draft?.filename || catalog.value.courses[id]?.filenames?.[l] || catalog.value.languages[l].file
  source.value = draft?.code ?? (catalog.value.courses[id]?.samples[l] || '')
  cursor.value = {lineNumber:1,column:1}
}
async function getNotebook() { entries.value = (await api('notebook')).entries }
async function getProgress() { progress.value = (await api('progress')).items }
async function go(id) {
  if (id === 'tools' && page.value !== 'tools') toolInitial.value = null
  page.value = id
  if (id === 'notes') try { await getNotebook() } catch(e) { inform(e.message) }
}
async function boot() {
  startup.value = true; error.value = ''
  try {
    catalog.value = await api('catalog')
    const destination = page.value
    openEditor('maximum', 'python')
    page.value = destination
    await Promise.all([getNotebook(), getProgress()])
  } catch(e) { error.value = e.message }
  finally { startup.value = false }
}
function cancelScheduledCheck() {
  clearTimeout(checkTimer)
  checkTimer = null
  queued.value = false
}
function scheduleCheck() {
  cancelScheduledCheck()
  if (page.value !== 'work' || startup.value || !catalog.value || !source.value.trim() || report.value || loading.value) return
  queued.value = true
  checkTimer = setTimeout(() => {
    checkTimer = null
    run()
  }, CHECK_DELAY)
}
async function run() {
  if (checkInFlight || page.value !== 'work' || !source.value.trim()) return
  cancelScheduledCheck()
  checkInFlight = true
  const change = revision
  const isPreview = !!currentStarter.value && source.value === currentStarter.value
  loading.value = true; error.value = ''; report.value = null; preview.value = false
  ai.value = null; aiNotice.value = ''; mode.value = 'source'; aiTicket++; aiBusy.value = false; hintCount.value = 0
  const body = {language:language.value,course:course.value,code:source.value}
  try {
    const result = isPreview ? await api('example/' + body.course + '/' + body.language) : await api('analyze', body)
    if (change !== revision) return
    report.value = result; selected.value = 0; preview.value = isPreview
    if (result.progress) progress.value = result.progress
    if (!isPreview) getNotebook().catch(e => inform('错题本暂未刷新。' + e.message))
  } catch(e) { if (change === revision) error.value = e.message }
  finally {
    checkInFlight = false
    if (change === revision) loading.value = false
    if (queued.value && checkTimer === null) run()
  }
}
function pickIssue(i) {
  selected.value = i; aiTicket++; ai.value = null; aiBusy.value = false; aiNotice.value = ''; mode.value = 'source'
  if (issue.value?.line) jump()
}
async function jump() {
  mode.value = 'source'
  await nextTick()
  editorRef.value?.jump()
  editorPanel.value?.scrollIntoView({ block: 'nearest', behavior: 'instant' })
}
async function showComparison(view) {
  mode.value = view
  await nextTick()
  if (view === 'source' || !editorPanel.value) return
  editorPanel.value.focus({ preventScroll: true })
  const target = window.matchMedia('(max-width: 750px)').matches ? mainContent.value : editorPanel.value
  target.scrollIntoView({ block: target === mainContent.value ? 'start' : 'nearest', behavior: reducedMotion.value ? 'instant' : 'smooth' })
}
async function explain() {
  if (!issue.value || aiBusy.value) return
  const id = ++aiTicket; aiBusy.value = true; aiNotice.value = ''
  try {
    const failed = report.value?.cases.find(c=>c.state==='wrong')
    const evidence = failed ? ' 实际样例：输入 '+failed.stdin+'，输出 '+(failed.actual||'空')+'，预期 '+failed.expected+'。' : ''
    const data = await api('tutor',{language:language.value,course:course.value,code:source.value,
      title:issue.value.title,detail:(issue.value.detail+evidence).slice(0,2000),line:issue.value.line,
      known_fix:issue.value.candidate && issue.value.line ? issue.value.candidate.split('\n')[issue.value.line-1]?.slice(0,1000) : null})
    if (id === aiTicket) ai.value = data
  } catch(e) { if (id === aiTicket) aiNotice.value = e.message }
  finally { if (id === aiTicket) aiBusy.value = false }
}
function applyCandidate() {
  const next = candidate.value
  if (!next) return
  edit(next)
}
async function importFile(e) {
  const f = e.target.files?.[0]; e.target.value = ''; if (!f) return
  const ext = f.name.split('.').pop().toLowerCase()
  const key = extensions.value.get(ext)
  if (!key) return inform('无法识别文件扩展名，请在编辑器中选择语言并粘贴代码。')
  if (f.size > 65536) return inform('文件超过 64 KB，请选择单个课程源文件。')
  try {
    const text = new TextDecoder('utf-8', {fatal:true}).decode(await f.arrayBuffer()).replace(/\r\n?/g,'\n')
    if (text.length > 24000 || text.includes('\0')) return inform('请选择不超过 24,000 个字符的 UTF-8 文本。')
    const destination = courseLanguages.value.includes(key) ? course.value : 'free'
    if (!mayReplace(destination, key, text)) return
    openEditor(destination, key); filename.value = f.name; source.value = text; persist(); inform('已导入 ' + f.name)
  } catch { inform('无法读取文件，请使用 UTF-8 编码保存后再试。') }
}
function resetStarter() {
  if (!current.value) return
  if (source.value !== current.value.samples[language.value] && !window.confirm('用该题的起始代码替换当前草稿？')) return
  edit(current.value.samples[language.value])
  filename.value = current.value.filenames?.[language.value] || lang.value.file
  persist(); inform('已载入练习起始代码')
}
function revisit(entry) {
  if (!mayReplace(entry.course, entry.language, entry.source)) return
  openEditor(entry.course, entry.language)
  edit(entry.source); page.value = 'work'; inform('已载入历史代码，可修改后重新检测')
}
function openToolWithSource() {
  toolInitial.value = { language: language.value, code: source.value, filename: filename.value }
  page.value = 'tools'
}
function editToolSource({ language: key, code, filename: name }) {
  if (!mayReplace('free', key, code)) return
  openEditor('free', key); filename.value = name || lang.value.file; edit(code); persist()
}
function stateLabel(row) { return {passed:'通过',wrong:'输出不符',runtime:'运行中断',timeout:'超时',limit:'输出过长'}[row.state] || '待运行' }
onMounted(boot)
watch([source, course, language, page, startup], scheduleCheck, { flush: 'post' })
watch(page, async (value, previous) => {
  const url = new URL(window.location.href)
  if (value === 'work') url.searchParams.delete('view')
  else url.searchParams.set('view', value)
  if (url.href !== window.location.href) window.history.replaceState(window.history.state, '', url)
  if (previous) {
    await nextTick()
    window.scrollTo({ top: 0, behavior: 'instant' })
    mainContent.value?.focus({ preventScroll: true })
  }
}, { immediate: true })
onBeforeUnmount(() => {
  revision++
  cancelScheduledCheck()
  clearTimeout(toastTimer)
})
</script>

<template>
  <MotionConfig reduced-motion="user" :skip-animations="reducedMotion">
    <a class="skip-link" href="#main-content">跳到主要内容</a>
    <div class="shell">
      <aside class="rail">
        <button type="button" class="brand" aria-label="逐行首页" @click="go('work')">
          <img src="/mark.svg" alt="" width="35" height="35">
          <strong>逐行</strong>
        </button>
        <nav aria-label="工作区导航">
          <button v-for="view in views" :key="view.id" class="nav-item"
            :aria-current="page === view.id ? 'page' : undefined" @click="go(view.id)">
            <template v-if="page === view.id">
              <span v-if="reducedMotion" class="nav-highlight" aria-hidden="true"></span>
              <Motion v-else as="span" class="nav-highlight" layout-id="active-workspace"
                :transition="selectionSpring" aria-hidden="true"/>
            </template>
            <component :is="view.icon" :size="21" aria-hidden="true"/>
            <span class="nav-label">{{ view.name }}</span>
            <small v-if="view.id === 'notes' && entries.length">{{ entries.length }}</small>
          </button>
        </nav>
        <button class="shortcuts-link" title="查看快捷键" aria-haspopup="dialog" @click="shortcuts.showModal()">
          <Keyboard :size="20" aria-hidden="true"/><span>快捷键</span>
        </button>
      </aside>

      <main id="main-content" ref="mainContent" class="sheet" tabindex="-1">
        <Motion :key="page" class="page-surface"
          :initial="reducedMotion ? false : { opacity: 0.6 }" :animate="{ opacity: 1 }" :transition="settle">
          <div v-if="!catalog" class="loading-view">
            <LoaderCircle v-if="startup" class="spin"/>
            <h1>{{ startup ? '正在打开工作台' : '暂时无法打开工作台' }}</h1>
            <p v-if="error">{{ error }}</p>
            <button v-if="error" class="quiet" @click="boot">重新连接</button>
          </div>

          <template v-else-if="page === 'work'">
            <section class="page-title work-title" aria-label="当前任务">
              <div class="task-info">
                <div class="task-name">
                  <h1>{{ current?.title || '自由检测' }}</h1>
                  <span v-if="current" class="topic-label">{{ current.topic }}</span>
                  <span v-if="current?.source" class="source-tag">{{ current.source.name }}</span>
                </div>
                <p>{{ current?.description || '粘贴或导入源文件，检查语法、类型和常见写法。' }}</p>
              </div>
              <div class="page-actions">
                <button v-if="current" class="text-button free-action" @click="openEditor('free')">
                  <Braces :size="16"/>自由检测
                </button>
                <button class="quiet switch-task" @click="go('courses')">
                  <ArrowRightLeft :size="15"/>{{ current ? '切换练习' : '选择课程练习' }}
                </button>
                <button v-if="mode === 'diff'" class="primary apply-button" @click="applyCandidate"><Check :size="17"/>应用并复查</button>
                <button v-else-if="mode === 'attempt'" class="quiet" @click="mode = 'source'"><ArrowLeft :size="15"/>返回编辑</button>
                <div v-else class="live-check" :data-state="diagnosticState" role="status">
                  <Activity :size="17" aria-hidden="true"/>
                  <div><strong>实时检查</strong><small>{{ liveStatus }}</small></div>
                </div>
              </div>
            </section>

            <div class="workspace-grid" :class="{ 'free-workspace': !current }">
              <section ref="editorPanel" class="editor-panel panel" aria-label="代码编辑器" tabindex="-1">
                <div class="panel-title editor-heading" :class="{ checking: loading }">
                  <div class="filename" :title="filename">
                    <FileCode2 :size="17" aria-hidden="true"/><h2>{{ filename }}</h2>
                  </div>
                  <div class="editor-tools">
                    <label class="language-picker">
                      <select aria-label="编程语言" :value="language" @change="openEditor(course, $event.target.value)">
                        <option v-for="key in courseLanguages" :key="key" :value="key">{{ catalog.languages[key].name }}</option>
                      </select>
                      <ChevronDown :size="14" aria-hidden="true"/>
                    </label>
                    <span class="tool-divider" aria-hidden="true"></span>
                    <button class="icon-action import-action" @click="upload?.click()" title="导入文件" aria-label="导入文件">
                      <FileUp :size="16"/><span>导入文件</span>
                    </button>
                    <button v-if="source.trim()" class="icon-action" @click="openToolWithSource" title="在运行工具打开" aria-label="在运行工具打开">
                      <Terminal :size="17"/>
                    </button>
                    <button v-if="mode !== 'source'" class="icon-action" @click="mode = 'source'" title="返回源代码" aria-label="返回源代码">
                      <ArrowLeft :size="17"/>
                    </button>
                    <button v-else-if="current" class="icon-action" @click="resetStarter" title="载入示例" aria-label="载入示例">
                      <RotateCcw :size="15"/>
                    </button>
                  </div>
                  <input ref="upload" type="file" hidden :accept="acceptedFiles" @change="importFile">
                </div>
                <div class="editor-surface">
                  <Motion v-if="mode !== 'source'" class="diff-caption"
                    :initial="reducedMotion ? false : { opacity: 0.4, clipPath: 'inset(0 0 85% 0)' }"
                    :animate="{ opacity: 1, clipPath: 'inset(0 0 0% 0)' }" :transition="settle">
                    <span>原始代码</span><span>{{ mode === 'attempt' ? '我的提交' : '候选修复' }}</span>
                  </Motion>
                  <CodeEditor ref="editorRef" :value="mode === 'attempt' ? currentStarter : source" :language="lang.monaco || language"
                    :issues="mode === 'attempt' ? [] : report?.issues" :line="issue?.line" :column="issue?.column"
                    :diff="mode !== 'source'" :candidate="mode === 'attempt' ? source : candidate"
                    :modified-label="mode === 'attempt' ? '我的提交' : undefined" @update:value="edit" @cursor="cursor = $event"/>
                  <div class="code-status">
                    <span class="engine"><i :class="{ offline: !catalog.sandbox }"></i>{{ catalog.sandbox ? catalog.runnerName + '就绪' : '仅静态检查' }}</span>
                    <span class="languages-count">{{ current ? '本题支持 ' + courseLanguages.length : '支持 ' + languageCount }} 种语言</span>
                    <span v-if="mode === 'source'">行 {{ cursor.lineNumber }}，列 {{ cursor.column }}</span><span>UTF-8</span>
                  </div>
                </div>
              </section>

              <section class="diagnostic-panel panel" aria-labelledby="diagnostic-title">
                <div class="panel-title diagnostic-heading">
                  <div><ScanLine :size="19"/><h2 id="diagnostic-title">诊断结果</h2></div>
                  <span v-if="report && !loading && !error" class="count" aria-live="polite">{{ report.issues.length }} 项诊断</span>
                </div>
                <Motion :key="diagnosticState" class="diag-content" :aria-busy="loading"
                  :initial="reducedMotion ? false : { opacity: 0.48, y: 6 }"
                  :animate="{ opacity: 1, y: 0 }" :transition="settle">
                  <div v-if="loading" class="state-box" role="status"><LoaderCircle class="spin" :size="24"/><h3>正在检查代码</h3><p>正在分析语法和适用的课程用例。</p></div>
                  <div v-else-if="error" class="state-box" role="alert"><CircleAlert :size="24"/><h3>检查未完成</h3><p>{{ error }}</p><button class="quiet" @click="run()">重新连接</button></div>
                  <template v-else-if="issue">
                    <div v-if="report.issues.length > 1" class="issue-list" aria-label="选择诊断">
                      <button v-for="(item, index) in report.issues" :key="index" class="issue-option"
                        :aria-pressed="index === selected" @click="pickIssue(index)">
                        <component :is="item.level === 'error' ? CircleAlert : item.level === 'warning' ? TriangleAlert : CircleDashed"
                          :class="'issue-' + item.level" :size="14"/>
                        <span>{{ item.title }}</span><small v-if="item.line">第 {{ item.line }} 行</small>
                      </button>
                    </div>
                    <Motion :key="selected" as="article"
                      :initial="reducedMotion || report.issues.length === 1 ? false : { opacity: 0.55 }"
                      :animate="{ opacity: 1 }" :transition="settle">
                      <div class="issue-meta">
                        <span class="issue-source" :class="'issue-' + issue.level">
                          <component :is="issue.level === 'error' ? CircleAlert : issue.level === 'warning' ? TriangleAlert : CircleDashed" :size="14"/>
                          {{ levelLabels[issue.level] }} · {{ issue.evidence }}
                        </span>
                        <button v-if="issue.line" class="location" title="在编辑器中定位" @click="jump">
                          <LocateFixed :size="14"/>第 {{ issue.line }} 行 <span v-if="issue.column > 1">· 第 {{ issue.column }} 列</span><ArrowUpRight :size="13"/>
                        </button>
                      </div>
                      <h3 class="issue-title">{{ issue.title }}</h3>
                      <p v-if="issue.topic && issue.topic !== current?.topic" class="issue-topic">{{ issue.topic }}</p>
                      <p class="explanation">{{ issue.detail }}</p>

                      <div v-if="failedCase" class="case-evidence" aria-label="触发问题的用例">
                        <div class="evidence-title"><FlaskConical :size="14"/>{{ failedCase.label }}<span>{{ stateLabel(failedCase) }}</span></div>
                        <dl><div><dt>输入</dt><dd>{{ failedCase.stdin || '无输入' }}</dd></div>
                          <div><dt>实际输出</dt><dd class="unexpected">{{ failedCase.actual || '空输出' }}</dd></div>
                          <div><dt>预期输出</dt><dd class="expected">{{ failedCase.expected }}</dd></div></dl>
                      </div>
                      <details v-if="issue.raw"><summary>查看原始提示</summary><pre>{{ issue.raw }}</pre></details>
                      <details v-if="issue.friendly"><summary>语法说明 · {{ issue.friendly.source }}</summary>
                        <p v-if="issue.friendly.hint" class="note">{{ issue.friendly.hint }}</p><pre v-if="issue.friendly.explanation">{{ issue.friendly.explanation }}</pre>
                      </details>

                      <section v-if="lineChange" class="change-preview" aria-label="单行修复建议">
                        <h4><GitCompareArrows :size="16"/>修改建议</h4>
                        <div class="patch">
                          <div class="removed"><span aria-label="原始行">−</span><code>{{ lineChange.before }}</code></div>
                          <div class="added"><span aria-label="修改后">+</span><code>{{ lineChange.after }}</code></div>
                        </div>
                      </section>
                      <div class="diag-actions" v-if="candidate || catalog.model">
                        <button v-if="candidate" class="quiet" :aria-pressed="mode === 'diff'" @click="showComparison(mode === 'diff' ? 'source' : 'diff')">
                          <GitCompareArrows :size="16"/>{{ mode === 'diff' ? '查看源代码' : '对比修复' }}
                        </button>
                        <button v-if="catalog.model" class="quiet ai-action" :title="catalog.model" :disabled="aiBusy" @click="explain">
                          <LoaderCircle v-if="aiBusy" :size="15" class="spin"/><Sparkles v-else :size="15"/>{{ aiBusy ? '讲解中' : 'AI 讲解' }}
                        </button>
                      </div>
                      <p v-if="issue.verified" class="verified"><CircleCheck :size="15"/>候选修复已通过 {{ issue.verified }} 个用例</p>
                      <div v-if="ai" class="tutor" role="status"><strong><Sparkles :size="14"/>{{ ai.model }} 讲解</strong><p>{{ ai.explanation }}</p><small v-if="!issue.candidate && ai.candidate">模型修改建议待运行复查</small></div>
                      <p v-if="aiNotice" class="note" role="status">{{ aiNotice }}</p>
                    </Motion>
                  </template>
                  <div v-else-if="report" class="state-box" role="status">
                    <CircleCheck class="state-check" :size="32"/>
                    <h3>{{ report.cases.length && passed === report.cases.length ? '当前样例全部通过' : lang.capabilities?.diagnostics === 'runtime' ? '等待运行检查' : '代码检查已完成' }}</h3>
                    <p>{{ report.note || (report.cases.length ? '可在测试用例中核对每组实际输出。' : '当前规则没有发现问题。') }}</p>
                  </div>
                  <div v-else class="state-box">
                    <ScanLine :size="25"/>
                    <h3>{{ queued ? '准备检查当前代码' : '输入代码即可开始' }}</h3>
                    <p>{{ queued ? '停止输入片刻后，工作台会自动更新诊断。' : '粘贴代码或导入文件，错误位置和修复建议会显示在这里。' }}</p>
                  </div>
                  <p v-if="issue && report?.note && !loading && !error" class="note">{{ report.note }}</p>
                  <button v-if="report?.grade?.passed && currentStarter && source !== currentStarter && mode !== 'attempt'" class="quiet compact submission-diff"
                    @click="showComparison('attempt')"><GitCompareArrows :size="15"/>对比我的修改</button>
                  <div v-if="report?.hints?.length && !loading && !error" class="learning-hints">
                    <ol v-if="hintCount" aria-live="polite">
                      <li v-for="tip in report.hints.slice(0, hintCount)" :key="tip">{{ tip }}</li>
                    </ol>
                    <button v-if="hintCount < report.hints.length" class="text-button" @click="hintCount++">
                      <Lightbulb :size="15"/>{{ hintCount ? '下一步提示' : '逐步提示' }}<ChevronRight :size="14"/>
                    </button>
                  </div>
                </Motion>
                <div class="diag-footer" :data-state="loading ? 'running' : error ? 'error' : report && !issue ? 'complete' : 'ready'">
                  <span class="tiny-dot" aria-hidden="true"></span>
                  {{ loading ? '正在分析当前代码' : queued ? '编辑后自动检查' : error ? '修改代码后会自动重试' : preview ? '示例诊断' : report ? '已检查当前代码' : '等待输入' }}
                </div>
              </section>

              <section v-if="current" class="cases-panel panel" aria-labelledby="cases-title">
                <div class="panel-title">
                  <div><FlaskConical :size="17"/><h2 id="cases-title">测试用例</h2></div>
                  <div class="cases-summary">
                    <div class="case-track" aria-hidden="true">
                      <i v-for="row in testRows" :key="row.label">
                        <Motion as="span" :class="row.state" :initial="false"
                          :animate="{ scaleX: !loading && row.state ? 1 : 0 }" :transition="reducedMotion ? { duration: 0 } : settle"/>
                      </i>
                    </div>
                    <span>{{ caseSummary }}</span>
                    <span v-if="report?.grade && !loading" class="course-score">{{ report.grade.score }} / {{ report.grade.total }} 分</span>
                  </div>
                </div>
                <div class="table-wrap">
                  <table>
                    <thead><tr><th scope="col">用例</th><th scope="col">输入</th><th scope="col">预期输出</th><th scope="col">实际输出</th><th scope="col" class="duration">耗时</th><th scope="col">结果</th></tr></thead>
                    <tbody :class="{ 'cases-revealed': report?.cases.length && !loading }">
                      <tr v-for="(row, index) in testRows" :key="row.label" :style="{ '--order': Math.min(index, 6) }" :class="{ 'row-attention': !loading && row.state && row.state !== 'passed' }">
                        <th scope="row">{{ row.label }}</th><td><code>{{ row.stdin || '—' }}</code></td><td><code>{{ row.expected }}</code></td>
                        <td><code>{{ !loading && row.state ? (row.actual || '空输出') : '—' }}</code></td>
                        <td class="duration">{{ !loading && row.ms != null ? row.ms + ' ms' : '—' }}</td>
                        <td><span class="case-state" :class="loading ? null : row.state">
                          <component :is="loading ? Clock3 : row.state === 'passed' ? CircleCheck : row.state ? CircleAlert : CircleDashed" :size="14"/>
                          {{ loading ? '运行中' : row.state ? stateLabel(row) : report ? '未执行' : '待运行' }}
                        </span></td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          </template>

          <template v-else-if="page === 'courses'">
            <div class="page-title"><div><h1>课程练习</h1><p>按测试用例评分，练习进度按编程语言保存。</p></div></div>
            <section v-if="recommended" class="assignment">
              <div class="assignment-icon"><GraduationCap :size="19"/></div>
              <div class="assignment-info"><div class="assignment-name"><h2>推荐下一题</h2></div>
                <p>{{ recommended[1].title }} · {{ lang.name }}</p></div>
              <div class="assignment-actions"><button class="quiet" @click="openEditor(recommended[0])">开始练习<ChevronRight :size="14"/></button></div>
            </section>
            <section class="collection panel" aria-labelledby="course-title">
              <div class="panel-title"><div><BookOpen :size="17"/><h2 id="course-title">程序设计基础</h2></div><span class="count">{{ Object.keys(catalog.courses).length }} 道练习</span></div>
              <article v-for="(exercise, key) in catalog.courses" :key="key" class="course-row">
                <div class="row-icon"><Code2 :size="19" aria-hidden="true"/></div>
                <div class="course-info"><div><h3>{{ exercise.title }}</h3><span class="topic-label">{{ exercise.topic }}</span>
                  <span v-if="exercise.source" class="source-tag">{{ exercise.source.name }}</span></div><p>{{ exercise.description }}</p>
                  <small><ListChecks :size="14"/>{{ exercise.cases.length }} 个用例<span>·</span>{{ Object.keys(exercise.samples).length }} 种语言
                    <span v-if="progressByCourse.get(key)" class="course-progress">{{ progressByCourse.get(key).completed ? '已通过' : '练习中' }} · {{ progressByCourse.get(key).attempts }} 次验证</span>
                  </small></div>
                <button class="quiet" :aria-label="'进入练习 · ' + exercise.title" @click="openEditor(key)">进入练习<ChevronRight :size="15"/></button>
              </article>
            </section>
          </template>

          <ToolWorkbench v-else-if="page === 'tools'" :catalog="catalog" :initial="toolInitial" @edit-source="editToolSource"/>

          <template v-else>
            <div class="page-title"><div><h1>错题本</h1><p>按知识点回顾错误，打开当时的代码重新练习。</p></div></div>
            <section class="collection panel" aria-labelledby="notebook-title">
              <div class="panel-title"><div><Layers3 :size="17"/><h2 id="notebook-title">知识点归纳</h2></div><span class="count">{{ entries.length }} 条记录</span></div>
              <div v-if="entries.length" class="notes-toolbar">
                <label class="search-box"><Search :size="16" aria-hidden="true"/><input v-model="notebookQuery" type="search" aria-label="搜索错题" placeholder="搜索知识点、错题或语言"></label>
                <span v-if="searchingNotebook">{{ matchingEntries.length }} 条匹配</span>
              </div>
              <div v-if="!entries.length" class="empty-notes"><NotebookPen :size="27"/><h3>还没有错题</h3><p>运行检测后发现的问题会自动归入相应的知识点。</p><button class="quiet" @click="go('work')">去调试工作台</button></div>
              <div v-else-if="!groups.length" class="empty-notes"><Search :size="25"/><h3>没有匹配的错题</h3><p>试试知识点名称或编程语言。</p><button class="quiet" @click="notebookQuery = ''">清除搜索</button></div>
              <div class="topic" v-for="[title, items] in groups" :key="title">
                <component :is="searchingNotebook ? 'div' : 'button'" class="topic-toggle"
                  :aria-expanded="searchingNotebook ? undefined : openGroup === title" @click="!searchingNotebook && (openGroup = openGroup === title ? '' : title)">
                  <span><NotebookPen :size="16"/>{{ title }}</span><span>{{ items.length }} 条 <ChevronDown v-if="!searchingNotebook" :size="16"/></span>
                </component>
                <div class="topic-body" :inert="openGroup !== title && !searchingNotebook"
                  :class="{ expanded: openGroup === title || searchingNotebook }">
                  <div class="history-list">
                    <article v-for="entry in items" :key="entry.fingerprint" class="history-row">
                      <div><strong>{{ entry.title }}</strong><p>{{ catalog.languages[entry.language].name }} · {{ catalog.courses[entry.course]?.title || '自由检测' }}{{ entry.line ? ' · 第 ' + entry.line + ' 行' : '' }}</p></div>
                      <button class="quiet" @click="revisit(entry)">重新练习<ChevronRight :size="14"/></button>
                    </article>
                  </div>
                </div>
              </div>
            </section>
          </template>
        </Motion>
      </main>
      <dialog ref="shortcuts" class="shortcuts-dialog" aria-labelledby="shortcuts-title"
        @click.self="shortcuts.close()">
        <div>
          <header><h2 id="shortcuts-title">快捷键</h2>
            <button type="button" autofocus class="icon-action" aria-label="关闭快捷键" @click="shortcuts.close()"><X :size="18"/></button>
          </header>
          <dl>
            <div><dt>在运行工具中执行</dt><dd><kbd>Ctrl</kbd><kbd>Enter</kbd></dd></div>
            <div><dt>查找代码</dt><dd><kbd>Ctrl</kbd><kbd>F</kbd></dd></div>
            <div><dt>跳转到行</dt><dd><kbd>Ctrl</kbd><kbd>G</kbd></dd></div>
            <div><dt>切换行注释</dt><dd><kbd>Ctrl</kbd><kbd>/</kbd></dd></div>
            <div><dt>关闭此窗口</dt><dd><kbd>Esc</kbd></dd></div>
          </dl>
        </div>
      </dialog>
      <AnimatePresence>
        <Motion v-if="toast" key="toast" role="status" class="toast"
          :initial="reducedMotion ? false : { opacity: 0, y: 8 }" :animate="{ opacity: 1, y: 0 }"
          :exit="{ opacity: 0 }" :transition="reducedMotion ? { duration: 0 } : settle">{{ toast }}</Motion>
      </AnimatePresence>
    </div>
  </MotionConfig>
</template>

