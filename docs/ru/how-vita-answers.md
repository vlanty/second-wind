# Как отвечает Вита

[← К README](../../README.md)

Не каждое сообщение уходит в модель ИИ. Большинство вопросов про цифры отвечает обычный код по твоим
данным: мгновенно и бесплатно. Маленькая модель только проверяет, что вопрос по теме, а большая
вызывается для того, что действительно требует размышлений. На картинке ниже — порядок; точные
правила — в разделе [Как устроено](how-it-works.md).

<div class="sw-flow">
  <div class="sw-start">Твоё сообщение</div>
  <div class="sw-down">↓</div>
  <div class="sw-step sw-code" style="--i: 0">
    <div class="sw-box">
      <img src="/vita/safety.png" alt="" class="sw-vita" />
      <div class="sw-text"><span class="sw-who">правила</span><strong>Безопасность</strong><span class="sw-say">«Сначала проверяю, нет ли опасности».</span></div>
    </div>
    <div class="sw-link"></div>
    <div class="sw-out sw-out-stop"><strong>К врачу или 112</strong><span>тревожные симптомы</span></div>
  </div>
  <div class="sw-down">↓</div>
  <div class="sw-step sw-code" style="--i: 1">
    <div class="sw-box">
      <img src="/vita/lookup.png" alt="" class="sw-vita" />
      <div class="sw-text"><span class="sw-who">код, без ИИ</span><strong>Команды и факты</strong><span class="sw-say">«Цифры я просто смотрю».</span></div>
    </div>
    <div class="sw-link"></div>
    <div class="sw-out sw-out-ok"><strong>Ответ сразу</strong><span>команды, цифры, расчёты, статьи</span></div>
  </div>
  <div class="sw-down">↓</div>
  <div class="sw-step sw-small" style="--i: 2">
    <div class="sw-box">
      <img src="/vita/check.png" alt="" class="sw-vita" />
      <div class="sw-text"><span class="sw-who">маленькая модель</span><strong>Проверка темы</strong><span class="sw-say">«Это про тренировки и здоровье?»</span></div>
    </div>
    <div class="sw-link"></div>
    <div class="sw-out sw-out-no"><strong>Вежливый отказ</strong><span>не про тренировки и здоровье</span></div>
  </div>
  <div class="sw-down">↓</div>
  <div class="sw-step sw-code" style="--i: 3">
    <div class="sw-box">
      <img src="/vita/saved.png" alt="" class="sw-vita" />
      <div class="sw-text"><span class="sw-who">код · кеш ответов</span><strong>Готовые ответы</strong><span class="sw-say">«На это сегодня уже был ответ».</span></div>
    </div>
    <div class="sw-link"></div>
    <div class="sw-out sw-out-ok"><strong>Сохранённый ответ</strong><span>тот же вопрос по тем же данным</span></div>
  </div>
  <div class="sw-down">↓</div>
  <div class="sw-step sw-large" style="--i: 4">
    <div class="sw-box">
      <img src="/vita/think.png" alt="" class="sw-vita" />
      <div class="sw-text"><span class="sw-who">большая модель + твои данные</span><strong>Разбор</strong><span class="sw-say">«А теперь подумаю над твоими данными».</span></div>
    </div>
  </div>
  <div class="sw-down">↓</div>
  <div class="sw-end sw-large"><strong>Ответ с разбором</strong><span>появляется по мере написания</span></div>
</div>

<div class="sw-legend">
  <span class="sw-code">без ИИ</span>
  <span class="sw-small">маленькая модель</span>
  <span class="sw-large">большая модель</span>
</div>

## Три уровня

<div class="sw-tiers">
  <div class="sw-tier sw-code">
    <strong>Цифры</strong>
    <span class="sw-cost">мгновенно · бесплатно</span>
    <ul>
      <li><code>/today</code>, <code>/week</code>, <code>/month</code>, <code>/records</code>, <code>/charts</code></li>
      <li>«какой у меня пульс покоя?»</li>
      <li>«темп 4:45 на 21,1 км»</li>
      <li>«сколько мне нужно калорий?»</li>
      <li>«что такое HRV?»</li>
    </ul>
  </div>
  <div class="sw-tier sw-small">
    <strong>Проверка темы</strong>
    <span class="sw-cost">около секунды · доли цента</span>
    <ul>
      <li>«как сварить борщ?» → вежливый отказ</li>
      <li>«а вчера?» → понимается как прошлый вопрос, но про вчера</li>
    </ul>
  </div>
  <div class="sw-tier sw-large">
    <strong>Разбор</strong>
    <span class="sw-cost">несколько секунд · около 1–2 центов</span>
    <ul>
      <li>«можно сегодня интервалы?»</li>
      <li>«почему у меня низкий HRV?»</li>
      <li><code>/coach</code>, <code>/health</code>, <code>/nutrition</code></li>
    </ul>
  </div>
</div>

## Что запоминается

Три слоя экономят время и деньги, не меняя ответа:

<div class="sw-tiers">
  <div class="sw-tier sw-code">
    <strong>Готовые ответы</strong>
    <span class="sw-cost">кеш ответов · бесплатно</span>
    <p>Тот же вопрос в тот же день при тех же данных, профиле, цели, режиме и языке сразу получает сохранённый ответ. Появилось что-то новое (синхронизировалась тренировка, поменялась цель) — ответ пишется заново. Уточняющие вопросы в диалоге всегда отвечаются заново.</p>
  </div>
  <div class="sw-tier sw-code">
    <strong>Сводка данных</strong>
    <span class="sw-cost">снимок данных · быстрее ответ</span>
    <p>Сводка твоих последних данных готовится при первом вопросе после синхронизации и хранится до следующей синхронизации или следующего дня, поэтому следующие вопросы не ждут базу.</p>
  </div>
  <div class="sw-tier sw-large">
    <strong>Память модели на час</strong>
    <span class="sw-cost">кеш промпта · дешевле</span>
    <p>Твой профиль и сводка данных остаются у модели на час. Следующие вопросы в этот час платят за эту часть намного меньше, а целиком читается только новый вопрос.</p>
  </div>
</div>

## Что видит модель

Только то, что нужно для вопроса: короткую сводку твоих последних данных, профиль и цель, а если
модель попросит — таблицы конкретных дней или тренировок. Она не получает твой аккаунт Telegram,
ключи и исходные файлы. Запрос уходит в API твоей модели ИИ (Claude или OpenAI) с твоей же установки.

## Чем ты управляешь

- **Режим ИИ** в `/settings`: эконом, обычный или максимум, у каждого показана цена.
- **Дневной лимит:** когда дневной бюджет на ИИ потрачен, команды из `/menu` работают как обычно, а
  вопросы снова можно задавать на следующий день.
- **Команды без ИИ** работают и тогда, когда бюджет на ИИ потрачен.
