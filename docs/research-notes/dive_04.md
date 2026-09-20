# Измерение 06–07: анимация — инструменты, пайплайны и вплетение в исследование

> Тема: чем и как рисовать анимацию в Python-стеке проекта `pingpong_simulation`
> (matplotlib 3.11.2 / numpy 2.5.3 / pydap 3.0.6, Python 3.13.12, backend Agg, ffmpeg отсутствует),
> и как связать анимацию со статистическим исследованием 4 bandit-стратегий.

## Dimension 06: Инструменты анимации — писатели, форматы, стоимость рендера

### Current State

- `FuncAnimation` управляется параметрами `fig, func, frames, init_func, fargs, save_count, cache_frame_data, interval, repeat_delay, repeat, blit`; `func` вызывается на каждом кадре, первый аргумент — очередное значение из `frames`, `interval` задаёт паузу между кадрами в миллисекундах[^mpl-funcanimation].
- `frames` может быть целым числом, итератором, генератором или `None`; при `frames=None`/итераторе число кадров для сохранения определяется `save_count` (Matplotlib ≤3.10: по умолчанию 100; в новых версиях `save_count` deprecated в пользу длины `frames`)[^mpl-funcanimation][^mpl-gh-5399].
- `blit=True` — техника перерисовки только изменяемых артистов, для неё `func` обязана вернуть кортеж артистов; без возврата/blit-совместимости картинка «застревает»[^scipython-blit][^geeksforgeeks-funcanimation].
- Писатели (MovieWriter): `FFMpegWriter` (pipe на внешний `ffmpeg`, потоковая запись в один проход), `FFMpegFileWriter`, `PillowWriter` (GIF через Pillow), `ImageMagickWriter`/`ImageMagickFileWriter` (pipe в ImageMagick, GIF), `HTMLWriter` (JS-плеер + base64-кадры), а также базовый `MovieWriter` и `AbstractMovieWriter`[^mpl-writers][^mpl-ffmpegwriter][^mpl-imagemagickwriter][^mpl-pillowwriter].
- `manim.writers.list()` возвращает только те писатели, чьи **внешние бинарники найдены в PATH**; при отсутствии `ffmpeg` в списке не будет `"ffmpeg"`, и код уходит в `PillowWriter`[^mpl-writers].
- Быстрый обход отсутствия системного ffmpeg — пакет `imageio-ffmpeg`, чьи platform-specific wheels **содержат бинарник ffmpeg** («the platform-specific wheels contain the binary executable of ffmpeg, which makes this package around 60 MiB in size»)[^imageio-ffmpeg]; matplotlib при этом сам его не подхватывает — нужен ручной `FFMpegWriter(fps=..., ...)`/`codec` или сигнатура пути к бинарнику[^imageio-ffmpeg-github].
- GIF-формат зажат 8-битной палитрой: «up to 8 bits per pixel, allowing a single image to reference its own palette of up to 256 different colors»[^gif-wiki]; «The GIF format supports a maximum of 256 colours per frame. That is an 8-bit indexed colour palette»[^svgator-gif] — отсюда бандинг градиентов и рост размера при дизеринге[^svgator-gif].
- `matplotlib.use("Agg")` — headless-бэкенд (рендер в буфер, без GUI/дисплея); единственный безопасный вариант на CI/без окон, даёт детерминированный растр[^mpl-agg].
- Ориентир по «стоимости»: разумный видео-аниматор на mp4 — обычно секунды-десятки секунд на десятки-сотни кадров при малом радиусе сложности; GIF через Pillow дешевле по зависимостям, но дороже по размеру/качеству[^hd-holypython][^coderslegacy].

