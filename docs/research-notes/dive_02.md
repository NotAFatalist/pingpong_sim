# Dimension 03: Теория бандитов — границы regret и метрики

## Current State
- Канонический результат для стохастических бандитов: UCB1 достигает **логарифмического** regret, не зная ни средних, ни дисперсий: «we show that an index-based policy called UCB1-NORMAL, see figure 4, achieves logarithmic regret uniformly over n without knowing means and variances of…»[^auer-2002]. Работа Auer et al. 2002 цитируется более 10 500 раз — это базовая точка отсчёта для интерпретации чисел проекта.
- Существует асимптотическая **нижняя** граница: «The Lai–Robbins lower bound gives an asymptotic lower bound on the regret that any uniformly good algorithm must incur in the stochastic multi-armed bandit…»[^lai-robbins]. То есть O(log T) — не «хорошая опция», а порядок, ниже которого нельзя опуститься в этой постановке.
- Thompson Sampling имеет собственные оптимальные границы: «In one of the earliest works on stochastic bandit problems, Thompson [1933] proposed a natural randomized Bayesian algorithm to minimize regret»[^agrawal-ts] — и в бернуллиевской постановке TS, KL-UCB и Bayes-UCB «are all able to achieve regret optimality asymptotically (in the Bernoulli reward setting)»[^harvard-zhao].
- ε-greedy с **фиксированным** ε даёт **линейный** regret — это разбирается как отдельный вопрос именно потому, что постоянная доля исследования ε никогда не затухает[^linear-regret-se][^river-epsgreedy]. В модели проекта ε = 0.1, то есть ~10 % розыгрышей навсегда отдаются случайному исследованию.
- Регрет-минимизация и идентификация лучшей руки — **разные задачи**: «an algorithm that is optimal for regret minimization is sub-optimal for best arm identification because its exploration is too slow»[^degenne-bai]. Проект измеряет обе стороны (regret и долю выборов лучшей руки), и это правильнее, чем выбрать одну метрику.
- Нестационарность лечится стандартными расширениями: «we propose two algorithms, discounted TS and sliding-window TS, designed for sub-Gaussian reward distributions»[^qi-2025].
- Против адаптирующегося соперника стохастическая рамка рушится, и используется адверсариальная: «the expected regret of Exp3 on an adversarial problem is of the same size as the worst-case expected regret on stochastic bandit problems»[^banditalgs-exp3]; в контекстной линейной версии известна граница Õ(√KdT)[^neu-2020].

### Key Evidence
| Данные | Значение/описание | Время | Дословная выдержка | Самооценка достоверности | Источник |
|---|---|---|---|---|---|
| UCB1 | Логарифмический regret без знания средних и дисперсий | 2002 | "we show that an index-based policy called UCB1-NORMAL, see figure 4, achieves logarithmic regret uniformly over n without knowing means and variances of" | высокая | [^auer-2002] |
| Нижняя граница | Асимптотическая нижняя граница для любой uniformly good стратегии | — | "The Lai–Robbins lower bound gives an asymptotic lower bound on the regret that any uniformly good algorithm must incur in the stochastic multi-armed bandit" | высокая | [^lai-robbins] |
| Thompson Sampling | Байесовский алгоритм минимизации regret с 1933 года; оптимален асимптотически в Бернулли | 2012+ | "Thompson Sampling, and Bayes UCB, which are all able to achieve regret optimality asymptotically (in the Bernoulli reward setting)" | высокая | [^harvard-zhao] |
| ε-greedy | При фиксированном ε regret линейный | 2016 | "I am reading about ϵ-greedy algorithm in Multi-Armed Bandit (or K armed bandit) problem" (обсуждение линейного regret) | средняя | [^linear-regret-se] |
| Правило выбора ε-greedy | Вероятность ε на случайную руку, (1 − ε) на лучшую | — | "This bandit selects the best arm … with probability ( 1 − ε ) and draws a random arm with probability ε" | высокая | [^river-epsgreedy] |
| Regret vs BAI | Оптимум по regret неоптимален для идентификации лучшей руки | 2019 | "an algorithm that is optimal for regret minimization is sub-optimal for best arm identification because its exploration is too slow" | высокая | [^degenne-bai] |
| Нестационарность | discounted TS и sliding-window TS для субгауссовых наградах | 2025 | "we propose two algorithms, discounted TS and sliding-window TS, designed for sub-Gaussian reward distributions" | средняя | [^qi-2025] |
| Адверсариальный случай | EXP3 сопоставим по порядку с worst-case стохастическим regret | 2016 | "the expected regret of Exp3 on an adversarial problem is of the same size as the worst-case expected regret on stochastic bandit problems" | высокая | [^banditalgs-exp3] |
| Контекстно-линейный адверсариальный | Õ(√KdT) и совпадение с известной нижней границей | 2020 | "Our first algorithm, RealLinExp3, is shown to achieve a regret guarantee of Ọ(√KdT) over T rounds, which matches the best known lower bound for this problem." | средняя | [^neu-2020] |

