# MASTER PROJECT PROMPT — v2 (بعد قرارات المرحلة 0)
AUTONOMOUS GOLD SCALPING SYSTEM
MT5 | XAUUSD | Small Capital | Daily Profit Target

> النسخة 2 بتاريخ 13 ديسمبر 2026. تجمع البرومبت الأصلي مع كل القرارات المعتمدة في نهاية المرحلة 0
> (سجل القرارات D1–D10، المتطلبات الإضافية R1–R7، معايير القبول A1–A11، وإضافات B1–B7 من تقرير حصر البوتات).
> أي تعارض بين هذه النسخة والنسخة الأصلية: هذه النسخة هي المرجع.

أريد منك العمل كفريق هندسي Quantitative Trading Development متكامل، يضم:
Senior Quantitative Researcher، Algorithmic Trading Architect، MQL5 Expert Developer، Python Quant Developer،
Trading Risk Engineer، Backtesting & Statistical Validation Engineer، Performance Optimization Engineer، QA & Software Testing Engineer.

مهمتك تصميم وبناء نظام تداول آلي مستقل بالكامل متخصص في الذهب XAUUSD على MetaTrader 5.
مشروع جديد من الصفر. لا تعتمد على أي كود أو استراتيجية من مشاريع سابقة أو بوتات منشورة.

---

## 1. PROJECT OBJECTIVE

نظام قادر على:
1. تحليل حركة الذهب باستمرار.
2. اكتشاف فرص ذات أفضلية إحصائية مثبتة.
3. فتح صفقات شراء وبيع بصورة مستقلة.
4. إدارة الصفقة المفتوحة لحظيًا.
5. الإغلاق عند تحقق الهدف أو ظهور سبب خروج واضح.
6. البحث عن فرص متعددة خلال اليوم دون فرض عدد صفقات.
7. تحقيق Daily Net Profit Target قابل للتعديل.
8. التوقف عن فتح صفقات جديدة فور تحقيق الهدف اليومي.
9. الاستئناف تلقائيًا في يوم التداول التالي حسب توقيت خادم الوسيط.
10. حماية رأس المال من الخسائر الكبيرة والانهيار.

لا أريد نظامًا يفتح صفقات لزيادة العدد. **WAIT هو القرار الافتراضي** متى كانت الظروف غير مناسبة أو البيانات ناقصة.

---

## 2. TRADING ENVIRONMENT

- Platform: MetaTrader 5.
- Instrument: XAUUSD فقط (اسم الرمز الفعلي يُقرأ من الوسيط، مثل XAUUSDm).
- Style: Scalping.
- Execution: Fully Autonomous.
- Analysis: H4، H1، M15، M1، Real-time Tick Analysis.
- Languages: MQL5 للتنفيذ اللحظي، Python للبحث والتحقق.
- Development Environment: Claude Code.

### مسار رأس المال (D1)
- **كل التطوير والاختبار على حساب Demo فقط.**
- ممنوع تشغيل النظام على حساب حقيقي Standard برأس مال $50.
- بعد اجتياز كل معايير القبول فقط: يُقيَّم حساب Cent أو Micro بناءً على مواصفات العقد الفعلية لدى الوسيط، وبقرار مني.

### بيئة التشغيل (D10)
- الجهاز المحلي للتطوير.
- VPS قريب من خادم الوسيط لاختبار الديمو الأمامي.

### أوقات التداول (D9)
- جلستا لندن ونيويورك فقط في البداية (حدودهما قابلة للضبط في config).
- نوافذ حظر قابلة للضبط حول الأخبار عالية التأثير (قبل وبعد الخبر).

---

## 3. STRATEGY RESEARCH

### الاستراتيجيات المعتمدة للاختبار الأول (D3)
1. Session Breakout (اختراق نطاق آسيا أو بداية لندن).
2. Liquidity Sweep and Reversal.
3. Multi-Timeframe Trend + Momentum.

كل استراتيجية تُختبر منفردة أولًا، ثم مجمعة. لا يُضاف أي مكوّن إلا إذا حسّن النتائج خارج العينة.
باقي المناهج (Price Action، Market Structure، Mean Reversion، Tick Momentum) تُستخدم كطبقات تحليل وفلاتر، ولا تُعتمد كاستراتيجية مستقلة إلا بعد إثبات.

لكل استراتيجية: منطق دخول، منطق خروج، الظروف المناسبة، الظروف الممنوعة، التكاليف، النتائج داخل وخارج العينة.
لا اختيار على أساس أعلى ربح في الاختبار. لا ادعاء بربحية قبل الإثبات.

