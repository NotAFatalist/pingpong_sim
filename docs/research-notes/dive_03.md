## Dimension 05: Методология Монте-Карло — неопределённость и сравнение

### Current State
- В эксперименте 4 стратегии × 1 000 000 «розыгрышей», кривые сходимости пишутся каждые 1 000 розыгрышей (1 000 контрольных точек на стратегию); доверительные интервалы **не считаются нигде** — это делает все заявленные win rate точечными оценками без меры погрешности.
- Каждая стратегия получает собственный поток ГПСЧ `random.Random(seed + 7919*(k+1))` при общем `seed = 42`: потоки независимы, но **не парные** — общие случайные числа (common random numbers, CRN) между стратегиями не используются, поэтому сравнения «лоб в лоб» лишены основного механизма снижения дисперсии разности[^common-random-numbers].
- Для доли Бернулли канонический Wald-интервал `p̂ ± z·sqrt(p̂(1−p̂)/n)` — худший по покрытию на краях; Монте-Карло-практика рекомендует Wilson score interval как дефолт, Clopper–Pearson — как консервативный «exact»-вариант[^wilson-interval][^clopper-pearson][^proportion-ci-comparison].
- Оценка ошибки Монте-Карло (Monte Carlo error, MCE) определяется как стандартное отклонение самой Монте-Карло-оценки, и её нужно сообщать наравне с точечной оценкой[^mc-error].
- Накопленные (cumulative) кривые сходимости по построению сильно автокоррелированы: каждая контрольная точка вложена в предыдущую, а не является независимым прогоном.
- Число репликаций — предмет отдельного анализа: в литературе воспроизведение целевой статистики с заданной точностью часто достигается уже при ≤5 000 репликаций, но это верно для коротких «внутренних» MC-экспериментов, а не для оценки доли с точностью 1e-4[^replications-required].
- Сравнение 4 стратегий порождает 6 парных сравнений → риск α-инфляции, требующий поправки на множественность (Bonferroni и др.)[^multiple-comparisons].

[^wilson-interval]: Wikipedia. Binomial proportion confidence interval. https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval
[^clopper-pearson]: GraphPad. Three methods for computing the CI of a proportion (Prism guide). https://www.graphpad.com/
[^proportion-ci-comparison]: Franco C. et al. 2019. Comparative Study of Confidence Intervals for Proportions. https://pmc.ncbi.nlm.nih.gov/
[^common-random-numbers]: Yang W-N., Nelson B. 1991. Using common random numbers and control variates in multiple-comparison procedures. https://pubsonline.informs.org/
[^mc-error]: Koehler E., Brown E., Haneuse S-J. 2009. On the Assessment of Monte Carlo Error in Simulation-Based Statistical Analyses. https://pmc.ncbi.nlm.nih.gov/
[^replications-required]: Mundform D.J. et al. 2011. Number of Replications Required in Monte Carlo Simulation Studies. https://digitalcommons.wayne.edu/
[^multiple-comparisons]: Lee S., Lee D.K. 2018. What is the proper way to apply the multiple comparison test? https://pmc.ncbi.nlm.nih.gov/
[^numpy-vectorization]: Itamar Turner-Trauring (PythonSpeed). 2022. The limits of Python vectorization as a performance technique. https://pythonspeed.com/
[^numpy-vectorization-mc]: J.B. Hender. Vectorization and Monte Carlo Estimation. https://jbhender.github.io/

### Key Evidence
| Данные | Значение/описание | Время | Дословная выдержка | Самооценка достоверности | Источник |
|---|---|---|---|---|---|
| Clopper–Pearson | «exact»-метод, гарантирует покрытие ≥ номинала, консервативен | 2023 | "The so called \"exact method\" of Clopper and Pearson" | средняя | [^clopper-pearson] |
| Wilson vs CP | Wilson проще по форме, менее консервативен, чем Clopper–Pearson | 2019 | "They note that the interval is simpler in form than the Wilson interval, is not as conservative as the Clopper-Pearson interval, and performs better than the" | средняя | [^proportion-ci-comparison] |
| CRN — назначение | CRN «затачивает» оценки именно разностей между системами | 1991 | "Common random numbers is a well known variance reduction technique that is used to sharpen estimators of differences." | высокая | [^common-random-numbers] |
| CRN — эффект | Полное использование CRN дало снижение дисперсии на 93.6% относительно прогонов без CRN | 2013 | "The full use of CRNs provided a 93.6 percent reduction in variance compared to simulations not using the technique." | высокая | [^crn-healthcare] |
| MCE | MCE — это стандартное отклонение Монте-Карло-оценки | 2009 | "We define Monte Carlo error to be the standard deviation of the Monte Carlo estimator" | высокая | [^mc-error] |
| Число репликаций | Часто достаточно ≤5 000 репликаций для воспроизведения целевой статистики | 2011 | "In many cases, only 5,000 replications or fewer were required." | средняя | [^replications-required] |
| Множественные сравнения | α-инфляция при одновременной проверке многих гипотез | 2018 | "we discuss how to test multiple hypotheses simultaneously while limiting type I error rate, which is caused by α inflation" | высокая | [^multiple-comparisons] |
| Векторизация numpy | Векторизация заменяет явные Python-циклы bulk-операциями над массивами | 2022 | "Vectorization in Python, as implemented by NumPy, can give you faster operations by using fast, low-level code to operate on bulk data." | высокая | [^numpy-vectorization] |
| Векторизация и MC | Векторизация — техника избегания явных циклов ради производительности | 2023 | "Vectorization is a programming technique used to avoid explicit loops in order to improve the performance and, sometimes, readability of code." | средняя | [^numpy-vectorization-mc] |

