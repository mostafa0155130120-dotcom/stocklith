# Windows distribution and recovery

### Owner recovery

Use owner settings to export a .stocklith file. Keep it off the computer and store the passphrase separately. Plain .gz files can disclose shop records. Only the original installation can authenticate its sealed backup. Scheduled backups and owner-exported recovery kits serve different purposes.

Compile desktop.cs as the Windows launcher using UTF-8 source encoding and Windows Forms. The new launcher offers first-run recovery when neither data nor opening.gz exists. Start it before server.py or Start.cmd. The application-file updater does not replace an older launcher.

The kit includes the shop profile, shop and owner identities, owner favourites, parts, chats, movement and purchase archives with any embedded document data. It excludes database credentials, logins, device trust, separate inbox files, browser drafts, staff favourites, activation and runtime. Keep the old installation offline. Verify the profile and date, set the new owner password, renew activation as needed, recreate staff and pair again. A disconnected computer cannot check whether the old machine was retired. The recorded verification date refers to restoration.

### Offline inspection and QA

On a separate trusted development stage run `runtime\python\python.exe -X utf8 recovery.py --inspect-backup <copy.gz>` on a copy. The read-only result reports structural status, counts and up to 50 incomplete movement positions. It never authenticates or authorizes an import. Keep incomplete records for manual reconciliation against original documents. Do not synthesize missing prices, movement times or identities.

For a cold recovery test, copy dist and the local runtime to a new recovery-lab- directory with a unique suffix outside Git. Copy tests/integration/recovery_lab.py there and run it with the bundled Python. Set QA_ADMIN for disposable A. It contacts loopback 18644, checks the preview protocol and reopens a separate PostgreSQL directory on 28979. Use a fresh folder every time. The update test below uses 28971. Keep both labs out of distribution packages.

### Program updates

Use the matching trusted update.py and release_files.py together. The signed file list includes the entire built web tree, including the manifest, icon, fonts and notices. Keep each earlier updater with its own archives and recovery directory. Preflight refuses a missing file in the recovery set before the first write. Program rollback leaves the current data directory in place. No database migration or disaster recovery assurance follows from this test.

For a disposable verification, build the development stage, copy dist contents and a clean runtime to a new directory named update- followed by a unique suffix outside Git. Set UPDATE_TOOLS to the absolute packaging/windows source folder. From the new directory run its bundled Python with -X utf8 and the absolute path to tests/integration/update_lab.py. This creates a throwaway verification identity and synthetic sentinel, exercises signed updates and intentionally leaves the lab unsuitable for distribution. No publisher key, installed application or live port is needed.

# Current source layout

The repository now groups the installer and updater under `packaging/windows/`, and publisher tools under `packaging/publisher/`. Build a disposable stage using `scripts/build.py`; see [DEVELOPMENT.md](DEVELOPMENT.md). The V3.2 instructions and hashes below are historical, not instructions to install the unreviewed V3.3 candidate. Do not use new updater code with an old signed archive.

---

# 3.2 isolated candidate

Use the trusted source update31.py from this revision, also delivered as update32.py, with Malek32.zip. The 3.1 procedure below applies with these two filenames replaced. Never apply to the developer app. No SQL schema change. New event properties are additive. The archive includes 19 allowlisted code and web files. Changed archive bytes were rejected. Apply and code rollback tested on a copy of the customer installation, retaining a data sentinel written after update. This is not a crash or database migration test.

- Customer setup SHA-256 ACDA127FB58F45C1C1112995E67598AC461DF691F7EEDA7E8835A1DF2A7B5FB3
- Update archive SHA-256 4092C5F1303CFD600071E85A888200BC1D23F91FE5DAF57D85524F9DE8528C48

Standalone installer extracted on the development host. Activation locked, catalogue empty. File set compared against 3.1 including fonts and notices. Signed patch contents matched installer. Windows Authenticode status NotSigned. Do not distribute commercially until outstanding reviews are complete.

---

# 3.1 customer maintenance

The standalone setup targets an empty customer directory. Verify its separate SHA-256 against a trusted copy. Authenticode is still outstanding. The installer is distinct from the small Ed25519-signed code archive.

Use a trusted copy of update31.py from this revision, outside the installation. Verify that file independently before running it. From the existing licensed V3 directory run the following in PowerShell with the release files in the parent folder.

```powershell
.\runtime\python\python.exe -X utf8 ..\update31.py verify ..\Malek31.zip
```

Before applying, reconcile pending journals, export and test a backup, close the app, stop its PostgreSQL cleanly, protect the recovery directory and check free space for a complete cold copy. Run the same command with apply instead of verify. Reopen and compare records. For a code rollback close again and run the updater with rollback and no archive. Recovery keeps the live data intact. Interrupted installs require rerunning the tool before opening the app. No SQL migration is needed for this revision. Existing rows keep their original fields. No invented historical timestamps.

This patch expects the installed customer issuer.pub. Do not apply it to the developer installation. Do not distribute signing material, QA folders, developer app, recovery directories or customer records. The cold backup includes credentials. Portable exports contain account/device metadata, not transferable trust or passwords.

Pending release gates include trusted bootstrap distribution, code signing, unattended lifecycle handling, power-loss recovery, full dependency and weight redistribution review, physical handset and clean offline Windows trials.

---

# دليل الناشر · V3

## تجهيز وتسليم