[^auer-2002]: Auer, P. et al. Finite-time Analysis of the Multiarmed Bandit Problem. 2002. https://homes.di.unimi.it/
[^lai-robbins]: Lai–Robbins lower bound. Wikipedia. https://en.wikipedia.org/
[^agrawal-ts]: Agrawal, S. & Goyal, N. Further Optimal Regret Bounds for Thompson Sampling. https://proceedings.mlr.press/
[^harvard-zhao]: Zhao, K. H. Regret-Based Algorithms for Multi-Armed Bandits. 2020. https://dash.harvard.edu/
[^linear-regret-se]: Linear Regret for epsilon-greedy algorithm in Multi-Armed Bandit. stats.stackexchange.com. 2016-01-11. https://stats.stackexchange.com/
[^river-epsgreedy]: EpsilonGreedyRegressor. riverml.xyz. https://riverml.xyz/
[^degenne-bai]: Degenne, R. et al. Bridging the gap between regret minimization and best arm identification. https://proceedings.mlr.press/v89/degenne19a/degenne19a.pdf
[^qi-2025]: Qi, H. et al. Thompson Sampling for Non-Stationary Bandit Problems. 2025. https://www.mdpi.com/
[^banditalgs-exp3]: Adversarial bandits — Bandit Algorithms. 2016-10-01. https://banditalgs.com/
[^neu-2020]: Neu, G. & Olkhovskaya, J. Efficient and robust algorithms for adversarial linear contextual bandits. 2020. https://proceedings.mlr.press/

### Tensions & Counter-arguments
- **Порядок стратегий в проекте теоретически ожидаем, а не удивителен.** Uniform (линейный по построению, pseudo-regret ≈ 114 982) ≫ ε-greedy (фиксированное ε = 0.1 → остаточный линейный член, 11 533) > UCB1 (логарифмический, 1 013) > Thompson (тоже логарифмический, 256)[^auer-2002][^linear-regret-se][^agrawal-ts]. Симуляция воспроизвела теорию — это её сильная сторона и одновременно объяснение, почему результат не нов.
- **Разрыв ε-greedy объясняется ровно ε ≈ 0.1.** У ε-greedy доля выборов лучшей руки 0.916 ≈ 1 − ε — то есть он перестаёт улучшаться по построению[^river-epsgreedy]. Остаточный regret ~11.5 тыс. — это цена вечного исследования.
- **Pseudo vs realized regret — не взаимозаменяемы.** Pseudo-regret детерминирован относительно выбранных рук, realized regret — шумная сумма по исходам. У Thompson 256 против 622: это не противоречие, а разная дисперсия величин. Сравнивать стратегии по realized regret без интервалов методологически некорректно.
- **Метрика «oracle-рука» — не единственная разумная цель.** Для задачи «узнать, какая подача лучшая» нужна идентификация лучшей руки (BAI), где оптимальный алгоритм другой[^degenne-bai]. Проектская постановка — regret-минимизация, и её нельзя автоматически перепроецировать на вопрос «какую подачу выбрать в следующем матче».
- **Стационарность — главное невыполнимое допущение.** Проект предполагает неизменные μ на 10⁶ розыгрышей. Реальность нестационарна, и для неё есть готовые инструменты (discounted/sliding-window TS)[^qi-2025], а для адаптирующегося соперника — адверсариальная рамка (EXP3)[^banditalgs-exp3][^neu-2020].

---

