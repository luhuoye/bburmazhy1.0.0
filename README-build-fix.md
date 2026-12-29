# Windows 构建修订版

基于 split-update 源码。保留 bburmazhy 1.0.0、图标、版本资源、拼音校验与分卷解压。

## 使用
解压后将目录内文件（包括隐藏的 .github）上传到仓库根目录，覆盖旧文件。不要把整个 ZIP 当作源码上传。
词典 12 个分卷放入 data/dictionary/，使用 Git LFS 上传并确保 LFS 配额充足。没有词典时允许构建，软件中可手动导入 PDF；存在不完整分卷时构建报错。词典应为标准分卷 ZIP，7-Zip 必须能够解压。
在 GitHub Actions 选择 Build Windows bburmazhy → Run workflow，或推送 v1.0.0 等新标签。手动运行结果在 Actions 的 Artifacts；标签构建同时发布 Release。
下载所有 bburmazhy-Windows.zip.001 等分卷（若未分卷则为 .zip），放同一目录，用 7-Zip 从 .001 解压。运行 bburmazhy/bburmazhy.exe，保留整个目录。

## 修订与限制
模型使用作者的 PaddleFormers 推理接口，不依赖未直接调用的 PaddleOCR/PaddleX 包；减少额外依赖冲突。模型仍由 CI 下载，使用 CPU 版 PaddlePaddle。保留 PyInstaller onedir。分卷发布避免单个 Release 附件超过 2 GiB。
未在 Windows CI 实测；PaddleFormers 对 Windows/CPU 的完整推理兼容性尚未验证，模型作者参考环境为 Linux GPU。不能保证仅通过打包即可在所有 Windows 电脑上推理。若失败请下载 Actions 失败步骤的完整日志（尤其 pip 或 PyInstaller 的第一处错误）。
