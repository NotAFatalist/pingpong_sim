# Dimension 01: Подачи — таксономия, правила, эффективность

## Current State
- Правила ITTF жёстко задают матчевую структуру, которой в модели проекта нет: партия идёт до 11 очков, подача чередуется **каждые два очка**, а при 10-10 — после каждого очка: «A table tennis game is scored to 11 points under ITTF rules (ITTF Law 2.11.1). Service alternates every 2 points. At deuce (10-10), service…»[^ittf-scoring]. Дублируется независимыми изложениями: «ALTERNATE SERVES EVERY TWO POINTS»[^pongfit-rules], «When the score reaches 10-10, players alternate serves after every point»[^stigaus-rules].
- Технические требования к подаче: подбрасывание мяча строго вверх, открытая ладонь, подача может упасть в любую точку стола в одиночном разряде[^pongfit-rules].
- Очко на подаче в реальном настольном теннисе далеко не всегда решается подачей: «Percentage of point won directly with serve was 11.6 %, points won with 3rd stroke – 22.4% and points won with 5th stroke after serve (10.9%)»[^djokic-serve-analysis]. То есть прямая победа подачей — примерно каждое девятое очко, а основной вклад идёт через третий мяч.
- Преимущество подающего убывает по мере удлинения розыгрыша: «As the number of shots increases, the advantage conferred by the serve to the server diminishes, while the success rate of the player's FOS…»[^liu-2025].
- Ошибки на подаче редки, но существуют как отдельный класс исходов: «serve errors were noted in 1.5% of all analyzed…»[^djokic-serve-analysis].
- Практика строится на вариативности, а не на одной лучшей подаче: тренерский разбор называет «a whopping 60 service variations»[^ttcoach-variations]; обсуждение силы профи — «backspin / no-spin variation is as good a serve to get you into a rally with an edge»[^ttd-spin].

### Key Evidence
| Данные | Значение/описание | Время | Дословная выдержка | Самооценка достоверности | Источник |
|---|---|---|---|---|---|
| Структура партии | Партия до 11, подача чередуется каждые 2 очка, при 10-10 — каждое очко | 2026-03-14 | "A table tennis game is scored to 11 points under ITTF rules (ITTF Law 2.11.1). Service alternates every 2 points. At deuce (10-10), service" | средняя | [^ittf-scoring] |
| Победа напрямую подачей | 11.6 % очков | 2020 | "Percentage of point won directly with serve was 11.6 %, points won with 3rd stroke – 22.4% and points won with 5th stroke after serve (10.9%)" | средняя (академическая работа, но единственный найденный источник с такой разбивкой) | [^djokic-serve-analysis] |
| Третий мяч | 22.4 % очков выиграно третьим ударом; 25.0 % очков проиграно после третьего удара | 2020 | "Lost points after serve mostly were after 3 rd stroke (25.0%) and after 5 th stroke (22.4%) and serve errors were noted in 1.5% of all analyzed" | средняя | [^djokic-serve-analysis] |
| Ошибки подачи | 1.5 % всех разобранных розыгрышей | 2020 | "serve errors were noted in 1.5% of all analyzed" | средняя | [^djokic-serve-analysis] |
| Затухание преимущества | Преимущество подающего падает с ростом числа ударов | 2025 | "As the number of shots increases, the advantage conferred by the serve to the server diminishes, while the success rate of the player's FOS" | средняя | [^liu-2025] |
| Доля очков на своей подаче | 48.95 % | — | "Percentage of Points won on serve, 48.95%" | низкая (любительский разбор матчей) | [^pingskills-serve-adv] |
| Вариативность подач | ~60 вариаций из комбинаций | 2021-10-11 | "a whopping 60 service variations" | низкая (тренерский блог) | [^ttcoach-variations] |

