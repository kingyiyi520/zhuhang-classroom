<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  value: String,
  language: String,
  candidate: String,
  modifiedLabel: { type: String, default: '候选修复代码' },
  diff: Boolean,
  issues: { type: Array, default: () => [] },
  line: Number,
  column: Number,
  runShortcut: Boolean,
})
const emit = defineEmits(['update:value', 'cursor', 'run'])
const host = ref(null)
const textEditor = ref(null)
const fallback = ref(false)
const ready = ref(false)
const comparing = computed(() => props.diff && typeof props.candidate === 'string')

const options = {
  theme: 'classroom',
  automaticLayout: true,
  minimap: { enabled: false },
  fontFamily: '"IBM Plex Mono", Consolas, monospace',
  fontSize: 15,
  lineHeight: 26,
  padding: { top: 18, bottom: 18 },
  scrollBeyondLastLine: false,
  lineNumbersMinChars: 3,
  lineDecorationsWidth: 12,
  renderLineHighlight: 'line',
  folding: false,
  contextmenu: false,
  scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8 },
  wordWrap: 'on',
  wrappingIndent: 'same',
  glyphMargin: false,
  fixedOverflowWidgets: true,
  overviewRulerLanes: 0,
}

let api, editor, sourceModel, candidateModel, sourceListener, diffListener, diagnostics, sourceView
let comparisonModel
let mounted = true
let lineFocus, focusTimer

function clearLineFocus() {
  clearTimeout(focusTimer)
  lineFocus?.clear()
}

function disposeView() {
  clearLineFocus()
  lineFocus = null
  diffListener?.dispose()
  diagnostics?.clear()
  if (comparisonModel) {
    // Cancel the diff worker before releasing the text models it reads.
    editor.setModel(null)
    comparisonModel.dispose()
    comparisonModel = null
  }
  editor?.dispose()
  candidateModel?.dispose()
  editor = candidateModel = diagnostics = diffListener = null
}

function decorate() {
  if (!sourceModel) return
  clearLineFocus()
  const severities = { error: api.MarkerSeverity.Error, warning: api.MarkerSeverity.Warning, hint: api.MarkerSeverity.Hint }
  const markedLines = new Map()
  const markers = []
  for (const issue of props.issues) {
    const { line, level } = issue
    const severity = severities[level]
    if (!severity || !Number.isInteger(line) || line < 1 || line > sourceModel.getLineCount()) continue

    const lastColumn = sourceModel.getLineMaxColumn(line)
    const hasColumn = Number.isInteger(issue.column) && issue.column > 1
    const firstColumn = sourceModel.getLineFirstNonWhitespaceColumn(line) || 1
    let startColumn = hasColumn ? Math.min(issue.column, Math.max(1, lastColumn - 1)) : firstColumn
    let endColumn = hasColumn ? Math.min(startColumn + 1, lastColumn) : lastColumn
    if (hasColumn && issue.column < lastColumn) {
      const word = sourceModel.getWordAtPosition({ lineNumber: line, column: startColumn })
      if (word && startColumn < word.endColumn) {
        startColumn = word.startColumn
        endColumn = word.endColumn
      }
    }
    markers.push({ startLineNumber: line, endLineNumber: line, startColumn, endColumn, severity, message: issue.title })
    if (!markedLines.has(line) || severity > severities[markedLines.get(line)]) markedLines.set(line, level)
  }
  api.editor.setModelMarkers(sourceModel, 'zhuhang', markers)
  diagnostics?.set(Array.from(markedLines, ([line, level]) => ({
    range: new api.Range(line, 1, line, 1),
    options: {
      isWholeLine: true,
      className: 'diagnostic-line diagnostic-' + level,
      linesDecorationsClassName: 'diagnostic-gutter diagnostic-' + level,
    },
  })))
}

function jump() {
  if (comparing.value || !props.line) return
  if (editor && sourceModel) {
    const position = sourceModel.validatePosition({ lineNumber: props.line, column: props.column || 1 })
    editor.setPosition(position)
    editor.revealPositionInCenterIfOutsideViewport(position)
    editor.focus()
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      clearLineFocus()
      const line = position.lineNumber
      lineFocus.set([{
        range: new api.Range(line, 1, line, 1),
        options: { isWholeLine: true, className: 'located-line' },
      }])
      focusTimer = setTimeout(clearLineFocus, 650)
    }
  } else if (textEditor.value) {
    const lines = (props.value || '').split('\n')
    const row = Math.min(props.line, lines.length) - 1
    const col = Math.min(props.column || 1, lines[row].length + 1) - 1
    const position = lines.slice(0, row).reduce((offset, line) => offset + line.length + 1, 0) + col
    textEditor.value.focus()
    textEditor.value.setSelectionRange(position, position)
  }
}

