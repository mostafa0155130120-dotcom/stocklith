# ملك الياباني · Malek Al Yabany

Local-first inventory assistant for an Egyptian auto parts counter. Search by code, a colloquial name, or a photo. Review deliveries and stock edits in Arabic before saving them.

## الاستخدام اليومي

- **البحث** اكتب اسم القطعة أو الكود. النتائج القريبة في المعنى اقتراحات تحتاج مراجعة. من تفاصيل القطعة سجّل اسمًا دارجًا أو أكواد البدائل أو العربيات المتوافقة بعد مراجعتها.
- **المَلِك** جرّب «قارن بينهم»، «لو بعت اتنين هيفضل كام؟»، «نقص واحدة من #1»، أو «بعت واحدة من #1 واتنين من #2». راجع الأرقام قبل التأكيد. استخدم صوت المتصفح لو عندك صوت عربي مثبت.
- **الفواتير والبيع** صوّر فاتورة المورد بوضوح أو ارفع صورة. راجع الاسم والكود واختار النوع الصحيح لكل سطر. راجع الكمية وسعر شراء الوحدة والإجمالي مع الأصل. زر التبديل يصحح الأعمدة المعكوسة. لو القراءة ناقصة أضف بندًا يدويًا. اكتب رقمًا مرجعيًا مميزًا لكل صفحة.
- **الحفظ** التوريد يزوّد الرصيد بعد التأكيد النهائي. سعر البيع مستقل. إنشاء صنف جديد أثناء المراجعة يحفظ بطاقة رصيدها صفر فورًا. التراجع الجماعي متاح من سجل التعديلات طالما الأرصدة لم تتغير بعد الحركة.
- **النسخ** نزّل نسخة قبل الاستيراد. احفظها في مكان آمن. عند ربط هاتف استخدم شبكة محلية موثوقة فقط لأن الاتصال المؤقت يستخدم HTTP.

## Architecture

| Component | Responsibility |
| --- | --- |
| React, Lucide, ZXing | RTL workbench, editable invoice rows, barcode photos, quick sales |
| FastAPI, PostgreSQL | Local API, inventory, history, optimistic revisions, transactional batches |
| Multilingual E5 + RapidFuzz | Dense retrieval, lexical candidates, reranking and learned aliases |
| Ollama + Qwen 3.5 | Egyptian Arabic intent handling, grounded conversation and image transcription |
| Whisper.cpp, CLIP | Local Arabic dictation and similarity against saved product photos |

The embedding cache excludes mutable balances and prices. Every commit checks the current record revision. Invoice image hashes and supplier references are checked inside the serialized write path. A scan alone never changes inventory. A second model pass checks quantities. Both passes can make the same mistake, especially on handwriting and reversed columns. Compare every line with the original. Similarity is not evidence of mechanical compatibility.

## Run from source on Windows x64

Install Python 3.14, Node.js with npm, Git and Ollama. Run these commands from the repository root in PowerShell. The first setup downloads the runtime and models and needs network access.

```powershell
ollama pull qwen3.5:4b
python -X utf8 setup_local.py
python -X utf8 server.py
```

Open [the local app](http://127.0.0.1:18641). The repository includes synthetic starter records. The private catalog, model files, user data, invoice photos and backups are excluded. To import inventory use the Excel export column order shown below.

```text
الصنف | الكود | النوع | السعر | الرصيد | القسم | الفرعي | المنشأ | العربية | المسميات | المكان | الملاحظات
```

## Development and checks

Rebuild with `npm run build`. Run `python -X utf8 server.py --test` in a separate terminal and `python -X utf8 smoke.py` to exercise isolated inventory operations. The test server uses port 18643. Use synthetic data for shared demos. Each third-party model and dependency carries its own upstream terms.

