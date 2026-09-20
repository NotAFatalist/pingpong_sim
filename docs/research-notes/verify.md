# Verify — взаимная проверка находок

Источник: `dive_01.md` (измерения 01–02), `dive_02.md` (03–04), `dive_03.md` (05), `dive_04.md` (06–07), `map.md`, `file_analysis.md`.

## Высокая достоверность (≥2 независимых источника)

| Находка | Измерения | Опора |
|---|---|---|
| Партия до 11 очков, подача чередуется каждые 2 очка, при 10-10 — каждое очко | 01 | три независимых изложения правил[^ittf-scoring][^pongfit-rules][^stigaus-rules] |
| UCB1 достигает логарифмического regret без знания средних и дисперсий | 03 | Auer 2002[^auer-2002] + Harvard-обзор[^harvard-zhao] + NeurIPS[^neurips-logbayes] |
| Thompson Sampling асимптотически оптимален в бернуллиевской постановке | 03 | Agrawal & Goyal[^agrawal-ts] + Harvard[^harvard-zhao] |
| ε-greedy при фиксированном ε даёт линейный regret | 03 | обсуждение линейного regret[^linear-regret-se] + определение правила[^river-epsgreedy] |
| Адверсариальная рамка (EXP3) даёт иной порядок гарантий, чем стохастическая | 03–04 | banditalgs[^banditalgs-exp3] + Neu & Olkhovskaya[^neu-2020] |
| Спортивный выбор подачи описывается смешанным равновесием, выигрыш выравнивается по используемым опциям | 04 | Walker & Wooders[^walker-wooders] + JPE[^jpe-disequilibrium] |
| Работа Walker & Wooders — первая, тестировавшая минимакс на спортивных данных; линия жива в 2025–2026 | 04 | Depoorter 2025[^uclawsf-depoorter] + Emory 2026[^emory-kim] |
| UCB1 и Thompson при n = 1e6 статистически неразличимы по win rate | 05 | расчёт worker'а (z = 0.46; p ≈ 0.65; нужно ~37 млн на ветку) и независимый расчёт оркестратора (SE_diff ≈ 0.0007) совпали |
| CRN — стандартный метод снижения дисперсии именно для оценок разностей | 05 | Yang & Nelson 1991[^common-random-numbers] + Murphy 2013[^crn-healthcare] |
| Параметры FuncAnimation, `blit`, реестр писателей, поведение `save_count` | 06–07 | документация Matplotlib[^mpl-funcanimation][^mpl-writers] + практические разборы[^scipython-blit][^geeksforgeeks-funcanimation] |
| `imageio-ffmpeg` позволяет писать mp4 без системного ffmpeg | 06 | PyPI[^imageio-ffmpeg] + GitHub[^imageio-ffmpeg-github] |
| GIF ограничен 256 цветами на кадр | 06 | Wikipedia[^gif-wiki] + SVGator[^svgator-gif] |
| Анимация обучения (оценки/постериоры/regret) — стандарт объяснения бандитов | 07 | Wikipedia MAB[^mab-wiki] + Gibberblot[^gibberblot-bandits] |

## Средняя достоверность (один источник, но авторитетный)

| Находка | Измерение | Источник |
|---|---|---|
| 11.6 % очков выигрывается напрямую подачей, 22.4 % — третьим ударом, 1.5 % — ошибки подачи | 01 | Djokić 2020[^djokic-serve-analysis] — академическая работа, но единственная найденная с такой разбивкой |
| Преимущество подающего убывает с ростом числа ударов | 01 | Liu 2025[^liu-2025] |
| Результативность конкретной техники приёма ~60 % | 02 | PMC-разбор тактики[^pmc-attack-rules] |
| Связь реактивной ловкости и качества удара измерима | 02 | Tian 2025[^pmc-tian] |
| Нестационарные расширения (discounted TS, sliding-window TS) | 03 | Qi 2025[^qi-2025] |
| Регрет-оптимум неоптимален для идентификации лучшей руки | 03 | Degenne 2019[^degenne-bai] |
| Эффект Магнуса и inverse Magnus определяют полёт мяча с вращением | 07 | Wikipedia Magnus[^magnus-wiki] + IntechOpen[^intechopen-tt] |
| Множественные сравнения требуют поправки на α-инфляцию | 05 | Lee & Lee 2018[^multiple-comparisons] |