[^ittf-scoring]: Table Tennis Rules: The Complete Official Guide — Topspin11. 2026-03-14. https://topspin11.com/
[^pongfit-rules]: Official Rules of Table Tennis. pongfit.org. https://www.pongfit.org/
[^stigaus-rules]: Understanding Olympic Table Tennis Rules. stigaus.com. https://www.stigaus.com/
[^djokic-serve-analysis]: Djokić, Z. et al. Serve analyses of elite European table tennis matches. 2020. https://www.researchgate.net/
[^liu-2025]: Liu, R. et al. Performance assessment in elite table tennis matches using… Springer. 2025. https://link.springer.com/
[^pingskills-serve-adv]: Does the server have an advantage. pingskills.com. https://www.pingskills.com/
[^ttcoach-variations]: How many different serves should you use? tabletenniscoach.me.uk. 2021-10-11. https://www.tabletenniscoach.me.uk/
[^ttd-spin]: The types of spin the pros put on serves? tabletennisdaily.com. 2018-02-02. https://www.tabletennisdaily.com/

### Tensions & Counter-arguments
- **«Одна лучшая подача» против вариативности.** Модель проекта ищет одну руку с максимальным μ. Практика и тренерские источники описывают десятки вариаций и необходимость постоянно их менять[^ttcoach-variations][^ttd-spin]. Если соперник обучается, статическая матрица недооценивает ценность вариативности.
- **Очко не решается подачей.** Лишь 11.6 % очков выигрывается напрямую подачей, а 22.4 % — третьим ударом[^djokic-serve-analysis]. Модель проекта сводит розыгрыш к одной бернуллиевской монетке сразу после подачи — это сжимает многоударовую структуру в один исход.
- **Преимущество подающего непостоянно.** Затухание с ростом длины розыгрыша[^liu-2025] означает, что «истинная» сила подачи зависит от стиля соперника и длины розыгрыша, то есть не является константой μ.
- **Порядок величины μ* = 0.529 у проекта не абсурден.** Любительские данные дают ~49 % очков на своей подаче[^pingskills-serve-adv], а перенос из тенниса — 69–75 % на первой подаче и ~55 % на второй[^prieto-2023]. Значит, калибровка «в районе 0.5» правдоподобна (заметим: в теннисе преимущество подающего гораздо сильнее, чем в настольном теннисе).
- **Ротация подачи ломает постановку.** Реальная задача — не «выбрать подачу на каждый розыгрыш», а «выбрать 2 подачи подряд, потом отдать сопернику», внутри партии до 11[^ittf-scoring]. Проект симулирует изолированные розыгрыши без счёта и без чередования.
- **Ошибка подачи отсутствует в модели.** Реальные 1.5 % ошибок[^djokic-serve-analysis] — отдельный исход, которого в модели нет вовсе.

---

## Dimension 02: Принимающий — антиципация, время реакции, P(приём)

### Current State
- Приём подачи — не пассивная реакция, а решение, опирающееся на раннюю информацию: отдельное исследование связи реактивной ловкости и качества удара у игроков в настольный теннис существует и измеряет именно эту связь[^pmc-tian].
- Приём технически активен: разбор правил атаки в тактике настольного тенниса приводит конкретную эффективность приёма — «the scoring rate is approximately 60% when the backhand flip to AIEL is used, and its usage rate is very high»[^pmc-attack-rules]. То есть разные технические решения приёма имеют сильно разную результативность.
- Перенос из тенниса (помечен как перенос): возврат подачи изучается через доступность визуальной информации — анализ временных характеристик приёма при урезании видимого сигнала[^sportjournal-return]; время реакции названо недооценённым фактором, влияющим на приём подачи[^sports2science-rt].
- Данных о том, что принимающий обучается по ходу матча настольного тенниса, в найденном не обнаружено — это честный пробел, а не подтверждение стационарности.