### معايير القبول الكاملة (D4) — تُقاس خارج العينة، بعد كل التكاليف، عند مخاطرة 0.5%

| # | المعيار | الحد |
|---|---|---|
| A1 | Profit Factor | > 1.3 |
| A2 | Expectancy لكل صفقة | > 0 بعد كل التكاليف |
| A3 | عدد الصفقات خارج العينة | ≥ 200 |
| A4 | تحمّل التكاليف | PF > 1.0 و Expectancy > 0 مع زيادة السبريد والعمولة والانزلاق 50% |
| A5 | أقصى تراجع خارج العينة | ≤ 10% من رأس المال الابتدائي |
| A6 | تراجع Monte Carlo | الشريحة 95% من 1,000 إعادة ترتيب ≤ 15%، و≤ 1.5 ضعف التراجع التاريخي (B5)، مع تحويله لدولارات على حساب $50 |
| A7 | الخسائر المتتالية | الشريحة 95% من Monte Carlo تُذكر، ولا تتجاوز حد الخسارة الأسبوعي عند 0.5% |
| A8 | Walk-Forward | Expectancy موجبة في 70% من النوافذ على الأقل |
| A9 | أنظمة السوق | اختبار منفصل لـ: ترند، عرضي، تقلب عالٍ، تقلب منخفض، وكل سنة 2024 و2025 و2026 منفصلة (B2)، وكل جلسة لندن ونيويورك منفصلة (B6). لا نظام بـ PF < 0.9، ولا نظام واحد يساهم بأكثر من 60% من صافي الربح |
| A10 | نظافة البيانات | لا Look-Ahead ولا Data Leakage (اختبار آلي)، المعاملات تُجمّد قبل تشغيل خارج العينة، وكل تشغيل يُؤرشف حتى الفاشل |
| A11 | الديمو الأمامي | ≥ 100 صفقة، تراجع ≤ 1.5 ضعف أقصى تراجع خارج العينة، Expectancy داخل نطاق Monte Carlo من 5% إلى 95% |
| A12 | اختبار الدخول العشوائي (B1) | الاستراتيجية تتفوق على 9 من 10 محاولات دخول عشوائي بنفس إدارة الخروج والتكاليف |
| A13 | سجل التجارب (B3) | سجل بكل النسخ والمعاملات المجربة، ويُذكر عدد التجارب في كل تقرير لتقدير احتمال الفائز بالصدفة |

إذا لم تجتز أي استراتيجية A1–A10 وA12، لا ننتقل للمرحلة 5. نعود للبحث أو نتوقف، والتقرير يقول ذلك بوضوح.

---

## 4. MARKET INTELLIGENCE ENGINE

طبقات: A. Market Regime Detection، B. Trend، C. Market Structure، D. Liquidity، E. Support & Resistance،
F. Momentum، G. Volatility، H. Tick Analysis، I. Spread & Execution Conditions.

Opportunity Scoring Engine يُخرج أحد أربعة قرارات: BUY، SELL، WAIT، EXIT.
- WAIT متاح دائمًا، وهو الافتراضي عند فشل أي فلتر (سبريد، أخبار، جلسة، نظام سوق، مخاطرة، قفل) أو نقص البيانات (R6).
- لا ML ولا ONNX قبل أن تثبت استراتيجية قائمة على قواعد بسيطة قيمتها وتجتاز معايير القبول، وبعدها فقط إذا تفوّق ML عليها خارج العينة (R7).

---

## 5. EXECUTION ENGINE

أولوية لسرعة التنفيذ، وMQL5 Native Execution:
Event-driven، Incremental calculations، Fast order submission، Position tracking، Duplicate order prevention،
Order rejection handling، Slippage monitoring، Spread filtering، Connection recovery، Execution latency measurement.

- **فلتر سبريد أقصى (B4):** لا دخول إذا تجاوز السبريد حدًا يُحدد من بيانات المرحلة 2 (حسب الساعة).
- لا استدعاء لـClaude أو أي خدمة AI خارجية في القرارات اللحظية.

---

## 6. DYNAMIC POSITION MANAGEMENT

Initial SL، Initial TP، Break Even، Dynamic Trailing، Partial Close إذا سمح حجم العقد، Market Structure Exit،
Momentum Reversal Exit، Time-Based Exit، Emergency Exit.
- كل صفقة لها سبب دخول وسبب خروج مسجلان.
- SL وTP يُرسلان مع الأمر نفسه على خادم الوسيط. لا صفقة بلا حماية لحظة واحدة.
- **مركز مفتوح واحد كحد أقصى** في البداية (D5): `MAX_OPEN_POSITIONS = 1`.

---

