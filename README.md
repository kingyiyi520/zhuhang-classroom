# 逐行 · 编程调试工作台

面向程序设计初学者的本地网页应用。运行工具支持 23 种语言，包括 SQL，工作台按语言支持静态检查、工具链检查或运行诊断。网页采用 Vue 3 和 Monaco，服务端使用 FastAPI 和 SQLite。

## Windows 一键部署

1. 安装并启动 [Docker Desktop](https://www.docker.com/products/docker-desktop/)，使用 Linux 容器模式。
2. 从 [GitHub Releases](https://github.com/kingyiyi520/zhuhang-classroom/releases/latest) 下载 Windows x64 部署 ZIP，完整解压到任意可写目录。
3. 双击 `启动工作台.cmd`。首次启动联网构建约 4 GB 的多语言沙箱，建议预留至少 8 GB Docker 磁盘空间。完成后会自动打开浏览器。

部署包已包含 Python 运行环境和网页产物。工作台监听本机 `127.0.0.1:8765`，端口已占用时自动尝试下一个端口，地址可在启动窗口查看。同一部署目录重复启动会打开已运行的实例。关闭启动窗口可停止工作台。

## 使用

1. 打开默认练习「三个数的最大值」，查看输入 `-5 -2 -9` 时的实际输出。首次显示的示例诊断不会写入个人错题本。
2. 选择编程语言，编辑或导入源文件。停笔约 0.8 秒后自动检查，诊断时间随工具链和测试用例而变化。点击行号定位问题，点击「对比修复」查看原代码与候选代码，应用修复后会自动复查。
3. 「课程练习」收录原有题、Exercism 标准练习、Artemis 输出练习和 CodeSleuth 原始调试案例。选择题目后运行沙箱用例，根据得分、逐步提示和历史进度继续练习。单语言案例进入时自动使用对应语言。
4. 有诊断时可以点击「AI 讲解」。已配置的本地 Qwen2.5-Coder 1.5B 四位量化模型读取诊断与相邻代码。模型建议在学生确认后复查。已有的静态结论、样例和修复复查可独立工作。
5. 「错题本」按知识点归类，可以重新打开原始代码。相同提交中的同一个问题只记一次。草稿按题目和语言保存在浏览器，错题存在 `.runtime/classroom.db`，通过本机浏览器 Cookie 识别个人学习记录。
6. 「运行工具」可选择任一支持的语言，载入该语言的可运行示例，自定义标准输入并查看实际输出。SQL 使用独立的 SQLite 内存数据库。汇编视图支持 C、C++ 并可跳回源码。

## 支持的语言

Python、C、C++、Java、JavaScript、TypeScript、Go、Rust、C#、PHP、Ruby、Lua、Bash、Perl、SQL（SQLite）、R、Kotlin、Scala、Fortran、Pascal、Haskell、Tcl、AWK。

「三个数的最大值」「统计及格人数」「从 1 加到 N」各有 22 种语言的版本。Exercism、Artemis 和 CodeSleuth 的各个练习在页面上显示自身支持的语言。

## 集成来源

| 上游 | 在逐行中的用途 |
| --- | --- |
| [CodeSleuth](https://github.com/yashrajagawane/codesleuth/blob/1c7cb3e0a62d372d9a2c7c51e1d87b198ec4f71d/src/lib/seed.ts) | 三道原始调试案例在本地沙箱判分，修复通过后可对比提交和起始代码 |
| [Exercism](https://github.com/exercism/problem-specifications/tree/81954f93026566a011560c8ae3a9a58f18c6b0fd) | 三道练习使用固定版本的标准输入输出样例，逐行提供五种语言的表达形式 |
| [Artemis](https://github.com/ls1intum/Artemis/tree/effa2b18f706c8ade51e02d9eff361955dc047db/src/main/resources/templates/c/gcc) | Hello World 编程模板的标准输出要求改编为本地判分练习 |
| [Friendly Traceback](https://github.com/friendly-traceback/friendly-traceback) | Python 语法错误调用上游库生成补充说明 |
| [Judge0 IDE](https://github.com/judge0/ide) | 运行控制台内置官方最短路径代码和标准输入，交给逐行的本地沙箱执行 |
| [Compiler Explorer](https://github.com/compiler-explorer/compiler-explorer) | 复用汇编源码映射和 C/C++ 示例，使用本地 GCC 生成汇编 |
| [PET](https://github.com/ChhabhayaManan/PET) | 逐行依据测试结果独立实现分级提示、保存进度和推荐下一题 |

集成资源及版权文件保存在 `app/vendor/` 和 `app/exercism_data/`。`upstream/manifest.json` 记录上游仓库的固定提交、原始归档地址及 SHA-256。运行工具使用本机沙箱。PET 的仓库未提供公开许可证，其辅导流程由本项目独立实现。

## 从源码部署

准备 Python 3.12（含 `venv`）、Node.js 22 或更新版本，以及可运行 Linux 容器的 Docker。克隆仓库后，在项目根目录运行下列命令。Windows 也可双击 `启动工作台.cmd`。

```sh
python3.12 deploy.py
```

纯终端环境可加 `--no-open`，或通过 `--port 9000` 指定起始端口。前端开发时可运行 `npm run dev`，默认将 API 请求转到本机 8765 端口。

### 本地模型

代码检查、教学解释和判题无需 API 密钥。可选的「AI 讲解」支持自备 Ollama 或下载本地 GGUF。Windows x64 源码版首次配置 GGUF 时，先运行部署脚本创建 `.venv`，然后执行以下命令。权重约 1.12 GB，下载后会校验 SHA-256。

```powershell
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu llama-cpp-python==0.3.19
.\.venv\Scripts\python.exe scripts/fetch_model.py
```

自备 Ollama 时，可在启动前设置 `CLASSROOM_OLLAMA` 为服务地址，`CLASSROOM_OLLAMA_MODEL` 为已安装的模型标签。若配置了本地 GGUF 且推理库可用，则优先使用 GGUF。

### 执行服务

默认沙箱使用课程专用 Docker 镜像。每次提交使用独立容器、非特权用户、关闭网络、只读根文件系统和临时工作目录，并设置时间、内存、进程数和输出限制。Python 使用语法树与 Pyflakes。C、C++、Java 和 JavaScript 使用 Tree-sitter 及对应工具链。扩展语言使用各自的编译器或解析器，部分解释型语言通过运行提供诊断。

已有自建 Judge0 CE 的学校可以在启动前配置 `CLASSROOM_JUDGE0_URL`，如需鉴权再设置 `CLASSROOM_JUDGE0_TOKEN`。配置后，Python、C、C++、Java 和 JavaScript 的课程源代码和输入会发到指定的执行服务。扩展语言课程、运行控制台和汇编视图继续在本机执行。

## 验证

```powershell
$env:CLASSROOM_TEST_SANDBOX = '1'
$env:CLASSROOM_IMAGE = 'zhuhang-classroom:3'
$env:CLASSROOM_EMBEDDED_RUNNER = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

测试覆盖五种语言的行列静态诊断、所有语言示例、课程修复复查、错题与进度隔离、汇编定位和本地仓库文件浏览。