[^crn-healthcare]: Murphy D.R. et al. 2013. Using Common Random Numbers in Health Care Cost-Effectiveness Simulation Modeling. https://pmc.ncbi.nlm.nih.gov/

### Расчёты worker'а (не внешний источник)

**Дано:** n = 1 000 000 на стратегию; p̂(UCB1) = 0.528287; p̂(Thompson) = 0.528611; μ* (oracle) = 0.529233.

**1) Полуширина 95%-интервала (Wald) для доли, n = 1e6.**
- σ² = p(1−p) при p ≈ 0.5283: 0.5283 × 0.4717 = **0.24920**
- SE = sqrt(0.24920 / 1e6) = sqrt(2.4920e-7) = **0.00049920** (≈ 0.0499 п.п.)
- Полуширина 95% = 1.96 × 0.00049920 = **0.000978** (≈ **0.0978 п.п.**)
- Т.е. 95% CI(UCB1) ≈ [0.52731; 0.52926], 95% CI(Thompson) ≈ [0.52763; 0.52959].

**2) Wilson-интервал при том же n** (для проверки, что выбор метода почти не влияет):
- z² = 3.8416; z²/n = 3.84e-6; центр почти равен p̂; член z²/(4n²) = 9.6e-13 пренебрежим.
- Полуширина Wilson = 1.96 × sqrt(0.24920/1e6 + 9.6e-13) ≈ **0.000978** — совпадает с Wald до 6-го знака.
- Вывод: при n = 1e6 Wald ≈ Wilson ≈ Clopper–Pearson (различия порядка 1e-6). Выбор метода критичен при малых n и p у границ, а не здесь.

**3) Интервал для разницы долей (непарные потоки).**
- Δ = 0.528611 − 0.528287 = **0.000324** (0.0324 п.п.)
- SE_diff(независимые) = sqrt(SE₁² + SE₂²) = 0.00049920 × sqrt(2) = **0.0007060**
- z = 0.000324 / 0.0007060 = **0.459**; двустороннее p ≈ **0.646**
- 95% CI разности = 0.000324 ± 1.96 × 0.0007060 = 0.000324 ± 0.001384 → **[−0.00106; +0.00171]**

**Вывод по различимости:** наблюдаемая разница (0.0324 п.п.) **меньше половины стандартной ошибки разности** (0.0706 п.п.) — UCB1 и Thompson при n = 1e6 **статистически неразличимы**. Более того, разница (0.0324 п.п.) в ~30 раз меньше полуширины индивидуального 95%-CI (0.0978 п.п.); их интервалы перекрываются почти полностью.

**4) Сколько нужно прогонов, чтобы «поймать» такую разницу.**
- Формула: n_на_группу = 2(z_{α/2} + z_β)² · p(1−p) / Δ², при α = 0.05, power = 0.80 → (1.96+0.84)² = 7.84
- Числитель: 2 × 7.84 × 0.24920 = **3.907**
- Δ² = 0.000324² = **1.0498e-7**
- n = 3.907 / 1.0498e-7 ≈ **3.72e7** (≈ **37 млн** на стратегию, ≈ 74 млн суммарно)
- Т.е. текущего 1e6 не хватает примерно в **37 раз** на ветку, чтобы заявлять превосходство Thompson над UCB1 при непарных потоках.