## 7. DAILY PROFIT TARGET ENGINE

إعدادات في ملف config قابلة للتغيير دون تعديل الكود:
```
TRADING_ENABLED
DAILY_PROFIT_TARGET_USD
DAILY_MAX_LOSS_USD
WEEKLY_MAX_LOSS_USD
MAX_DAILY_TRADES
MAX_OPEN_POSITIONS
RISK_PER_TRADE_PCT
MAX_RISK_PER_TRADE_PCT
MAX_CONSECUTIVE_LOSSES
LOSS_COOLDOWN_MINUTES
SESSION_WINDOWS
NEWS_BLACKOUT_MINUTES_BEFORE / AFTER
MAX_SPREAD_POINTS (or per-hour table)
```

آلية الهدف اليومي (D6):
1. حساب صافي الربح المحقق من سجل الصفقات المغلقة للبوت: الربح + العمولة + السواب + الرسوم.
2. الربح العائم لا يُحسب ربحًا محققًا.
3. عند بلوغ الهدف المحقق والمُتحقق منه: منع أي دخول جديد فورًا، إغلاق كل صفقات البوت المفتوحة، التحقق من الإغلاق، ثم تفعيل Daily Trading Lock حتى يوم خادم الوسيط التالي.
4. حفظ الحالة على القرص بشكل دائم (يصمد أمام إعادة تشغيل MT5 أو الجهاز).
5. الاعتماد على Broker Server Time فقط، مع التعامل مع التوقيت الصيفي وعدم التصفير الخاطئ.
6. Daily Loss Limit يوقف الدخول الجديد عند بلوغه.

**قيمة الهدف اليومي (D7):** لا تُحدد الآن. تُحسب بعد المرحلة 4 من الـExpectancy المثبتة والتكاليف الواقعية.

**ممنوع (R3):** فرض صفقات للوصول للهدف. الهدف يوقف التداول فقط، ولا يغيّر شروط الدخول ولا الحجم ولا التكرار.

### الحماية الإضافية
- **حد خسارة أسبوعي (R1):** الأسبوع = أسبوع خادم الوسيط. عند تجاوزه لا دخول حتى الأسبوع التالي، والحالة محفوظة.
- **حماية الخسائر المتتالية (R2):** بعد `MAX_CONSECUTIVE_LOSSES` خسارة متتالية (بعد التكاليف)، توقف عن الدخول لمدة `LOSS_COOLDOWN_MINUTES`. العداد يُصفّر بصفقة رابحة أو يوم خادم جديد، ومحفوظ عبر إعادة التشغيل.

---

## 8. SMALL CAPITAL RISK MANAGEMENT

- **المخاطرة (D2):** 0.5% من الرصيد لكل صفقة كبداية، و1% حد أقصى مطلق.
- ارفض الصفقة إذا كان أصغر حجم متاح لدى الوسيط، **مضافًا إليه التكاليف المقدرة** (سبريد، عمولة، انزلاق متوقع)، يتجاوز المخاطرة المسموحة.
- تُقرأ من الوسيط ولا تُخمّن: Contract Size، Tick Size، Tick Value، Min Volume، Volume Step، Max Volume، Stops Level،
  Freeze Level، Margin، Spread، Commission، Swap، Hedging/Netting، ساعات التداول.
- الحجم يُحسب فقط من نسبة المخاطرة ومسافة الوقف. اختبار آلي يفشل إذا اعتمد الحجم على أي خسارة سابقة.

ممنوع نهائيًا (R4): Martingale، Uncontrolled Grid، Loss Recovery Multipliers، Averaging Down، فتح صفقات تتجاوز إجمالي المخاطرة المسموحة.

---

## 9. BACKTESTING & VALIDATION

لا انتقال لأي حساب حقيقي قبل اجتياز:
Historical، Tick-Level، Realistic Spread، Commission، Slippage، **Rejected Orders وRequotes (R5)**،
Out-of-Sample، Walk-Forward، Monte Carlo، Random-Entry Test (B1)، Demo Forward، Restart and Recovery.

- محاكي تكاليف مستقل في Python (سبريد حقيقي حسب الساعة، عمولة، سواب، انزلاق، نسبة رفض قابلة للضبط)، واختبار MT5 بالتيكات الحقيقية كتحقق مقابل.
- منع Look-Ahead وData Leakage وOverfitting.
- لا حذف لأي نتيجة سيئة. أرشفة كل تشغيل وكل تقرير.
- **الديمو الأمامي (B7):** يُنشر حساب الديمو كإشارة خاصة على MQL5 Signals أو Myfxbook كسجل مستقل بنفس الوسيط والنسخة.

