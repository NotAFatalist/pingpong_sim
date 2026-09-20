# Landscape map — serve selection в настольном теннисе как bandit-задача

Собрано: 2026-09-20 21:18 (+03:00). Источник входа: проект `pingpong_simulation` (см. `file_analysis.md`).
Режим: файлы как главный источник + внешний поиск только на закрытие gap (G1–G8).

## Одна фраза

У нас есть воспроизводимая Monte-Carlo модель выбора подачи как 6-armed Bernoulli bandit (Uniform / ε-greedy / UCB1 / Thompson, 1e6 розыгрышей, oracle μ\* = 0.5292) и отдельная одноразовая анимация розыгрыша; пользователь хочет глубокое исследование темы и **способ вплести анимацию в само исследование**, а не оставить её декоративным приложением.

## Ключевые факты (с внешними опорами)

- Классическая триада даёт O(log T) regret при своих условиях: «Classical algorithms like epsilon-greedy, UCB1, and Thompson Sampling achieve O(log T) regret under appropriate conditions»[^mcpanalytics]. Это теоретическая рамка для чисел проекта (Thompson 256 ≪ UCB1 1013 ≪ ε-greedy 11 533 ≪ uniform 114 982).
- Спортивная стратегия подачи описывается смешанным равновесием, а не детерминированным оптимумом: «In a given point game, if the players are playing according to the equilibrium, which is in mixed strategies, then each player's expected payoff from playing…»[^walker-wooders]. Это прямо противоречит постановке «oracle = одна лучшая подача», заложенной в проекте.
- Равновесная логика формулируется как равенство выигрыша по всем используемым направлениям: «the probability of winning in state (x, m) should be equal for all serve directions chosen with positive probability»[^jpe-disequilibrium].
- Тема жива в 2025–2026: «Minimax Under Pressure: The Case of Tennis»[^uclawsf-depoorter] и диссертация «Dynamic Minimax Behavior in Professional Tennis Serves» (2026)[^emory-kim] — обе опираются на Уокера–Вудерса как на первую работу, проверявшую минимакс на спортивных данных.
- Практика подачи в настольном теннисе строится на **вариативности**, а не на одном «лучшем» типе: один тренерский источник описывает «a whopping 60 service variations» из комбинаций типа и размещения[^ttpd-60variations]; обсуждение силы профи — «backspin / no-spin variation is as good a serve…»[^ttd-spin]; forehand-сторона даёт «greater disguise for spin variation»[^topspin11].
- Антиципация/реакция — отдельный измеряемый фактор качества приёма: корреляции реакции и качества удара у игроков в настольный теннис[^pmc-tian].
- Инструментарий анимации: FuncAnimation — штатный механизм «create an animation by passing a function that iteratively modifies the data of a plot»[^mpl-anim]; сохранение в GIF/MP4 требует Pillow/ffmpeg[^pythoncharts-anim][^holypython-anim]. В нашем окружении ffmpeg отсутствует → GIF-путь.

## Игроки и источники

- **Теория бандитов**: учебные конспекты (gibberblot), обзоры сравнений UCB/TS/ε-greedy[^mcpanalytics], прикладные сравнения[^bright-umami], MathWorks-разбор ε-greedy для индустрии.
- **Спортивная теория игр**: Walker & Wooders (2001)[^walker-wooders], JPE «Disequilibrium Play in Tennis»[^jpe-disequilibrium], Emory ETD (2026)[^emory-kim], UCLA SF (2025)[^uclawsf-depoorter].
- **Домен настольного тенниса**: тренерские/игровые сообщества (tabletennisdaily, tabletenniscoach.me.uk, expertTableTennis), PMC-исследование реакции[^pmc-tian].
- **Визуализация**: документация Matplotlib[^mpl-anim], практические гайды по GIF/MP4[^pythoncharts-anim][^holypython-anim].

## Тренды и сигналы

- Спортивная аналитика уходит от «одного оптимального действия» к **равновесной вариативности** и к оценке эксплуатируемости (2025–2026 публикации)[^uclawsf-depoorter][^emory-kim].
- Бандиты в прикладных задачах всё чаще берут **контекст** (contextual bandits), а не однородную руку — это прямая подсказка для развития модели проекта (подача зависит от счёта, соперника, стороны стола).
- Визуализация обучения (не результата) стала стандартом объяснения bandit-алгоритмов; анимация результата без анимации обучения не показывает главного механизма.