[^mpl-funcanimation]: Matplotlib. «matplotlib.animation.FuncAnimation». https://matplotlib.org/stable/api/_as_gen/matplotlib.animation.FuncAnimation.html
[^mpl-writers]: Matplotlib. «matplotlib.animation — Animation» (MovieWriter / writers registry). https://matplotlib.org/stable/api/animation_api.html
[^mpl-ffmpegwriter]: Matplotlib. «matplotlib.animation.FFMpegWriter». https://matplotlib.org/stable/api/_as_gen/matplotlib.animation.FFMpegWriter.html
[^mpl-imagemagickwriter]: Matplotlib. «matplotlib.animation.ImageMagickWriter». https://matplotlib.org/stable/api/_as_gen/matplotlib.animation.ImageMagickWriter.html
[^mpl-pillowwriter]: Matplotlib. «matplotlib.animation.PillowWriter». https://matplotlib.org/stable/api/_as_gen/matplotlib.animation.PillowWriter.html
[^mpl-gh-5399]: GitHub (matplotlib). 2015-11-04. «FuncAnimation w/o init_func breaks when saving #5399». https://github.com/matplotlib/matplotlib/issues/5399
[^scipython-blit]: scipython. «E7.29: Animating a decaying sine curve 2: blitting». https://scipython.com/blog/animating-a-decaying-sine-curve-2-blitting/
[^geeksforgeeks-funcanimation]: GeeksforGeeks. 2025-07-12. «Matplotlib.animation.FuncAnimation class in Python». https://www.geeksforgeeks.org/matplotlib-animation-funcanimation-class-in-python/
[^imageio-ffmpeg]: PyPI. «imageio-ffmpeg». https://pypi.org/project/imageio-ffmpeg/
[^imageio-ffmpeg-github]: GitHub (imageio). «ImageIO-FFMPEG». https://github.com/imageio/imageio-ffmpeg
[^gif-wiki]: Wikipedia. «GIF». https://en.wikipedia.org/wiki/GIF
[^svgator-gif]: SVGator. 2026-03-12. «Animated GIF Best Practices for GIF Optimization». https://www.svgator.com/blog/animated-gif-best-practices/
[^mpl-agg]: Matplotlib. «Backends» (Agg). https://matplotlib.org/stable/users/explain/figure/backends.html
[^hd-holypython]: Holypython. «How to save Matplotlib Animations: The Ultimate Guide». https://holypython.com/how-to-save-matplotlib-animations-the-ultimate-guide/
[^coderslegacy]: CodersLegacy. «How to save Animations in Matplotlib». https://coderslegacy.com/python/save-matplotlib-animations/

### Key Evidence

| Данные | Значение/описание | Время | Дословная выдержка | Самооценка достоверности | Источник |
|---|---|---|---|---|---|
| `FFMpegWriter` — pipe-based | Кадры стримятся в `ffmpeg` через pipe, запись в один проход | 2026 (актуальная док) | "Frames are streamed directly to ffmpeg via a pipe and written in a single pass." | высокая | [^mpl-ffmpegwriter] |
| `ImageMagickWriter` | Pipe-based анимированный GIF-писатель | 2026 | "Pipe-based animated gif writer. Frames are streamed directly to ImageMagick via a pipe and written in a single pass." | высокая | [^mpl-imagemagickwriter] |
| `writers.list()` и PATH | Доступность писателя = найден внешний бинарник | 2026 | "(list of writers available on this machine)"— реестр зависит от наличия бинарников | средняя | [^mpl-writers] |
| dependency Pillow | Pillow — уже дефолтная зависимость Matplotlib → GIF доступен без доп. установок | 2025-02-03 | "Pillow, already a default dependency of Matplotlib" | высокая | [^mpl-gh-deprecate] |
| `imageio-ffmpeg` бандлит ffmpeg | Колесо содержит бинарник → mp4 без системного ffmpeg | 2026 | "the platform-specific wheels contain the binary executable of ffmpeg, which makes this package around 60 MiB in size" | высокая | [^imageio-ffmpeg] |
| GIF = 8 бит/пиксель | Не более 256 цветов на кадр | 2010-10/2026 | "up to 8 bits per pixel, allowing a single image to reference its own palette of up to 256 different colors" | высокая | [^gif-wiki] |
| GIF-палитра и дизеринг | 256 цветов → бандинг, рост размера | 2026-03-12 | "The GIF format supports a maximum of 256 colours per frame. That is an 8-bit indexed colour palette" | высокая | [^svgator-gif] |
| `frames`/`interval`/`blit` | `FuncAnimation(fig, animate, frames=500, interval=20, blit=True)` | 2025-07-12 | "FuncAnimation (fig, animate, init_func = init, frames = 500, interval = 20, blit = True)" | средняя | [^geeksforgeeks-funcanimation] |
| blit-техника | blit перерисовывает только изменяемое → скорость | 2026 | "repeats the animation of the previous example, but using the blitting technique" | средняя | [^scipython-blit] |
| mp4 требует ffmpeg | Классическое предупреждение туториалов | 2012-08-18 | "save the animation as an mp4. This requires ffmpeg" | высокая | [^jakevdp-anim] |
| без ffmpeg → GIF | Fallback на GIF без системного ffmpeg | 2026 | "you can save your animation to a GIF successfully without ffmpeg" | средняя | [^coderslegacy] |
| async-плеер | `HTMLWriter` даёт интерактив в браузере | 2026 | "animation.HTMLWriter" (класс в публичном API) | средняя | [^mpl-writers] |

