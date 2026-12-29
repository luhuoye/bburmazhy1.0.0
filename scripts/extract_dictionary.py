"""Extract a split ZIP using 7-Zip; never concatenate volumes."""
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'data' / 'dictionary'
NAME = '彝汉大词典'
TARGET = FOLDER / (NAME + '.pdf')


def main():
    if TARGET.is_file():
        print('PDF already exists:', TARGET)
        return
    archive = FOLDER / (NAME + '.zip')
    if not archive.is_file():
        if any(FOLDER.glob(NAME + '.z[0-9]*')):
            raise SystemExit('发现分卷但缺少主 ZIP 文件')
        print('No dictionary supplied; import PDF in the application.')
        return
    parts = []
    for i in range(1, 12):
        candidates = [FOLDER / f'{NAME}.z{i:02d}', FOLDER / f'{NAME}.z{i}']
        found = next((p for p in candidates if p.is_file()), None)
        if found is None:
            raise SystemExit(f'缺少分卷：{NAME}.z{i:02d}（或 .z{i}）')
        parts.append(found)
    exe = shutil.which('7z') or shutil.which('7z.exe')
    if not exe:
        candidate = Path(r'C:\Program Files\7-Zip\7z.exe')
        if candidate.is_file(): exe = str(candidate)
    if not exe:
        raise SystemExit('需要 7-Zip 解压分卷；请在构建环境安装 7-Zip。')
    # Normalize non-padded volume names in a temporary staging directory.
    with tempfile.TemporaryDirectory(prefix='bburmazhy-') as tmp:
        stage = Path(tmp) / 'volumes'; stage.mkdir()
        for i, part in enumerate(parts, 1):
            shutil.copyfile(part, stage / f'{NAME}.z{i:02d}')
        shutil.copyfile(archive, stage / archive.name)
        out = Path(tmp) / 'extracted'; out.mkdir()
        subprocess.run([exe, 'x', str(stage / archive.name), '-o' + str(out), '-y'], check=True)
        pdfs = [p for p in out.rglob('*') if p.is_file() and p.suffix.lower() == '.pdf']
        exact = [p for p in pdfs if p.name == TARGET.name]
        if len(exact) == 1: source = exact[0]
        elif len(pdfs) == 1: source = pdfs[0]
        else: raise SystemExit('解压后未找到唯一 PDF，请检查压缩包内容。')
        with source.open('rb') as f:
            if b'%PDF-' not in f.read(1024): raise SystemExit('解压结果不是有效 PDF 文件头。')
        shutil.copyfile(source, TARGET)
    print('已生成:', TARGET)


if __name__ == '__main__':
    main()