## Низкая достоверность

| Находка | Измерение | Почему |
|---|---|---|
| ~49 % очков выигрывается на своей подаче | 01 | любительский разбор матчей[^pingskills-serve-adv] |
| ~60 вариаций подачи у тренера | 01 | тренерский блог[^ttcoach-variations] |
| Время реакции как «недооценённый фактор» | 02 | популярный источник, к тому же перенос из тенниса[^sports2science-rt] |

## Противоречия (не сглаживать)

1. **«Кто лучше» зависит от метрики.** По win rate Thompson и UCB1 неразличимы (разница 0.0324 п.п. против SE_diff 0.0706 п.п.). По pseudo-regret Thompson лучше UCB1 вчетверо (256 против 1013). Это не ошибка, а разные вопросы: win rate — про средний исход, regret — про то, сколько розыгрышей потрачено на исследование. Порядок по двум метрикам совпадает по знаку, но доказательная сила у них разная.
2. **Pseudo-regret и realized regret расходятся.** У Thompson 256 против 622, у UCB1 1013 против 946. Отношения разные из-за дисперсии: pseudo-regret детерминирован по выбранным рукам, realized — шумная сумма. Сравнивать стратегии по realized regret без интервалов нельзя.
3. **Оракул против равновесия.** Проект измеряет regret относительно лучшей фиксированной руки (μ* = 0.5292). Спортивная литература предсказывает смешанное равновесие, где выигрыш выравнивается по используемым опциям[^walker-wooders][^jpe-disequilibrium]. Это разные эталоны, и они взаимно не заменяют друг друга.
4. **Реализм матрицы.** Проект: 36 независимых равномерных чисел, равномерный профиль приёма, один бернуллиевский исход на розыгрыш. Домен: 11.6 % прямых побед подачей, 22.4 % третьим ударом, 1.5 % ошибок подачи, затухание преимущества с длиной розыгрыша[^djokic-serve-analysis][^liu-2025]. Модель сжимает многоударовую структуру в одну монетку.
5. **Стационарность против обучающегося соперника.** Проект: неизменные μ на 10⁶ розыгрышей. Домен: приём — активное решение[^pmc-attack-rules], а против адаптирующегося соперника корректна адверсариальная рамка[^banditalgs-exp3].
6. **Спортивная таксономия не закреплена.** `SERVE_NAMES` живут только в скрипте анимации; в модели подачи остаются `serve_1..serve_6`. Связь между спортивным смыслом и строкой матрицы нигде не зафиксирована — и это единственная причина, по которой «Topspin» и «Backspin» в анимации выглядят одинаково.

## Реальные расхождения, требующие честной пометки