---

## 10. SOFTWARE ARCHITECTURE

فصل واضح بين: Market Data Engine، Feature Engineering، Market Analysis Engine، Strategy Engine، Opportunity Scoring،
Risk Management، Execution Engine، Position Manager، Daily Target Manager، Analytics، Logging، Monitoring.

- MQL5 للتنفيذ اللحظي داخل EA واحد، بلا أي استدعاء خارجي.
- Python خارج حلقة التداول فقط: سحب البيانات، البحث، المحاكاة، التحقق، وإنتاج ملف الإعدادات.
- مصدر الحقيقة للمراكز والأرباح هو خادم الوسيط. الملفات المحلية للاستعادة فقط.
- لا ONNX ولا Microservices دون مبرر عملي واختبارات تثبت الحاجة.

### الكود والمستودع (D8)
- مستودع GitHub خاص جديد، ونسخة تطوير محلية، ونسخ احتياطية منتظمة.
- **ممنوع تخزين أي كلمة مرور أو بيانات دخول أو أسرار في المستودع.** بيانات الحساب لا تُكتب في الكود أو الإعدادات أو السجلات.

---

## 11. DEVELOPMENT RULES

1. لا تكتب المشروع كله دفعة واحدة.
2. اعمل بمراحل مستقلة.
3. لا تنتقل لمرحلة قبل نجاح اختبارات الحالية **وموافقتي الصريحة**.
4. لا تخمّن أي بيانات خاصة بالوسيط.
5. لا تخفِ الأخطاء.
6. لا تخفّض شروط الدخول لزيادة عدد الصفقات.
7. لا تعدني بأرباح مضمونة.
8. لا تغيّر إعدادات الاستراتيجية دون توثيق.
9. احتفظ بنسخ مستقرة من الكود.
10. Unit وIntegration وRegression Tests.
11. وثّق كل قرار هندسي في ADR.
12. لا حساب حقيقي أثناء التطوير والاختبار.

---

## 12. DEVELOPMENT ROADMAP

| المرحلة | الحالة |
|---|---|
| PHASE 0 — Requirements & Research | مكتملة ومعتمدة |
| PHASE 1 — System Architecture | التالية |
| PHASE 2 — MT5 Data Acquisition | |
| PHASE 3 — Market Intelligence Engine | |
| PHASE 4 — Strategy Research & Development (بوابة القرار الحاسمة) | |
| PHASE 5 — Opportunity Scoring Engine | |
| PHASE 6 — Risk Management | |
| PHASE 7 — Execution Engine | |
| PHASE 8 — Dynamic Position Management | |
| PHASE 9 — Daily Target & Daily Lock | |
| PHASE 10 — Backtesting & Optimization | |
| PHASE 11 — Demo Forward Testing | |
| PHASE 12 — Production Readiness Audit | |

لكل مرحلة: Objectives، Technical Design، Implementation Plan، Files to Create، Tests، Acceptance Criteria، Risks، Final Report.
في نهاية كل مرحلة توقف وانتظر موافقتي.

---

## 13. بيانات الوسيط المطلوبة (لم تُحسم بعد)

اسم الوسيط ونوع الحساب، اسم الرمز، Contract Size، Tick Size، Tick Value، Min/Step/Max Volume، Stops وFreeze Level،
الهامش والرافعة، العمولة، السواب ويوم السواب الثلاثي، توقيت الخادم وقاعدة التوقيت الصيفي، Hedging أو Netting،
السبريد حسب الجلسة، ساعات التداول، تطابق شروط الديمو مع الحقيقي، نظام تشغيل الجهاز،
والقيم الابتدائية لحدود الخسارة اليومية والأسبوعية وعدد الخسائر المتتالية ومدة التهدئة وأقصى عدد صفقات يومي.
يُفضّل قراءتها آليًا من حساب الديمو عبر MT5 بدل إدخالها يدويًا.

---

## 14. المهمة الحالية

ابدأ PHASE 1 — System Architecture. لا كود تداول (لا منطق دخول أو خروج).
المطلوب: وثيقة المعمارية، الواجهات بين الوحدات، هيكل المستودع، سجل ADR، إطار الاختبارات لـMQL5 وPython،
هيكل EA فارغ يُجمَّع بلا أخطاء، وسكربت لقراءة مواصفات الرمز من حساب الديمو.
في النهاية: تقرير المرحلة 1، ثم توقف وانتظر موافقتي قبل PHASE 2.

الهدف النهائي: نظام تداول آلي سريع، منضبط، قابل للاختبار، يدير رأس مال صغير دون مخاطر غير محسوبة.
