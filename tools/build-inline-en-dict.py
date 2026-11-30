"""重新生成 main.js 里的内置英汉词典内联块。

用法：python tools/build-inline-en-dict.py <ecdict.csv 路径>

数据源：ECDICT（skywind3000/ECDICT，MIT）
    npm 包 ecdict@0.0.4 内含 assets/ecdict.csv，可用下式获取：
    curl -sL https://registry.npmjs.org/ecdict/-/ecdict-0.0.4.tgz | tar xz

筛选：COCA 词频 <= 20000 或 BNC <= 8000、有中文释义、纯 ASCII 单词。
输出：重写 main.js 中 const INLINE_EN_DICT_GZ = '...' 这一行。
可复现：gzip level 9 且 mtime=0。
"""
import base64
import csv
import gzip
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MAIN = os.path.join(ROOT, 'main.js')


def build_rows(csv_path):
    rows = []
    with io.open(csv_path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            w = (r.get('word') or '').strip()
            tr = (r.get('translation') or '').strip()
            if not w or not tr:
                continue
            if not w.isascii() or not w.replace('-', '').replace("'", '').isalpha() or len(w) > 20:
                continue
            try:
                frq = int(r.get('frq') or 0)
            except ValueError:
                frq = 0
            try:
                bnc = int(r.get('bnc') or 0)
            except ValueError:
                bnc = 0
            if frq <= 0 or frq > 20000:
                if bnc <= 0 or bnc > 8000:
                    continue
            rows.append([w, (r.get('phonetic') or '').strip(), tr[:160]])
    seen = set()
    out = []
    for r in rows:
        k = r[0].lower()
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit('用法：python build-inline-en-dict.py <ecdict.csv 路径>')
    rows = build_rows(sys.argv[1])
    if not rows:
        sys.exit('没有筛出任何词条')
    raw = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    b64 = base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode('ascii')

    src = io.open(MAIN, encoding='utf-8', newline='').read().replace('\r\n', '\n')
    pattern = r"const INLINE_EN_DICT_GZ = '[^']*';"
    if len(re.findall(pattern, src)) != 1:
        sys.exit('main.js 中 INLINE_EN_DICT_GZ 声明不是 1 处')
    src = re.sub(pattern, lambda _m: "const INLINE_EN_DICT_GZ = '%s';" % b64, src, count=1)
    src = re.sub(r'内置英汉词典（ECDICT，MIT，高频 \d+ 条）',
                 '内置英汉词典（ECDICT，MIT，高频 %d 条）' % len(rows), src, count=1)
    src = re.sub(r'module\.exports\.__enDict = \{[^}]*count: \d+ \};',
                 'module.exports.__enDict = { loadInlineEnDict, INLINE_EN_DICT_GZ, count: %d };' % len(rows),
                 src, count=1)
    io.open(MAIN, 'w', encoding='utf-8', newline='\n').write(src)
    print('已写入 %d 条；gzip %.2f MB，base64 %.2f MB' % (
        len(rows), len(gzip.compress(raw, 9, mtime=0)) / 1048576, len(b64) / 1048576))


if __name__ == '__main__':
    main()