- استخدم Windows x64 على حساب محلي مستقل لكل محل. حزمة التجربة تتطلب مساحة حرة ١٢ جيجا على الأقل أثناء التثبيت. نوصي مبدئيًا بقرص SSD وذاكرة ١٦ جيجا ومعالج حديث. لم يتم قياس حد أدنى على أجهزة ضعيفة. لا تعد بسرعة ثابتة للموديل.
- سلّم المثبت وحده في البداية. ملف V3 حجمه 3,639,138,836 بايت. SHA-256 للإصدار المختبر هو 247EE172250ACE0FAEDF5E47576241C5F551B7115E1CAC563C8C68228416CD63. قارن البصمة من مصدر موثوق. فحص الهاش الداخلي لا يثبت هوية الناشر. لم يوقّع الملف بتوقيع Authenticode.
- المثبت يفك الملفات إلى LocalAppData داخل MalekInventoryV3، ويرفض الكتابة فوق مجلد موجود. استخدم اختصار Malek V3. داخل بيئة الناشر افتح أداة Malek-Publisher.exe بجوار مجلد Malek الأصلي وبنية مفاتيحه الأصلية. انسخ معرف الجهاز واسم المحل. المدة بالأيام تبدأ من يوم الإصدار. صفر تعني دائم. سلّم فقط ملف JSON الناتج للعميل المعني. احتفظ بنسخة مشفرة منفصلة من المفتاح. لا ترسل للعميل شجرة المشروع أو مجلد التطوير أو أداة الإصدار.
- نظام الترخيص المحلي يحتفظ بتوافق المنتج السابق ويعتمد على معرّف Windows وتاريخ الجهاز. لا يضمن منع نسخ جهاز افتراضي أو إرجاع الساعة. تغيير الجهاز يحتاج إصدارًا جديدًا. لا يوجد إبطال عن بُعد لجهاز غير متصل.
- لا تشغّل نسختين إنتاجيتين من V3 على حسابين في نفس الكمبيوتر بالتوازي. المنافذ ثابتة، وعزل عدة عملاء على نفس جلسة Windows غير معتمد. استخدم أجهزة مستقلة. تأكد من اسم المحل وعدد الأصناف قبل الاستيراد. افتح برنامجًا واحدًا للعمل اليومي.
- ترقية V2 تتم بنسخة احتياطية من المحل ثم معاينة واسترجاع في V3 فارغة على جهازك. احتفظ بـV2 مغلقة بعد الانتقال. لو رجعت لها بعد عمل حركات جديدة يجب تسويتها يدويًا. لا يوجد دمج تلقائي أو تحديث موقع أو rollback تلقائي.

## إعادة بناء الوسيط داخليًا

يحتاج package3.py مسارين منفصلين. الأول مجلد الناشر الذي يضم notices وprivate-issuer/issuer.pub. الثاني مجلد تجهيز التطبيق النظيف الذي يحتوي على كود الإصدار وweb وMalek.exe وجميع مجلدات runtime. احتفظ بـinstaller.exe المبني من setup.cs في المجلد الأب للثاني. يبدأ التجميع من الملف التنفيذي ثم يلحق ZIP وموضعه وبصمته. لا تنسخ أي بيانات أو مدخلات تجريبية إلى runtime. تحقّق يدويًا من الملفات والرخص عند كل إعادة بناء، واختبر في مجلد خالٍ بواسطة --extract-test قبل النشر.

## مراجعة التراخيص المبدئية

| المكوّن | الدليل والمتابعة |
| --- | --- |
| Qwen3.5 4B | [صفحة النموذج](https://huggingface.co/Qwen/Qwen3.5-4B) وملف QWEN-LICENSE المحلي يحملان Apache 2.0. يلزم توثيق سلسلة مصدر الأوزان المكمّمة الموزعة بالضبط. |
| Multilingual E5 Small | [صفحة النموذج](https://huggingface.co/intfloat/multilingual-e5-small) وملف e5.txt يذكران MIT. راجع التحويل إلى ONNX وبيانات tokenizer. |
| Ollama وTesseract | [رخصة المحرك](https://github.com/ollama/ollama/blob/main/LICENSE) MIT و[رخصة OCR](https://github.com/tesseract-ocr/tesseract/blob/main/LICENSE) Apache 2.0. راجع ملفات اللغة وWASM وتبعيات Node على حدة. |
| PostgreSQL وPsycopg | [رخصة PostgreSQL](https://www.postgresql.org/about/licence/) مرفقة. راجع LGPL ومصدر Psycopg 3.3.11 المرفق ومطابقة psycopg_binary وحقوق إعادة الربط. تحقق من استقرار إصدار PostgreSQL الفعلي قبل التسليم. |
| Python وPDFium وONNX Runtime والواجهة | تتضمن الحزمة ملفات رخص في runtime وNOTICES. راجع [تراخيص PDFium](https://github.com/pypdfium2-team/pypdfium2#licensing) والمكتبات الأصلية والخطوط ومكونات الطرف الثالث تبعية بتبعية. |

لم تُستكمل مراجعة جميع الملفات الثنائية، ولا يصدر هذا الدليل حكمًا قانونيًا بجاهزية البيع. لا توجد رسوم API مطلوبة أثناء التشغيل. لا يحتوي المنتج على تطبيق App Store. راجع [خيارات Apple للتوزيع](https://developer.apple.com/support/compare-memberships/) قبل التخطيط لإصدار أصلي.

## الشبكة

استخدم عنوانًا محجوزًا في شبكة موثوقة فقط. لا تفتح المنافذ على الإنترنت. شهادة LAN للمحل تصدر لشبكة محلية، ومفتاح جهة الإصدار مؤقت في الذاكرة. تحقق من البصمة من شاشة الكمبيوتر قبل إدارة الثقة. [تعليمات Apple](https://support.apple.com/en-us/102390) توضح قيود الثقة اليدوية. يلزم سياق آمن لتخزين [Service Worker](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API). راجع [سياسة التخزين في WebKit](https://webkit.org/blog/14403/updates-to-storage-policy/) قبل الاعتماد على المتصفح للعمل دون اتصال.
