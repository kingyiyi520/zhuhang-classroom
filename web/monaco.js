import * as editorApi from 'monaco-editor/esm/vs/editor/editor.api'
import worker from 'monaco-editor/esm/vs/editor/editor.worker?worker'
import 'monaco-editor/esm/vs/base/browser/ui/codicons/codicon/codicon.css'
import 'monaco-editor/esm/vs/editor/contrib/comment/browser/comment'
import 'monaco-editor/esm/vs/editor/contrib/find/browser/findController'
import 'monaco-editor/esm/vs/editor/standalone/browser/quickAccess/standaloneGotoLineQuickAccess'
import 'monaco-editor/esm/vs/basic-languages/python/python.contribution'
import 'monaco-editor/esm/vs/basic-languages/cpp/cpp.contribution'
import 'monaco-editor/esm/vs/basic-languages/java/java.contribution'
import 'monaco-editor/esm/vs/basic-languages/javascript/javascript.contribution'
import 'monaco-editor/esm/vs/basic-languages/typescript/typescript.contribution'
import 'monaco-editor/esm/vs/basic-languages/go/go.contribution'
import 'monaco-editor/esm/vs/basic-languages/rust/rust.contribution'
import 'monaco-editor/esm/vs/basic-languages/csharp/csharp.contribution'
import 'monaco-editor/esm/vs/basic-languages/php/php.contribution'
import 'monaco-editor/esm/vs/basic-languages/ruby/ruby.contribution'
import 'monaco-editor/esm/vs/basic-languages/lua/lua.contribution'
import 'monaco-editor/esm/vs/basic-languages/shell/shell.contribution'
import 'monaco-editor/esm/vs/basic-languages/perl/perl.contribution'
import 'monaco-editor/esm/vs/basic-languages/sql/sql.contribution'
import 'monaco-editor/esm/vs/basic-languages/r/r.contribution'
import 'monaco-editor/esm/vs/basic-languages/kotlin/kotlin.contribution'
import 'monaco-editor/esm/vs/basic-languages/scala/scala.contribution'
import 'monaco-editor/esm/vs/basic-languages/pascal/pascal.contribution'
import 'monaco-editor/esm/vs/basic-languages/tcl/tcl.contribution'

self.MonacoEnvironment = { getWorker: () => new worker() }
editorApi.editor.defineTheme('classroom', {
  base: 'vs-dark', inherit: true,
  rules: [
    { token: 'keyword', foreground: 'CEAAFF' }, { token: 'keyword.control', foreground: 'CEAAFF' },
    { token: 'string', foreground: 'A8CFF3' }, { token: 'number', foreground: 'F5C88A' },
    { token: 'comment', foreground: '8C94A3', fontStyle: 'italic' },
    { token: 'type', foreground: '91CBDC' }, { token: 'type.identifier', foreground: '91CBDC' },
    { token: 'identifier', foreground: 'E9EBF0' }, { token: 'delimiter', foreground: 'BAC2D0' },
    { token: 'operator', foreground: 'BAC2D0' },
  ],
  colors: {
    'editor.background': '#141419',
    'editor.foreground': '#E9EBF0',
    'editorGutter.background': '#141419',
    'editorLineNumber.foreground': '#8C94A3',
    'editorLineNumber.activeForeground': '#E9EBF0',
    'editor.lineHighlightBackground': '#20202a',
    'editorCursor.foreground': '#c9b9ff',
    'editor.selectionBackground': '#3e315b',
    'editor.inactiveSelectionBackground': '#2f2842',
    'editor.selectionHighlightBackground': '#59478160',
    'editorWhitespace.foreground': '#464D5B',
    'editorIndentGuide.background1': '#2A2E36',
    'editorIndentGuide.activeBackground1': '#687389',
    'editorBracketMatch.background': '#342c4b',
    'editorBracketMatch.border': '#9281b7',
    'editorError.foreground': '#FFA3A5',
    'editorWarning.foreground': '#EFBD8F',
    'editorHint.foreground': '#9DB9FF',
    'editorWidget.background': '#21212a',
    'editorWidget.border': '#3A414D',
    'editorSuggestWidget.selectedBackground': '#29243c',
    'editorHoverWidget.background': '#21212a',
    'editorHoverWidget.border': '#3A414D',
    'scrollbarSlider.background': '#ABB6CD2F',
    'scrollbarSlider.hoverBackground': '#ABB6CD55',
    'scrollbarSlider.activeBackground': '#ABB6CD74',
    'diffEditor.border': '#3A414D',
    'diffEditor.insertedLineBackground': '#3e628642',
    'diffEditor.removedLineBackground': '#9C4F4C36',
    'diffEditor.insertedTextBackground': '#567aa466',
    'diffEditor.removedTextBackground': '#BD68645C',
    'diffEditorGutter.insertedLineBackground': '#3d608866',
    'diffEditorGutter.removedLineBackground': '#9C4F4C55',
  },
})
export default editorApi