function showComparison() {
  candidateModel = api.editor.createModel(props.candidate, props.language)
  editor = api.editor.createDiffEditor(host.value, {
    ...options,
    readOnly: true,
    originalEditable: false,
    renderSideBySide: true,
    renderSideBySideInlineBreakpoint: 540,
    useInlineViewWhenSpaceIsLimited: true,
    renderOverviewRuler: false,
    diffWordWrap: 'on',
    diffCodeLens: false,
  })
  editor.getOriginalEditor().updateOptions({ ariaLabel: '原始代码', renderValidationDecorations: 'on' })
  editor.getModifiedEditor().updateOptions({ ariaLabel: props.modifiedLabel })
  comparisonModel = editor.createViewModel({ original: sourceModel, modified: candidateModel })
  editor.setModel(comparisonModel)
  decorate()
  diffListener = editor.onDidUpdateDiff(() => {
    const change = editor.getLineChanges()?.[0]
    if (!change) return
    const modified = editor.getModifiedEditor()
    const line = props.line || change.modifiedStartLineNumber
    const position = candidateModel.validatePosition({ lineNumber: line, column: 1 })
    modified.revealPositionInCenterIfOutsideViewport(position)
    diffListener?.dispose()
  })
}

function showSource() {
  editor = api.editor.create(host.value, { ...options, model: sourceModel, ariaLabel: '代码编辑器' })
  diagnostics = editor.createDecorationsCollection()
  lineFocus = editor.createDecorationsCollection()
  if (sourceView) editor.restoreViewState(sourceView)
  const publishCursor = () => emit('cursor', editor.getPosition())
  editor.onDidChangeCursorPosition(publishCursor)
  if (props.runShortcut) editor.addCommand(api.KeyMod.CtrlCmd | api.KeyCode.Enter, () => emit('run'))
  publishCursor()
  decorate()
}

function renderView() {
  if (!api || !host.value || !mounted) return
  if (editor && diagnostics) sourceView = editor.saveViewState()
  disposeView()
  if (comparing.value) showComparison()
  else showSource()
}

onMounted(async () => {
  try {
    api = (await import('./monaco.js')).default
    await nextTick()
    if (!mounted) return
    sourceModel = api.editor.createModel(props.value || '', props.language)
    sourceListener = sourceModel.onDidChangeContent(() => {
      const value = sourceModel.getValue()
      if (value !== props.value) emit('update:value', value)
    })
    renderView()
    ready.value = true
  } catch (error) {
    console.warn('代码编辑器加载失败，已切换到文本输入。', error)
    fallback.value = true
  }
})
watch(() => props.value, value => {
  if (sourceModel && sourceModel.getValue() !== value) sourceModel.setValue(value || '')
})
watch(() => props.language, language => {
  if (sourceModel) api.editor.setModelLanguage(sourceModel, language)
  if (candidateModel) api.editor.setModelLanguage(candidateModel, language)
})
watch(comparing, renderView, { flush: 'post' })
watch(() => props.candidate, candidate => {
  if (comparing.value && candidateModel && candidateModel.getValue() !== candidate) candidateModel.setValue(candidate)
})
watch(() => props.issues, decorate, { flush: 'post' })
onBeforeUnmount(() => {
  mounted = false
  disposeView()
  sourceListener?.dispose()
  sourceModel?.dispose()
})
defineExpose({ jump })
</script>

<template>
  <div v-show="!fallback" ref="host" class="editor-host" :class="{ comparing }" :aria-busy="!ready"></div>
  <template v-if="fallback">
    <textarea
      v-if="!comparing"
      ref="textEditor"
      class="editor-fallback"
      aria-label="代码编辑器"
      :value="value"
      spellcheck="false"
      autocapitalize="off"
      @input="emit('update:value', $event.target.value)"
    ></textarea>
    <div v-else class="fallback-diff">
      <pre aria-label="原始代码">{{ value }}</pre>
      <pre :aria-label="modifiedLabel">{{ candidate }}</pre>
    </div>
  </template>
</template>