**5) Что дают парные потоки (common random numbers).**
- Var(Δ) = 2σ²(1−ρ), где ρ — корреляция, внесённая общими случайными числами.
- ρ = 0.90 → SE_diff = 0.0004992 × sqrt(0.2) = **0.000223** → z = 0.000324/0.000223 = 1.45; p ≈ **0.147** (всё ещё не значимо).
- ρ = 0.99 → SE_diff = 0.0004992 × sqrt(0.02) = **0.0000706** → z = 0.000324/0.0000706 = **4.59**; p < 0.001 (**значимо**).
- Итог: CRN мог бы сделать разницу обнаружимой, но только при очень высокой корреляции (ρ ≳ 0.98), чего нельзя предполагать без измерения; при p = 0.528 различия в поведении стратегий дают разнонаправленные «выигрыши», поэтому высокая ρ не гарантирована.

**6) Автокорреляция накопленных кривых.**
- 1 000 контрольных точек — это кумулятивные средние (вложенные), а не 1 000 независимых прогонов. Эффективный размер выборки для оценки дисперсии по этим точкам много меньше 1 000; наивный SE по 1 000 точкам занизит погрешность. Правильная схема — считать SE по финальному n = 1e6 и/или использовать батч-метод (batch means) / репликации.

**7) Поправка на множественность.**
- 4 стратегии → 6 парных сравнений. Bonferroni: α' = 0.05/6 = **0.00833** → критический |z| = **2.64**.
- Порог различимости по разнице: |Δ| ≥ 2.64 × 0.0007060 = **0.00186** (0.186 п.п.). Наблюдаемые 0.0324 п.п. меньше в ~57 раз.

**8) Воспроизводимость и производительность.**
- Единственный seed = 42 и один прогон на стратегию → нет оценки межпрогонной вариабельности; правильнее R ≥ 20–100 независимых прогонов с разными seed, и уже по ним считать mean ± SE (и/или бутстрэп по репликациям).
- Изолированные потоки ГПСЧ (`seed + 7919*(k+1)`) — хорошо для воспроизводимости и воспроизводимых веток, но, повторюсь, они **не** являются CRN.
- Ускорение: numpy-векторизация (генерация `rng.random(n)` батчами), dtype int8/bool для исходов, отказ от Python-циклов на миллион итераций; фиксировать `numpy`-версию и `Generator`-API (PCG64) — разные версии numpy не гарантируют идентичные потоки.

### Tensions & Counter-arguments
- **«Thompson лучше UCB1» при 1e6 — не поддерживается:** разница 0.0324 п.п. против SE_diff 0.0706 п.п. (z = 0.46, p ≈ 0.65); нужен порядок ~37 млн розыгрышей на ветку для 80% power. Утверждение следует формулировать как «неразличимы»[^mc-error][^multiple-comparisons].
- **Отсутствие CI — не «строгость», а потеря информации:** без интервалов невозможно отличить «Thompson лучше» от «шум»; MCE обязан сообщаться вместе с точечной оценкой[^mc-error].
- **Непарные потоки завышают дисперсию сравнения:** CRN есть стандартный метод «заострения» оценок разностей; отказ от него — методологическая потеря, а не нейтральный выбор[^common-random-numbers][^crn-healthcare].
- **Контрдовод «CRN всегда спасёт»:** даже при ρ = 0.90 разница остаётся незначимой; CRN помогает, но не создаёт эффект из воздуха — нужна высокая корреляция и/или больше розыгрышей.
- **Единственный seed:** один прогон не позволяет оценить вариабельность между запусками; результат не отличим от удачной (или неудачной) реализации потока[^replications-required].
- **Автокорреляция кривых:** 1 000 контрольных точек выглядят как большая выборка, но это вложенные кумулятивные средние; наивная оценка SE по ним занижает неопределённость.
- **Множественные сравнения:** 6 пар без поправки дают α-инфляцию; даже с Bonferroni порог различимости 0.186 п.п. на порядок больше наблюдаемой разницы[^multiple-comparisons].
- **«1e6 розыгрышей достаточно»:** для оценки абсолютного win rate с точностью ~0.1 п.п. — да; для различения стратегий с разницей ~0.03 п.п. — нет[^replications-required].
- **Ускорение vs корректность:** векторизация numpy и батчи ускоряют прогон, но не заменяют статистическую схему (репликации, CRN, интервалы)[^numpy-vectorization].

### Заметка о покрытии источников
- Два поисковых запроса (Wilson-формула verbatim, практики воспроизводимости seed/версии библиотек) вернули `search_unavailable`; по этим двум темам использованы только уже полученные источники и расчёты worker'а, что отмечено самооценкой достоверности в таблице.