[^mpl-gh-deprecate]: GitHub (matplotlib). 2025-02-03. «Deprecate ImageMagickWriter in favor of pillow & ffmpeg?». https://github.com/matplotlib/matplotlib/issues/29210
[^jakevdp-anim]: Jake VanderPlas. 2012-08-18. «Matplotlib Animation Tutorial». https://jakevdp.github.io/blog/2012/08/18/matplotlib-animation-tutorial/

### Tensions & Counter-arguments

- **Стоимость зависимостей против переносимости**: `imageio-ffmpeg` закрывает отсутствие системного ffmpeg, но тянет ~60 MiB на колесо и добавляет бинарник в доверенную цепочку сборки/поставки[^imageio-ffmpeg]; для окружения, где matplotlib уже есть с Pillow, GIF — «нулевая» по установке альтернатива[^mpl-gh-deprecate].
- **Качество vs доступность**: mp4 (H.264) даёт 24-битный цвет и малый размер, GIF режет до 256 цветов на кадр и раздувается на градиентах/сглаживании[^gif-wiki][^svgator-gif]. Для «чистого» рендера графиков (плоские заливки) разница часто не критична, для фото-реалистичного 3D — критична.
- **blit — не бесплатное ускорение**: `blit=True` помогает только если `func` возвращает артистов и оси/фон статичны; при текстовых оверлеях, меняющихся осях или Agg-сохранении выигрыш падает, а риск «застревания» растёт[^scipython-blit][^geeksforgeeks-funcanimation].
- **`init_func` и `save_count`**: без явного `init_func` исторически ломается сохранение в некоторых версиях, а неявный `save_count` (по умолчанию 100) может обрезать/зациклить длинные анимации при `frames`-итераторе[^mpl-gh-5399][^mpl-funcanimation].
- **Альтернативы вне matplotlib**: `HTMLWriter` (JS-плеер), Plotly — интерактив в браузере, но не «встроить в PDF/PNG-пайплайн»[^mpl-writers][^plotly-anim]; manim/three.js дают визуально богатую сцену, но это отдельный стек и существенно больший бюджет[^manim][^threejs].

[^plotly-anim]: Plotly. «Animations in Python». https://plotly.com/python/animations/
[^manim]: Manim Community. https://www.manim.community/
[^threejs]: three.js. https://threejs.org/

## Dimension 07: Как вплести анимацию в исследование

### Current State

- Канонический способ визуализации bandit — не отдельный эпизод, а **траектория оценивания**: оценки рук и/или постериоры с доверительными интервалами, счётчики выборов `N_a` и кривая regret/optimal-arm во времени (классическая постановка exploration–exploitation)[^mab-wiki][^gibberblot-bandits].
- Thompson sampling естественно визуализируется как **эволюция постериорных распределений** (Beta-плотности по рукам), ε-greedy/UCB1 — как **оценки ± доверительный интервал** и столбики счётчиков: так видно, что «жадность» UCB сужается по мере роста `N_a`[^gibberblot-bandits].
- «Фильм об обучении» (training film) — общепринятый приём в ML-педагогике: покадрово меняющаяся модель/решение помогает понять *процесс*, а не только итог; но требует строгой привязки к seed и данным[^narrative-flow].
- Физика мяча в настольном теннисе: движение описывается баллистикой + подъёмной силой Магнуса от вращения; знак силы зависит от направления вращения (топспин «прижимает», бэкспин «поднимает»), возможен даже inverse Magnus на малых вращениях; отскок меняет скорость/угол и «скидывает»/сохраняет вращение[^magnus-wiki][^intechopen-tt][^topspin11-spin].
- Отсюда: 2D-вид сверху не может показать высоту/подъёмную силу; 3D или «сверху + профиль» — минимально необходимая схема, чтобы различать типы вращения[^intechopen-tt].
- Ключевая дилемма масштаба: 1e6 розыгрышей нельзя анимировать попроцедурно — нужна **агрегация** (скользящее/оконное среднее, regret по окнам) или **воспроизведение одной трассируемой эпизодной дорожки по seed**, выбранной как «типичная» по заданному критерию[^mab-wiki][^plotly-anim].
- Приёмы прореживания/агрегации: (а) downsample по оси эпизодов, (б) окно-агрегат с доверительными полосами, (в) «фильм» по разрежённым checkpoint'ам состояния стратегии (например, каждые 10^k эпизодов), (г) one seed = one traceback эпизода для «увеличительного стекла» на конкретный розыгрыш[^narrative-flow][^mab-wiki].
- «Типичный» vs «показательный» эпизод: типичный — медиана по метрике (например, regret в точке наблюдения), показательный — максимум/минимум для контраста; смешивать их в одном кадре без подписи = cherry-picking[^narrative-flow].

