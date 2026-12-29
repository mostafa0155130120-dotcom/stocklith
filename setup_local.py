"""Prepare an isolated Windows build without copying any shop data."""
from pathlib import Path
import gzip, json, shutil, subprocess, sys, zipfile

def run(*args):
    subprocess.run(args,check=True)

def download(url,path):
    if not path.exists():
        tmp=path.with_suffix('.partial')
        run('curl.exe','-fsSL','--retry','3',url,'-o',tmp)
        tmp.replace(path)

ai=Path('runtime/ai')
ai.mkdir(parents=True,exist_ok=True)
run(sys.executable,'-m','pip','install','--target','runtime/main','fastapi','uvicorn','psycopg[binary]','openpyxl','rapidfuzz','numpy','pillow','onnxruntime','tokenizers==1.0.1')
run(sys.executable,'-m','pip','install','--target','runtime/lib','pypdfium2','cryptography','websockets')
run('npm.cmd','install','--prefix','runtime/vision','tesseract.js@7','@tesseract.js-data/eng','@tesseract.js-data/ara')
Path('runtime/languages').mkdir(exist_ok=True)
for lang in ('eng','ara'):
    shutil.copy(Path('runtime/vision/node_modules/@tesseract.js-data')/lang/'4.0.0_best_int'/f'{lang}.traineddata.gz','runtime/languages')
run('npm.cmd','install')
run('npm.cmd','run','build')
shutil.copytree('node_modules/@embedded-postgres/windows-x64/native','runtime/native',dirs_exist_ok=True)
for w in (400,500,700,800):
    shutil.copy(f'node_modules/@fontsource/tajawal/files/tajawal-arabic-{w}-normal.woff2',f'web/{w}.woff2')
hf='https://huggingface.co/'
for name,path in {
    'e5.onnx':'Xenova/multilingual-e5-small/resolve/main/onnx/model_quantized.onnx',
    'tokenizer.json':'Xenova/multilingual-e5-small/resolve/main/tokenizer.json',
}.items():download(hf+path,ai/name)
Path('catalog.gz').write_bytes(gzip.compress(b'[]'))
