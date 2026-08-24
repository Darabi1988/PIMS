# PIMS — Pipeline Integrity Management System (Prototype)
### راهنمای کامل پروژه

این پوشه شامل **همه‌ی چیزی است که تا الان ساختیم** — از یادگیری استاندارد ASME B31.8S تا یک pipeline کاملاً کارکردی که از داده‌ی خام ILI تا یک پلن اقدام واقعی می‌رسه، به‌علاوه یک دیتابیس واقعی و یک داشبورد قابل‌ارسال.

**نکته‌ی مهم:** همه‌ی فایل‌های `.py` باید **در یک پوشه‌ی واحد** بمونن (دقیقاً همین‌جا که هستن) — چون به‌هم import می‌شن. جابه‌جا کردنشون به پوشه‌های جدا باعث خطای `ModuleNotFoundError` می‌شه.

---

## ۱) پیش‌نیاز (فقط یک‌بار لازمه)

```powershell
pip install sqlalchemy
```

---

## ۲) ترتیب اجرا (Pipeline اصلی)

این‌ها رو **دقیقاً به همین ترتیب** اجرا کن. هرکدوم خروجی لازم برای بعدی رو می‌سازه.

```powershell
python .\pims_ili_dataset.py            # می‌سازه: welds_by_run.csv, findings.csv, ground_truth_links.csv
python .\run_data_quality_check.py      # تست لایه‌ی اعتبارسنجی داده (اختیاری، مستقل)
python .\run_matching.py                # تطبیق ILI بین ۳ سال + رفع gap
python .\run_engineering_assessment.py  # محاسبه‌ی Predicted Failure Pressure
python .\run_full_risk_pipeline.py      # ترکیب Engineering + Consequence = Risk
python .\run_multi_threat_assessment.py # ارزیابی کامل هر ۹ تهدید در ۵ Segment
python .\run_action_plan.py             # پلن اقدام نهایی (Priority + Due Date)
python .\run_persist_to_database.py     # ذخیره‌ی همه‌چیز در یک دیتابیس واقعی (pims.db)
```