[^mab-wiki]: Wikipedia. «Multi-armed bandit». https://en.wikipedia.org/wiki/Multi-armed_bandit
[^gibberblot-bandits]: Gibberblot. «Multi-armed bandits — Mastering Reinforcement Learning». https://gibberblot.github.io/rl-notes/single-agent/multi-armed-bandits.html
[^narrative-flow]: R2D3. «A Visual Introduction to Machine Learning». https://narrative-flow.github.io/
[^magnus-wiki]: Wikipedia. «Magnus effect» (в т.ч. раздел «Magnus Effect in Table Tennis»). https://en.wikipedia.org/wiki/Magnus_effect
[^intechopen-tt]: IntechOpen. «Table Tennis and Physics» (Chapter 83844). https://www.intechopen.com/chapters/83844
[^topspin11-spin]: Topspin11. 2026-03-14. «Understanding Spin in Table Tennis: Physics, Technique». https://topspin11.com/science/spin

### Key Evidence

| Данные | Значение/описание | Время | Дословная выдержка | Самооценка достоверности | Источник |
|---|---|---|---|---|---|
| Bandit — суть | Классический exploration–exploitation | 2026 | "the multi-armed bandit problem is a classic reinforcement learning problem that exemplifies the exploration–exploitation tradeoff dilemma" | высокая | [^mab-wiki] |
| Что сравнивать | Выбор алгоритма, плюсы/минусы | 2026 | "Compare and contrast the strengths a weaknesses of different multi-armed bandit algorithms." | средняя | [^gibberblot-bandits] |
| Магнус в теннисе | Вращение создаёт аэро-силу | 2026 | "The Magnus effect is a phenomenon that occurs when a spinning object is moving through a fluid. The Magnus Effect in Table Tennis" | высокая | [^magnus-wiki] |
| Inverse Magnus | На малых вращениях знак силы обратный | 2026 | "Figure 3 shows for low spinning velocities a negative value of the air lift coefficient, which is called the inverse Magnus effect." | средняя | [^intechopen-tt] |
| Топспин поднимает/виснет | Видимое «парение» мяча | 2026-03-14 | "The Magnus effect exerts an upward aerodynamic force, causing the ball to float higher during flight" | средняя | [^topspin11-spin] |
| Сторителлинг ML | Интерактивная визуальная история модели | 2026 | "In machine learning, computers apply statistical learning techniques to automatically identify patterns in data." | средняя | [^narrative-flow] |
| Анимация = интерактив | Plotly-анимации для данных времени | 2026 | "Animations in Python" (публичный API/руководство) | средняя | [^plotly-anim] |

### Tensions & Counter-arguments

- **Анимация результата vs анимация процесса**: покадровая картинка «как летит один мяч» демонстрирует *иллюстрацию*, а не *вывод*; для тезиса исследования (какая стратегия даёт лучший win rate/regret) релевантна анимация *процесса решения* — эволюция оценок/постериоров и regret, а эпизод — лишь микроскоп, а не доказательство[^mab-wiki][^gibberblot-bandits].
- **Когда анимация вредит**: движущееся изображение «убеждает» сильнее статических графиков, поэтому случайно выбранный seed и «показательный» эпизод легко превращаются в cherry-picking; без подписей «типичный/лучший/худший» зритель переоценивает репрезентативность одного розыгрыша[^narrative-flow].
- **Когда анимация полезна**: отладка модели — анимация вскрывает артефакты (мяч за пределами стола, «проскакивание» сети, рассинхрон текста и геометрии), которые в агрегатах не видны; также полезна как «якорь» для неспециалиста[^intechopen-tt][^narrative-flow].
- **Прореживание vs достоверность**: локальное окно/агрегат сглаживает шум и может *скрыть* раннюю дисперсию Thompson/UCB1 — важно показывать доверительные полосы, а не только среднее[^gibberblot-bandits].
- **2D сверху vs 3D**: с высотой/Магнусом корректная физика требует 3D (или 2D-вид сбоку + профиль); «вид сверху» физически не может отличать топспин от бэкспина, а значит не отражает смысл 6 рук (Topspin/Backspin/Side-spin/…)[^intechopen-tt][^topspin11-spin].