- **Минимакс в настольном теннисе не подтверждён.** Все найденные работы — теннисные. Перенос логичен структурно, но остаётся переносом.
- **Обучение принимающего внутри матча — пробел.** Прямых данных не найдено. Модель предполагает стационарность, не имея подтверждения.
- **По двум поисковым запросам методологической линии поиск был недоступен** (отмечено самим worker'ом в `dive_03.md`); выводы по этим пунктам опираются на его собственные расчёты и уже полученные источники.

## Сводка цитируемых источников

Правила и структура матча: [^ittf-scoring], [^pongfit-rules], [^stigaus-rules]
Домен настольного тенниса: [^djokic-serve-analysis], [^liu-2025], [^pmc-attack-rules], [^pmc-tian], [^ttcoach-variations], [^ttd-spin], [^pingskills-serve-adv]
Теория бандитов: [^auer-2002], [^lai-robbins], [^agrawal-ts], [^harvard-zhao], [^neurips-logbayes], [^linear-regret-se], [^river-epsgreedy], [^degenne-bai], [^qi-2025], [^banditalgs-exp3], [^neu-2020]
Спортивная теория игр: [^walker-wooders], [^jpe-disequilibrium], [^uclawsf-depoorter], [^emory-kim]
Методология: [^common-random-numbers], [^crn-healthcare], [^mc-error], [^wilson-interval], [^multiple-comparisons], [^replications-required]
Анимация: [^mpl-funcanimation], [^mpl-writers], [^mpl-ffmpegwriter], [^imageio-ffmpeg], [^imageio-ffmpeg-github], [^gif-wiki], [^svgator-gif], [^mpl-agg], [^scipython-blit], [^geeksforgeeks-funcanimation], [^mab-wiki], [^gibberblot-bandits], [^magnus-wiki], [^intechopen-tt]

[^neurips-logbayes]: Atsidakou, A. et al. Finite-Time Logarithmic Bayes Regret Upper Bounds. 2023. https://proceedings.neurips.cc/
[^ittf-scoring]: Table Tennis Rules: The Complete Official Guide — Topspin11. 2026-03-14. https://topspin11.com/
[^pongfit-rules]: Official Rules of Table Tennis. pongfit.org. https://www.pongfit.org/
[^stigaus-rules]: Understanding Olympic Table Tennis Rules. stigaus.com. https://www.stigaus.com/
[^djokic-serve-analysis]: Djokić, Z. et al. Serve analyses of elite European table tennis matches. 2020. https://www.researchgate.net/
[^liu-2025]: Liu, R. et al. Performance assessment in elite table tennis matches. Springer. 2025. https://link.springer.com/
[^pmc-attack-rules]: Explanation and verification of the rules of attack in table tennis tactics. PMC8742926. 2022-01-08. https://pmc.ncbi.nlm.nih.gov/articles/PMC8742926
[^pmc-tian]: Tian, J. et al. Reaction agility and stroke effect in table tennis. PMC. 2025. https://pmc.ncbi.nlm.nih.gov/
[^ttcoach-variations]: How many different serves should you use? tabletenniscoach.me.uk. 2021-10-11. https://www.tabletenniscoach.me.uk/
[^ttd-spin]: The types of spin the pros put on serves? tabletennisdaily.com. 2018-02-02. https://www.tabletennisdaily.com/
[^pingskills-serve-adv]: Does the server have an advantage. pingskills.com. https://www.pingskills.com/
[^sports2science-rt]: Reaction Time in Tennis. sports2science.com. 2026-06-15. https://www.sports2science.com/
[^auer-2002]: Auer, P. et al. Finite-time Analysis of the Multiarmed Bandit Problem. 2002. https://homes.di.unimi.it/
[^lai-robbins]: Lai–Robbins lower bound. Wikipedia. https://en.wikipedia.org/
[^agrawal-ts]: Agrawal, S. & Goyal, N. Further Optimal Regret Bounds for Thompson Sampling. https://proceedings.mlr.press/
[^harvard-zhao]: Zhao, K. H. Regret-Based Algorithms for Multi-Armed Bandits. 2020. https://dash.harvard.edu/
[^linear-regret-se]: Linear Regret for epsilon-greedy algorithm. stats.stackexchange.com. 2016-01-11. https://stats.stackexchange.com/
[^river-epsgreedy]: EpsilonGreedyRegressor. riverml.xyz. https://riverml.xyz/
[^degenne-bai]: Degenne, R. et al. Bridging the gap between regret minimization and best arm identification. https://proceedings.mlr.press/v89/degenne19a/degenne19a.pdf
[^qi-2025]: Qi, H. et al. Thompson Sampling for Non-Stationary Bandit Problems. 2025. https://www.mdpi.com/
[^banditalgs-exp3]: Adversarial bandits — Bandit Algorithms. 2016-10-01. https://banditalgs.com/
[^neu-2020]: Neu, G. & Olkhovskaya, J. Efficient and robust algorithms for adversarial linear contextual bandits. 2020. https://proceedings.mlr.press/
[^walker-wooders]: Walker, M. & Wooders, J. Minimax Play at Wimbledon. 2001. https://www.johnwooders.com/
[^jpe-disequilibrium]: Disequilibrium Play in Tennis. Journal of Political Economy. https://www.journals.uchicago.edu/
[^uclawsf-depoorter]: Depoorter, B. Minimax Under Pressure: The Case of Tennis. 2025. https://repository.uclawsf.edu/
[^emory-kim]: Kim, M. Dynamic Minimax Behavior in Professional Tennis Serves. Emory ETD. 2026. https://etd.library.emory.edu/
[^common-random-numbers]: Yang, W-N. & Nelson, B. Using common random numbers and control variates in multiple-comparison procedures. 1991. https://pubsonline.informs.org/
[^crn-healthcare]: Murphy, D. R. et al. Using Common Random Numbers in Health Care Cost-Effectiveness Simulation Modeling. 2013. https://pmc.ncbi.nlm.nih.gov/
[^mc-error]: Koehler, E. et al. On the Assessment of Monte Carlo Error in Simulation-Based Statistical Analyses. 2009. https://pmc.ncbi.nlm.nih.gov/
[^wilson-interval]: Binomial proportion confidence interval. Wikipedia. https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval
[^multiple-comparisons]: Lee, S. & Lee, D. K. What is the proper way to apply the multiple comparison test? 2018. https://pmc.ncbi.nlm.nih.gov/
[^replications-required]: Mundform, D. J. et al. Number of Replications Required in Monte Carlo Simulation Studies. 2011. https://digitalcommons.wayne.edu/
[^mpl-funcanimation]: Matplotlib. matplotlib.animation.FuncAnimation. https://matplotlib.org/stable/api/_as_gen/matplotlib.animation.FuncAnimation.html
[^mpl-writers]: Matplotlib. Animation API (MovieWriter registry). https://matplotlib.org/stable/api/animation_api.html
[^mpl-ffmpegwriter]: Matplotlib. matplotlib.animation.FFMpegWriter. https://matplotlib.org/stable/api/_as_gen/matplotlib.animation.FFMpegWriter.html
[^imageio-ffmpeg]: PyPI. imageio-ffmpeg. https://pypi.org/project/imageio-ffmpeg/
[^imageio-ffmpeg-github]: GitHub (imageio). ImageIO-FFMPEG. https://github.com/imageio/imageio-ffmpeg
[^gif-wiki]: Wikipedia. GIF. https://en.wikipedia.org/wiki/GIF
[^svgator-gif]: SVGator. Animated GIF Best Practices. 2026-03-12. https://www.svgator.com/blog/animated-gif-best-practices/
[^mpl-agg]: Matplotlib. Backends (Agg). https://matplotlib.org/stable/users/explain/figure/backends.html
[^scipython-blit]: scipython. Animating a decaying sine curve 2: blitting. https://scipython.com/blog/animating-a-decaying-sine-curve-2-blitting/
[^geeksforgeeks-funcanimation]: GeeksforGeeks. Matplotlib.animation.FuncAnimation class in Python. 2025-07-12. https://www.geeksforgeeks.org/matplotlib-animation-funcanimation-class-in-python/
[^mab-wiki]: Wikipedia. Multi-armed bandit. https://en.wikipedia.org/wiki/Multi-armed_bandit
[^gibberblot-bandits]: Gibberblot. Multi-armed bandits — Mastering Reinforcement Learning. https://gibberblot.github.io/rl-notes/single-agent/multi-armed-bandits.html
[^magnus-wiki]: Wikipedia. Magnus effect. https://en.wikipedia.org/wiki/Magnus_effect
[^intechopen-tt]: IntechOpen. Table Tennis and Physics. https://www.intechopen.com/chapters/83844