بعد از اجرای همه، فایل `pims.db` رو می‌تونی با [DB Browser for SQLite](https://sqlitebrowser.org/) باز کنی و مستقیم جدول‌ها رو ببینی.

---

## ۳) لیست کامل فایل‌ها

### 🔧 هسته‌ی Pipeline — به ترتیب اجرا

| # | فایل | نوع | کارش چیه |
|---|---|---|---|
| 1 | `pims_ili_dataset.py` | سازنده‌ی داده | dataset مصنوعی می‌سازه: ۳۰ defect واقعی، ۱۲۵ weld، ۳ ILI run با drift واقع‌گرایانه |
| 2 | `pims_data_quality.py` | کتابخونه | چک می‌کنه داده‌ی خام فیزیکی/منطقی درسته (عمق از ضخامت بیشتر نباشه، و...) |
| 3 | `run_data_quality_check.py` | اجراکننده | لایه‌ی بالا رو تست می‌کنه، با چند ردیف خراب مصنوعی |
| 4 | `pims_matching_engine.py` | کتابخونه | تصحیح weld (Stage A) + تطبیق defectها بین سال‌ها (Stage B) |
| 5 | `run_matching.py` | اجراکننده | کل تطبیق رو اجرا می‌کنه + Gap-Stitching (Stage C) + اعتبارسنجی دقت |
| 6 | `pims_engineering_assessment.py` | کتابخونه | فرمول Modified B31G برای Predicted Failure Pressure |
| 7 | `run_engineering_assessment.py` | اجراکننده | روی هر ۳۶ defect اجرا می‌کنه، طبقه‌بندی Immediate/Scheduled/Monitored |
| 8 | `pims_engineering_to_risk_bridge.py` | کتابخونه | نسبت Pf/MAOP رو به Likelihood Score تبدیل می‌کنه |
| 9 | `pims_risk_engine.py` | کتابخونه | موتور اصلی Risk = Likelihood × Consequence |
| 10 | `run_full_risk_pipeline.py` | اجراکننده | Engineering + Consequence رو ترکیب می‌کنه (نسخه‌ی تک-Threat) |
| 11 | `pims_segments.py` | کتابخونه | ۵ Segment از MB-01 با داده‌ی کیفی (coating, CP, ...) |
| 12 | `pims_multi_threat_engine.py` | کتابخونه | هر ۹ تهدید B31.8S رو می‌سازه (ترکیب داده‌ی ILI + کیفی) |
| 13 | `run_multi_threat_assessment.py` | اجراکننده | ارزیابی کامل ۵ Segment × ۹ تهدید = ۴۵ ردیف Risk |
| 14 | `pims_action_engine.py` | کتابخونه | تصمیم اقدام + موعد نهایی |
| 15 | `run_action_plan.py` | اجراکننده | **پلن نهایی** — همون چیزی که مشتری تحویل می‌گیره |
| 16 | `models.py` | Schema | تعریف کامل دیتابیس (۱۳ جدول، SQLAlchemy) |
| 17 | `run_persist_to_database.py` | اجراکننده | همه‌چیز رو در `pims.db` ذخیره می‌کنه + Audit Trail |

### 📊 خروجی‌های آماده (نمونه، از اجرای من — خودت با اجرای بالا دوباره می‌سازیشون)

| فایل | چیه |
|---|---|
| `welds_by_run.csv`, `findings.csv`, `ground_truth_links.csv` | داده‌ی خام تولیدشده |
| `findings_validated.csv` | داده‌ی تمیزشده بعد از Data Quality |
| `integrity_defect_table.csv` | تاریخچه‌ی رشد هر defect |
| `engineering_assessment.csv` | Pf و طبقه‌بندی هر defect |
| `final_risk_ranking.csv` | Risk تک-Threat (نسخه‌ی ساده) |
| `multi_threat_assessment.csv` | **Risk کامل ۹-تهدیدی** (نسخه‌ی نهایی و درست) |
| `integrity_action_plan.csv` | پلن اقدام نهایی |
| `pims.db` | دیتابیس واقعی SQLite — همه‌چیز اینجاست |

### 🎁 موارد جانبی / دمو

| فایل | چیه |
|---|---|
| `pims_demo_dashboard.html` | **داشبورد قابل‌ارسال** — مستقل، فقط دوبار کلیک، برای فرستادن به شرکت‌ها |
| `ASME_B31.8S_Complete_Reference_Guide.md` | خلاصه‌ی کامل استاندارد که در ابتدای پروژه ساختیم |
| `Sample_PIMS_Plan_Meadowbrook_Lateral.docx` | نمونه پلن Word، دستی (Meadowbrook) — اولین دمو |
| `meadowbrook_data.py`, `run_meadowbrook.py` | نسخه‌ی اولیه‌ی Risk Engine روی داده‌ی دستی Meadowbrook (قدیمی، فقط برای مرجع) |
| `test_models.py`, `test_models_v2.py` | تست‌های اولیه‌ی `models.py` (قدیمی، `run_persist_to_database.py` جایگزینشون شده) |

---

## ۴) اگه فقط بخوای نتیجه رو ببینی، بدون اجرای هیچ کدی

این دو تا رو مستقیم باز کن:

- **`pims_demo_dashboard.html`** → دوبار کلیک، توی مرورگر باز می‌شه
- **`multi_threat_assessment.csv`** یا **`integrity_action_plan.csv`** → توی اکسل باز کن

---

## ۵) نقشه‌ی کلی زنجیره (برای یادآوری)

```
Finding → Matching → Integrity Defect → Growth →
Engineering Assessment → Risk (9 Threats × 5 Segments) →
Action Plan → Database (با Audit Trail کامل)
```

هر مرحله جدا تست و اعتبارسنجی شده (دقت Matching: ۱۰۰٪ روی ۵۰ مقایسه، Data Quality: تست‌شده با ۵ ردیف خراب مصنوعی).

---

*این یک نسخه‌ی نمایشی/آموزشی است، بر پایه‌ی داده‌ی مصنوعی. قبل از استفاده‌ی واقعی روی داده‌ی یک شرکت گاز واقعی، بازبینی توسط یک مهندس مجاز (PE) لازم است.*