## Dimension 04: Спортивная стратегия как игра — равновесия и адаптация

### Current State
- Каноническая работа, с которой началось эмпирическое тестирование минимакса на спортивных данных, — Walker & Wooders: «In a given point game, if the players are playing according to the equilibrium, which is in mixed strategies, then each player's expected payoff from playing…»[^walker-wooders]. Работа цитируется более 560 раз.
- Ключевое предсказание равновесия формулируется как **равенство** выигрышей по всем используемым опциям: «the probability of winning in state (x, m) should be equal for all serve directions chosen with positive probability in state (x, m…»[^jpe-disequilibrium].
- Линия продолжается и сейчас: «Minimax Under Pressure: The Case of Tennis» (2025, цитируется 2 раза) с явной оговоркой о приоритете: «Walker & Wooders (2001) was the first paper testing minimax against sports data, focus on optimal mixing in the one-shot game»[^uclawsf-depoorter]; в 2026 году выходит диссертация, проверяющая, следуют ли профессионалы смешанному минимаксу в решениях о подаче[^emory-kim].
- Равновесие — это свойство **пары** игроков, а не одного. В постановке проекта противник не игрок, а генератор равномерного шума.

### Key Evidence
| Данные | Значение/описание | Время | Дословная выдержка | Самооценка достоверности | Источник |
|---|---|---|---|---|---|
| Равновесие в смешанных стратегиях | Ожидаемый выигрыш при равновесии | 2001 | "In a given point game, if the players are playing according to the equilibrium, which is in mixed strategies, then each player's expected payoff from playing" | высокая | [^walker-wooders] |
| Условие равновесия | Выигрыш выравнивается по всем используемым направлениям подачи | — | "the probability of winning in state (x, m) should be equal for all serve directions chosen with positive probability in state (x, m" | высокая | [^jpe-disequilibrium] |
| Приоритет в литературе | Walker & Wooders — первая работа, тестировавшая минимакс на спортивных данных | 2025 | "Walker & Wooders (2001) was the first paper testing minimax against sports data, focus on optimal mixing in the one-shot game" | средняя | [^uclawsf-depoorter] |
| Актуальность | Диссертация проверяет динамический минимакс в решениях о подаче | 2026 | "This thesis examines whether professional tennis players follow mixed-strategy minimax behavior in their serve decisions and how the two-stage" | средняя | [^emory-kim] |

[^walker-wooders]: Walker, M. & Wooders, J. Minimax Play at Wimbledon. 2001. https://www.johnwooders.com/
[^jpe-disequilibrium]: Disequilibrium Play in Tennis. Journal of Political Economy. https://www.journals.uchicago.edu/
[^uclawsf-depoorter]: Depoorter, B. Minimax Under Pressure: The Case of Tennis. 2025. https://repository.uclawsf.edu/
[^emory-kim]: Kim, M. Dynamic Minimax Behavior in Professional Tennis Serves. Emory ETD. 2026. https://etd.library.emory.edu/

### Tensions & Counter-arguments
- **Два разных эталона.** Проект сравнивает стратегии с `oracle` = лучшая фиксированная рука (μ* = 0.5292). Теория игр сравнивает игру с равновесием, где выигрыш **выравнивается** по используемым опциям[^walker-wooders][^jpe-disequilibrium]. Это не одно и то же, и «недостижение оракула» в равновесной логике не является ошибкой.
- **Результат проекта внутренне непротиворечив именно как bandit-задача.** Все 4 стратегии сходятся к руке №5 — это подтверждает, что при стационарной матрице одна рука действительно лучшая[^auer-2002]. Но спортивная ценность вывода ограничена: в реальности соперник меняет поведение, и минимакс-логика предсказывает вариативность, а не концентрацию.
- **Адаптирующийся соперник ломает regret-гарантии.** Как только принимающий перестаёт быть генератором равномерного шума, корректная рамка — адверсариальная[^banditalgs-exp3], а не стохастическая, и O(log T) перестаёт быть ориентиром.
- **Не найдено прямых подтверждений для настольного тенниса.** Все найденные работы по минимаксу — теннисные. Перенос на настольный теннис логичен (та же структура «подающий против принимающего»), но помечается как перенос, а не как факт.