### Key Evidence
| Данные | Значение/описание | Время | Дословная выдержка | Самооценка достоверности | Источник |
|---|---|---|---|---|---|
| Результативность технического приёма | ~60 % при backhand flip | 2022-01-08 | "the scoring rate is approximately 60% when the backhand flip to AIEL is used, and its usage rate is very high" | средняя | [^pmc-attack-rules] |
| Реакция как фактор | Реактивная ловкость коррелирует с качеством удара | 2025 | "This study aims to test the reaction agility and stroke effect of table tennis players, explore the correlation between the reaction agility and stroke" | средняя | [^pmc-tian] |
| Роль визуальной информации (перенос из тенниса) | Время приёма зависит от доступной визуальной информации | — | "This study analyzed the temporal characteristics of returning a tennis serve by manipulating the amount of visual information available to the" | средняя (перенос из тенниса) | [^sportjournal-return] |
| Время реакции (перенос из тенниса) | Названо недооценённым фактором приёма | 2026-06-15 | "Reaction time is one of the most underrated performance factors in tennis. It influences serve returns, rally performance, defensive play, shot" | низкая (перенос из тенниса, популярный источник) | [^sports2science-rt] |
| Обучение принимающего внутри матча | Не найдено | — | — | пробел | — |

[^pmc-attack-rules]: Explanation and verification of the rules of attack in table tennis tactics. PMC8742926. 2022-01-08. https://pmc.ncbi.nlm.nih.gov/articles/PMC8742926
[^pmc-tian]: Tian, J. et al. The correlation between table tennis players' reaction agility and stroke effect. PMC. 2025. https://pmc.ncbi.nlm.nih.gov/
[^sportjournal-return]: Carboch, J. et al. The Kinematics of the Return of Serve in Tennis. thesportjournal.org. https://thesportjournal.org/
[^sports2science-rt]: Reaction Time in Tennis: The Hidden Skill That Wins More. sports2science.com. 2026-06-15. https://www.sports2science.com/

### Tensions & Counter-arguments
- **I.i.d.-допущение не подтверждено.** Модель проекта разыгрывает «профиль приёма» равномерно и независимо на каждом розыгрыше. Ни один найденный источник такой модели не обосновывает: приём описывается как результат антиципации, времени реакции и выбора техники[^pmc-tian][^pmc-attack-rules], то есть зависит от предыдущего опыта и от поданной подачи.
- **Дискретных «профилей» в литературе нет.** Найденные работы говорят о непрерывных величинах (время реакции, качество удара), а не о 6 дискретных состояниях. Замена непрерывного пространства на 6 равновероятных классов — удобное, но не подтверждённое упрощение.
- **Равномерность профиля сомнительна.** Если бы принимающий выбирал профиль равномерно и независимо, у него не было бы никакой адаптации; но приём — это активное решение с результативностью до ~60 % на конкретной технике[^pmc-attack-rules].
- **Матрица как «физика» отсутствует.** Реальная зависимость «тип подачи → успешность приёма» должна быть структурной (одни комбинации легче читаются, другие труднее из-за маскировки вращения), а в проекте 36 значений независимы.
- **Пробел, требующий честной пометки:** подтверждения или опровержения обучаемости принимающего внутри матча в настольном теннисе я не нашёл. Это остаётся непроверенным допущением, а не установленным фактом.

---

### Наблюдения по коду проекта (не внешний источник)
- `simulate_rally` в `src/simulator.py` разыгрывает профиль приёма как `rng.randrange(matrix.shape[1])` — равномерно и без памяти; ни один внешний источник такой модели не даёт.
- `visualize_rally.py` называет 6 подач (`SERVE_NAMES`), но в `src/` подачи остаются `serve_1..serve_6` — связь между спортивной таксономией и строками матрицы нигде не зафиксирована.
- В модели отсутствуют три класса исходов, которые реально есть в спорте: ошибка подачи (~1.5 %)[^djokic-serve-analysis], «лет» при касании сетки и проигрыш очка после третьего мяча (25.0 %)[^djokic-serve-analysis].