## Наблюдения по коду проекта (не внешний источник)

Файл: `C:\Users\Lenovo\.openclaw-autoclaw\workspace\pingpong_simulation\visualize_rally.py` (прочитан через `Get-Content`).

1. **Анимируется не тот розыгрыш, что в статистике — выбор руки случайный, а не стратегией.**
   `simulate_one_rally`: `arm = rng.randrange(matrix.shape[0])` и `profile = rng.randrange(matrix.shape[1])` берутся из `random.Random(seed=42)` **равномерно случайно**. Bandit-стратегии (Uniform/ε-greedy/UCB1/Thompson) в анимации не участвуют вообще — переменной, хранящей выбор стратегии, в скрипте нет. Итог: подпись «Serve #k: <название>» показывает случайную руку, а не ту, которую выбрал бы ε-greedy/UCB1/Thompson. Это ровно тот разрыв, который описан в задании.

2. **Отдельный, независимый RNG-поток для траектории.**
   `build_trajectory` вызывается с `rng = random.Random(SEED + 1)`, тогда как исход розыгрыша — `random.Random(SEED)`, а матрица вероятностей — `np.random.default_rng(seed)`. Три разных генератора (две семьи: stdlib Mersenne Twister и numpy `Generator`), не связанные ни seed-цепочкой, ни порядком вызовов. Воспроизвести «ту самую» трассу эпизода из статистического прогона по seed невозможно — нет общего потока и нет индекса эпизода.

3. **Геометрия не зависит от типа подачи (6 рук геометрически неразличимы).**
   `build_trajectory`: `x = -1.20 + 2.40*t` (линейно), `y = 0.20*sin(pi*t) + noise`, `height = 4.0*BALL_ARC*t*(1-t)` — **одна** параболическая дуга, без отскока, без пересечения сетки, без Магнуса от вращения. При этом `SERVE_NAMES = ["Topspin", "Backspin", "Side-spin", "Short push", "Long fast", "No-spin"]` — все шесть типов дают идентичную траекторию, поэтому анимация физически не может показать разницу между «Topspin» и «Backspin» (см. Dimension 07: Магнус/inverse Magnus).

4. **«P(return)» в кадре — это вероятность приёма, а вердикт «Point: SERVER» — независимая монетка.**
   `p_return = float(matrix[arm, profile])`, `server_won = rng.random() < (1.0 - p_return)`. Текст кадра `f"P(return)={p_return:.2f}"` подписан как вероятность, а исход — отдельный бросок `rng.random()`; связь с накопленными win rate/regret исследования отсутствует (в анимации нет ни счётчиков `N_a`, ни regret, ни числа розыгрышей).

5. **`blit=False` при том, что `update` возвращает кортеж артистов.**
   `anim = FuncAnimation(fig, update, frames=N_FRAMES, interval=1000 // FPS, blit=False)`; `update` в конце делает `return traj, ball, height_line, height_dot, result_txt` — возврат артистов есть, но `blit=False` его игнорирует. Плюс не заданы `init_func` и `save_count` (кадров ровно `N_FRAMES = 90` при `interval = 1000//25 = 40` мс → ≈3.6 с, что совпадает с наблюдаемым GIF ≈3.6 c / 615 КБ).

6. **Fallback на GIF предопределён: `"ffmpeg" in manim.writers.list()` = False в этом окружении.**
   Ветка `if "ffmpeg" in manim.writers.list(): anim.save(mp4_path, writer=manim.writers["ffmpeg"], fps=FPS)` не срабатывает без системного ffmpeg, и управление уходит в `PillowWriter(fps=FPS)` → `results/rally_animation.gif`. `imageio-ffmpeg` (который дал бы mp4 без системного ffmpeg) в скрипте не используется, хотя это самый дешёвый способ закрыть разрыв.

7. **Одна картинка = один эпизод, обучения в кадре нет.**
   Весь скрипт строит `make_animation` для **одного** `simulate_one_rally(...)`. Никакого «фильма об обучении» (эволюция оценок рук / постериоров / regret по 1e6 розыгрышам) в проекте нет: часть 2 (анимация) полностью оторвана от части 1 (bandit-исследование) — визуально и по данным.
