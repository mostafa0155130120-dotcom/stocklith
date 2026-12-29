"""Page rendering, local OCR and independent quantity/cost evidence."""
import base64
import io
import re
import subprocess
import tempfile
import threading
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageFilter

mutex=threading.Lock()

def jpeg(image):
    buf=io.BytesIO()
    image.convert('RGB').save(buf,'JPEG',quality=94)
    return 'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()

def render(raw):
    with mutex:
        if raw.startswith(b'%PDF'):
            import pypdfium2 as pdf
            with pdf.PdfDocument(raw) as doc:
                if len(doc)>12:raise ValueError('pages')
                return [jpeg(page.render(scale=1900/max(page.get_size())).to_pil()) for page in doc]
        im=Image.open(io.BytesIO(raw))
        if im.width*im.height>45000000:raise ValueError('resolution')
        im=ImageOps.exif_transpose(im)
        im.thumbnail((2100,2100))
        return [jpeg(im)]

def enhance(image):
    gray=ImageOps.autocontrast(image.convert('L'),cutoff=.2)
    thumb=gray.copy()
    thumb.thumbnail((700,700))
    def alignment(angle):
        lines=np.array(thumb.rotate(angle,fillcolor=255))<130
        return lines.sum(axis=1).var()
    angle=max([0]+[j/2 for j in range(-10,11)],key=alignment)
    if angle and alignment(angle)>alignment(0)*1.15:
        gray=gray.rotate(angle,Image.Resampling.BICUBIC,expand=True,fillcolor=255)
    box=gray.point(lambda v:255 if v<150 else 0).getbbox()
    if box:
        l,t,r,b=box
        if (r-l)*(b-t)>.18*gray.width*gray.height:
            gray=gray.crop((max(0,l-42),max(0,t-42),min(gray.width,r+42),min(gray.height,b+42)))
    return gray.filter(ImageFilter.UnsharpMask(radius=1,percent=85))

def parse(tsv):
    lines={}
    for line in tsv.splitlines():
        cells=line.split('\t')
        if len(cells)!=12 or cells[0]!='5':continue
        x,y,w,h=map(int,cells[6:10])
        word=cells[-1].strip('\u200f\u200e ').translate(str.maketrans('٠١٢٣٤٥٦٧٨٩٫','0123456789.'))
        lines.setdefault(tuple(cells[1:5]),[]).append((x+w/2,y,y+h,word))
    headers={}
    rows=[]
    for words in lines.values():
        numbers=[]
        for x,_,_,word in words:
            token=word.lower().strip('.:')
            if token in ('qty','quantity','count','الكمية','الكميه','العدد','عدد','كمية'):headers['qty']=x
            if token in ('price','سعر','سعرالوحدة','السعر'):headers['cost']=x
            if token in ('total','الاجمالي','الإجمالي'):headers['total']=x
            if re.fullmatch(r'\d+(?:\.\d+)?',word.replace(',','')):
                numbers.append((x,float(word.replace(',',''))))
        if len(numbers)<3:continue
        candidates=[]
        for x,q in numbers:
            for y,p in numbers:
                if x==y or not q.is_integer() or q<=0 or p<=0:continue
                for z,amount in numbers:
                    if z in (x,y) or abs(q*p-amount)>.02:continue
                    # Locate the quantity by its own header. Bidirectional invoices
                    # can reverse the order of the price and total within a row.
                    distance=abs(headers['qty']-x) if 'qty' in headers else abs(headers.get('cost',y)-y)
                    # Preserve column adjacency even if the entire numeric group
                    # was mirrored by mixed Arabic and Latin typesetting.
                    if all(k in headers for k in ('qty','cost','total')):
                        def middle(a,b,c):
                            return sorted(range(3),key=(a,b,c).__getitem__)[1]
                        if middle(x,y,z)!=middle(headers['qty'],headers['cost'],headers['total']):
                            distance+=10000
                    candidates.append((distance,int(q),p,amount))
        if candidates:
            distance,qty,price,total=min(candidates)
            # Learn alignment from decisive rows. Right-aligned columns can
            # shift the midpoint a few pixels for longer numbers.
            positions=sorted(set((abs(headers.get('qty',x)-x),x) for x,n in numbers if n in (qty,price)))
            if 'qty' in headers and len(positions)>1 and positions[1][0]-distance>10:
                headers['qty']=positions[0][1]
            rows.append(dict(qty=qty,cost=price,total=total,located='qty' in headers,
                             top=min(w[1] for w in words),bottom=max(w[2] for w in words),
                             text=' '.join(w[3] for w in words)))
    return rows

def scan(image):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'page.png'
        image.save(path)
        node=Path(__file__).resolve().parent/'runtime'/'node.exe'
        raw=subprocess.check_output([node if node.exists() else 'node','ocr.cjs',str(path)],timeout=100,creationflags=subprocess.CREATE_NO_WINDOW)
        return parse(raw.decode('utf8'))

def read(shop,photo):
    import orders
    image=Image.open(io.BytesIO(base64.b64decode(photo.split(',')[-1],validate=True)))
    if image.width*image.height>10000000:raise ValueError('resolution')
    image=enhance(image)
    try:ocr=scan(image)
    except (OSError,subprocess.SubprocessError):ocr=[]
    try:data=orders.extract(shop,photo)
    except Exception:
        if not ocr:raise
        import hashlib
        data=dict(supplier='',number='',total=0,lines=[],digest=hashlib.sha256(base64.b64decode(photo.split(',')[-1])).hexdigest())
    lines=data['lines']
    data['issues']=[]
    from PIL import ImageStat
    if min(image.size)<530 or ImageStat.Stat(image.convert('L')).stddev<22:
        data['issues'].append('جودة الصورة ضعيفة. راجع الأصل أو صوّر تاني بإضاءة أحسن.')
    if not ocr:data['issues'].append('القراءة المستقلة مش واضحة، قارن كل سطر بالصورة.')
    elif len(ocr)!=len(lines):data['issues'].append('عدد السطور مختلف بين القراءتين. راجع السطور الناقصة والمكررة.')
    for i,proof in enumerate(ocr):
        matches=[line for line in lines if abs(line['total']-proof['total'])<.02 and not line.get('proof')]
        if len(matches)==1:line=matches[0]
        elif len(ocr)==len(lines) and not lines[i].get('proof'):line=lines[i]
        else:
            line=dict(code='',name=proof['text'],qty=proof['qty'],cost=proof['cost'],total=proof['total'],warning=True)
            lines.append(line)
        proof['crop']=jpeg(image.crop((0,max(0,proof['top']-14),image.width,min(image.height,proof['bottom']+14))))
        line['proof']=proof
        line['warning']=bool(line.get('warning') or not proof['located'] or line['qty']!=proof['qty'] or line['cost']!=proof['cost'])
        # Only prefer a mirrored pair when the row total agrees, the columns
        # are located and the vision interpretation looks inverted.
        if (proof['located'] and line['qty']>line['cost'] and
                line['qty']==proof['cost'] and line['cost']==proof['qty'] and
                abs(line['total']-proof['total'])<.01):
            line.update(qty=proof['qty'],cost=proof['cost'],warning=True)
    for row in lines:
        proof=row.get('proof')
        row['confidence']='مراجعة' if row.get('warning') or not proof or not proof['located'] else 'اتفاق القراءتين'
        if not proof:row['warning']=True
    return data