## Противоречия и расхождения

- **Шум в оценке «кто лучше»**: Thompson имеет pseudo-regret 256 при realized 622, а UCB1 — pseudo 1013 при realized 946. Порядок по двум метрикам **не совпадает**, при этом TS лучше по обеим. Какой метрикой меряется «победа стратегии» — вопрос определения, а не факта (ср. теоретическую рамку O(log T)[^mcpanalytics]).
- **Oracle vs равновесие**: проект измеряет regret относительно лучшей фиксированной руки (μ\* = 0.5292), тогда как спортивная литература предсказывает смешанное равновесие, где выигрыш по используемым опциям **выравнивается**[^walker-wooders][^jpe-disequilibrium]. Это разные эталоны; выбор эталона меняет все выводы.
- **Реализм матрицы**: проект генерирует 36 независимых равномерных чисел, а спортивная практика описывает подачу как комбинацию «тип × размещение» с вариативностью в десятки вариантов[^ttpd-60variations] — то есть пространство действий устроено структурно, а не i.i.d.

## Области для углублённого разбора

- Спортивная таксономия и статистика подачи (нужны числовые данные, а не только тренерские советы).
- Модель принимающего: правомерность i.i.d.-профиля, роль третьего мяча, обратная адаптация.
- Формальная теория: где project-метрики совпадают с regret-границами, а где нет.
- Матчевый контекст (ротация подачи через 2 очка, партия до 11) — проект его игнорирует.
- Пайплайн анимации без ffmpeg и способы анимировать обучение, а не только розыгрыш.

## Sources

[^mcpanalytics]: Contextual Bandits: UCB vs Thompson Sampling in Prod. mcpanalytics.ai. 2026-02-13. https://mcpanalytics.ai/
[^walker-wooders]: Walker, M. & Wooders, J. Minimax Play at Wimbledon. 2001. https://www.johnwooders.com/
[^jpe-disequilibrium]: Disequilibrium Play in Tennis. Journal of Political Economy. https://www.journals.uchicago.edu/
[^uclawsf-depoorter]: Depoorter, B. Minimax Under Pressure: The Case of Tennis. 2025. https://repository.uclawsf.edu/
[^emory-kim]: Kim, M. Dynamic Minimax Behavior in Professional Tennis Serves. Emory ETD. 2026. https://etd.library.emory.edu/
[^ttpd-60variations]: How many different serves should you use? tabletenniscoach.me.uk. 2021-10-11. https://www.tabletenniscoach.me.uk/
[^ttd-spin]: The types of spin the pros put on serves? tabletennisdaily.com. 2018-02-02. https://www.tabletennisdaily.com/
[^topspin11]: How to Serve in Table Tennis: Every Serve Type Explained. topspin11.com. 2026-03-14. https://topspin11.com/
[^pmc-tian]: Tian, J. et al. The correlation between table tennis players' reaction agility and stroke effect. PMC. 2025. https://pmc.ncbi.nlm.nih.gov/
[^mpl-anim]: Animations using Matplotlib. matplotlib.org. https://matplotlib.org/
[^pythoncharts-anim]: How to Animate Charts and Save as GIF/MP4 in Matplotlib. pythoncharts.com. 2026-08-16. https://www.pythoncharts.com/
[^holypython-anim]: How to save Matplotlib Animations: The Ultimate Guide. holypython.com. https://holypython.com/
[^bright-umami]: Umami, I. Comparing Epsilon Greedy and Thompson Sampling. bright-journal.org. 2021. http://bright-journal.org/
[^gibberblot]: Multi-armed bandits — Mastering Reinforcement Learning. gibberblot.github.io. https://gibberblot.github.io/

## Exit-check (工序 1)

1. **Что у меня есть / что спрашивают / что отдаю**: у меня проект-симуляция + его артефакты; пользователь просит глубокое исследование темы и способ вплести анимацию; отдаю набор измерений (6+),互证, инсайты и план интеграции анимации.
2. **Ключевые факты** — выше, каждый с `[^id]`.
3. **Subject identity**: тема опирается на устоявшиеся первоисточники (Walker & Wooders 2001 как канон, документация Matplotlib, учебники по бандитам) — under-attested проблем нет; доменный слой (эффективность конкретных подач) подтверждён преимущественно тренерскими, а не академическими источниками — помечено как слабое звено для углублённого разбора.
