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
download('https://raw.githubusercontent.com/snakers4/silero-vad/master/src/silero_vad/data/silero_vad.onnx',ai/'vad.onnx')
hf='https://huggingface.co/'
for name,path in {
    'e5.onnx':'Xenova/multilingual-e5-small/resolve/main/onnx/model_quantized.onnx',
    'tokenizer.json':'Xenova/multilingual-e5-small/resolve/main/tokenizer.json',
    'clip.onnx':'Xenova/clip-vit-base-patch32/resolve/main/onnx/vision_model_quantized.onnx',
    'whisper.bin':'ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin',
    'turbo.bin':'ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin'
}.items():download(hf+path,ai/name)
download('https://github.com/ggml-org/whisper.cpp/releases/download/v1.8.2/whisper-bin-x64.zip',ai/'voice.zip')
with zipfile.ZipFile(ai/'voice.zip') as archive:
    for name in archive.namelist():
        if name.endswith(('.dll','whisper-cli.exe')):
            (ai/Path(name).name).write_bytes(archive.read(name))
if not Path('catalog.gz').exists():
    demo=[dict(name='فلتر تجريبي',code='DEMO'+str(i),qty=5,store=0,price=100+i,brand=brand,source='demo',note='',place='',review='') for i,brand in enumerate(['ياباني','صيني'],1)]
    Path('catalog.gz').write_bytes(gzip.compress(json.dumps(demo).encode()))

