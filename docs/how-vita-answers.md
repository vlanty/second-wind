# How Vita answers

[← Back to README](../README.md)

Not every message goes to an AI model. Most questions about numbers are answered by plain code from
your data: instantly and for free. A small model only checks that a question is on topic, and the
large model is called for what really needs thinking. The picture below shows the order; the exact
rules are in [How it works](how-it-works.md).

<div class="sw-flow">
  <div class="sw-start">Your message</div>
  <div class="sw-down">↓</div>
  <div class="sw-step sw-code" style="--i: 0">
    <div class="sw-box">
      <img src="/vita/safety.png" alt="" class="sw-vita" />
      <div class="sw-text"><span class="sw-who">rules</span><strong>Safety</strong><span class="sw-say">"First I check that nothing is dangerous."</span></div>
    </div>
    <div class="sw-link"></div>
    <div class="sw-out sw-out-stop"><strong>See a doctor or call 112</strong><span>warning symptoms</span></div>
  </div>
  <div class="sw-down">↓</div>
  <div class="sw-step sw-code" style="--i: 1">
    <div class="sw-box">
      <img src="/vita/lookup.png" alt="" class="sw-vita" />
      <div class="sw-text"><span class="sw-who">code, no AI</span><strong>Commands and facts</strong><span class="sw-say">"Numbers I just look up."</span></div>
    </div>
    <div class="sw-link"></div>
    <div class="sw-out sw-out-ok"><strong>Answer at once</strong><span>commands, numbers, calculations, articles</span></div>
  </div>
  <div class="sw-down">↓</div>
  <div class="sw-step sw-small" style="--i: 2">
    <div class="sw-box">
      <img src="/vita/check.png" alt="" class="sw-vita" />
      <div class="sw-text"><span class="sw-who">small model</span><strong>Topic check</strong><span class="sw-say">"Is this about training and health?"</span></div>
    </div>
    <div class="sw-link"></div>
    <div class="sw-out sw-out-no"><strong>A polite refusal</strong><span>not about training or health</span></div>
  </div>
  <div class="sw-down">↓</div>
  <div class="sw-step sw-code" style="--i: 3">
    <div class="sw-box">
      <img src="/vita/saved.png" alt="" class="sw-vita" />
      <div class="sw-text"><span class="sw-who">code · answer cache</span><strong>Ready answers</strong><span class="sw-say">"I've answered this already today."</span></div>
    </div>
    <div class="sw-link"></div>
    <div class="sw-out sw-out-ok"><strong>The saved answer</strong><span>same question, same data</span></div>
  </div>
  <div class="sw-down">↓</div>
  <div class="sw-step sw-large" style="--i: 4">
    <div class="sw-box">
      <img src="/vita/think.png" alt="" class="sw-vita" />
      <div class="sw-text"><span class="sw-who">large model + your data</span><strong>Analysis</strong><span class="sw-say">"Now let me think it through with your data."</span></div>
    </div>
  </div>
  <div class="sw-down">↓</div>
  <div class="sw-end sw-large"><strong>An answer with analysis</strong><span>appears as it is written</span></div>
</div>

<div class="sw-legend">
  <span class="sw-code">no AI</span>
  <span class="sw-small">small model</span>
  <span class="sw-large">large model</span>
</div>

## Three levels

<div class="sw-tiers">
  <div class="sw-tier sw-code">
    <strong>Numbers</strong>
    <span class="sw-cost">instant · free</span>
    <ul>
      <li><code>/today</code>, <code>/week</code>, <code>/month</code>, <code>/records</code>, <code>/charts</code></li>
      <li>"what is my resting heart rate?"</li>
      <li>"pace 4:45 per km over 21.1 km"</li>
      <li>"how many calories do I need?"</li>
      <li>"what is HRV?"</li>
    </ul>
  </div>
  <div class="sw-tier sw-small">
    <strong>Topic check</strong>
    <span class="sw-cost">about a second · a fraction of a cent</span>
    <ul>
      <li>"how do I cook borscht?" → a polite refusal</li>
      <li>"and yesterday?" → understood as the previous question about yesterday</li>
    </ul>
  </div>
  <div class="sw-tier sw-large">
    <strong>Analysis</strong>
    <span class="sw-cost">a few seconds · about 1–2 cents</span>
    <ul>
      <li>"can I run intervals today?"</li>
      <li>"why is my HRV low?"</li>
      <li><code>/coach</code>, <code>/health</code>, <code>/nutrition</code></li>
    </ul>
  </div>
</div>

## What is remembered

Three layers save time and money without changing the answer:

<div class="sw-tiers">
  <div class="sw-tier sw-code">
    <strong>Ready answers</strong>
    <span class="sw-cost">answer cache · free</span>
    <p>The same question on the same day, with the same data, profile, goal, mode and language, gets the saved answer at once. Anything new (a synced workout, a changed goal) and the answer is written again. Follow-up questions in a dialog are always answered anew.</p>
  </div>
  <div class="sw-tier sw-code">
    <strong>Data summary</strong>
    <span class="sw-cost">data snapshot · faster answers</span>
    <p>The summary of your recent data is prepared at the first question after a sync and kept until the next sync or the next day, so later questions do not wait for the database.</p>
  </div>
  <div class="sw-tier sw-large">
    <strong>Model memory for an hour</strong>
    <span class="sw-cost">prompt cache · cheaper</span>
    <p>Your profile and data summary stay with the model for an hour. Further questions in that hour pay much less for that part, and only the new question is read in full.</p>
  </div>
</div>

## What the model sees

Only what the question needs: a short summary of your recent data, your profile and goal, and, when
the model asks for them, tables of specific days or workouts. It does not get your Telegram account,
your keys or raw files. The request goes to the API of your AI model (Claude or OpenAI) from your own installation.

## What you control

- **AI mode** in `/settings`: economy, normal or maximum, each with its price shown.
- **A daily limit:** when the day's AI budget is spent, the commands from `/menu` keep working and
  questions can be asked again the next day.
- **Commands without AI** keep working when the AI budget is spent.
