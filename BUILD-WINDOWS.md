# بناء ملف ويندوز

استخدم Windows x64 وPython 3.11. من مجلد المصدر على ويندوز:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-build.txt
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean ArabicAAC.spec
```

النتيجة `dist/ArabicAAC.exe`، أو ملف العمل الناتج من خطوة `workflow_dispatch` في حال تشغيل المسار المرفق. وسم مثل `v0.2.0` يبني ثم يجهّز *مسودة* إصدار GitHub ويضيف الملفات دون نشر المسودة. لا يوجد ملف تنفيذي أو حجم أو بصمة مُقدَّرة قبل تشغيل البناء على ويندوز.

يحافظ ملف `ArabicAAC.spec` على `mediapipe/modules` في مكانه بالنسبة إلى حزمة MediaPipe، بما فيه ملفات الرسوم `.binarypb` ونماذج `.tflite` لليد والوجه والقزحية. يجمع مجلد `assets` كاملًا (خطان وثلاث مجموعات من عشرة ملفات صوتية)، ويضع `windows_voice.ps1` داخل الحزمة. تُقرأ موارد الحزمة عبر مسار الوحدة، ويحفظ التطبيق `settings.json` بجانب ملف EXE وليس في مجلد فك الحزمة المؤقت.

بعد البناء، شغّل اختبار EXE الذي يماثل المسار الآلي:

```powershell
$exe = (Resolve-Path 'dist/ArabicAAC.exe').Path
$smoke = Join-Path (Split-Path $exe) 'smoke.json'
$p = Start-Process -FilePath $exe -ArgumentList ('--verify-release "' + $smoke + '"') -PassThru -Wait
$p.ExitCode
Get-Content $smoke
Get-FileHash $exe -Algorithm SHA256
(Get-Item $exe).Length
```

يتحقق الاختبار من بدء الواجهة، ويحفظ صورة، ويفتح نموذجي اليد والوجه مع وضع القزحية، ويفحص 30 تسجيلًا مختلفًا داخل التطبيق. لا يختبر كاميرا حية أو قابلية الاستخدام أو وضوح الصوت على سماعات شخص حقيقي. بعد المرور، انقل EXE فقط إلى مجلد منفصل على جهاز دون Python، وجرّب الأصوات الثلاثة وحفظ الوضع، ثم جرّب الكاميرا ودقة التتبع هناك.
