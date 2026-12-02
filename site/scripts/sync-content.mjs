// Copies the repository's sources into the site before each build:
//   ../kb/<lang>/*.md  -> src/content/docs/[ru/]articles/<id>.md   (articles, ru and en)
//   ../kb/<lang>/methods/*.md -> src/content/docs/[ru/]methods/<id>.md (how the bot calculates, ru and en)
//   ../docs/[ru/]<name>.md -> src/content/docs/[ru/]docs/<name>.md (documentation, en and ru)
//   ../docs/avatar.png -> src/assets/avatar.png and the site icons public/favicon.png (round, 64 px)
//                         and public/apple-touch-icon.png (180 px)
// The repository files are the only source; the copies are git-ignored. No "Edit page" links:
// the site is for readers, changes go through the repository.
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { basename, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const SITE = dirname(dirname(fileURLToPath(import.meta.url)));
const ROOT = dirname(SITE);
const REPO = "https://github.com/vlanty/second-wind";
const OUT = join(SITE, "src", "content", "docs");
const DOCS = ["setup", "install-gcp", "second-model", "install-vps", "telegram-bot", "claude-key", "openai-key", "garmin-key", "get-a-server", "commands", "how-vita-answers", "how-it-works", "operations"];
// Pages that are not ready yet get a badge in the sidebar.
const DOC_BADGES = {
  "second-model": { en: "in development", ru: "в разработке" },
  "install-vps": { en: "in development", ru: "в разработке" },
};
// Vita's poses for the "How Vita answers" scheme: docs/vita/<pose>.png; a missing pose shows the avatar.
const POSES = ["safety", "lookup", "check", "saved", "think"];
const SECTION_ORDER = { recovery: 1, training: 2, estimates: 3, nutrition: 4, safety: 5 };
const T = {
  en: {
    banner: 'General information, not medical advice. With chest pain, fainting or breathlessness at rest, stop and call emergency services. See <a href="/articles/red-flags/">warning symptoms</a>.',
    draft: "Draft: not yet reviewed by a person.",
    sources: "Sources", reviewed: "Reviewed", bot: "In the bot",
    articles: "Articles", overview: "Overview",
    articlesIntro: "What the numbers from a sports watch mean and how to use them in training. The bot shows a short version of each article and links here.",
    sections: { recovery: "Recovery", training: "Training", estimates: "Estimates", nutrition: "Nutrition", safety: "Safety" },
    sources_note: '<span class="sw-info">Vita works with Garmin watches today. Other data sources are in development.</span>',
    methods: "Methods",
    methodsIntro: "How Second Wind calculates everything it shows as **our estimate**. Watch makers usually calculate readiness, training status and recovery time with closed models and do not return them through their APIs, so the bot uses open rules over common inputs. They are approximations, always labelled as Second Wind's, never as the watch's values. Today the data come from Garmin watches; where a method depends on the source, the article says so. The code is the reference; a test checks that the numbers on these pages, in both languages, match it.",
  },
  ru: {
    banner: 'Общая информация, не медицинская консультация. При боли в груди, обмороке или одышке в покое прекрати нагрузку и звони 112. См. <a href="/ru/articles/red-flags/">тревожные симптомы</a>.',
    draft: "Черновик: ещё не проверен человеком.",
    sources: "Источники", reviewed: "Проверено", bot: "В боте",
    articles: "Статьи", overview: "Обзор",
    articlesIntro: "Что значат числа со спортивных часов и как их использовать в тренировках. Бот показывает короткую версию каждой статьи и ведёт сюда.",
    sections: { recovery: "Восстановление", training: "Тренировки", estimates: "Оценки", nutrition: "Питание", safety: "Безопасность" },
    sources_note: '<span class="sw-info">Сейчас Вита работает с часами Garmin. Другие источники данных в разработке.</span>',
    methods: "Методики",
    methodsIntro: "Как Second Wind считает всё, что показывает как **нашу оценку**. Производители часов обычно считают готовность, статус тренированности и время восстановления по закрытым моделям и не отдают их через API, поэтому бот применяет открытые правила к обычным входным данным. Это приближения, всегда подписанные как оценки Second Wind, а не значения часов. Сейчас данные приходят с часов Garmin; где методика зависит от источника, это сказано в статье. Эталон — код; тест проверяет, что числа на этих страницах на обоих языках с ним совпадают.",
  },
};

// The front matter of kb/*.md is simple on purpose: `key: value`, JSON strings and arrays, and a
// list of quoted sources.
function frontMatter(text) {
  const [, fm, body] = text.split(/^---\s*$/m);
  const meta = {}; let list = null;
  for (const raw of fm.split("\n")) {
    const line = raw.replace(/\s+#.*$/, "");
    if (!line.trim()) continue;
    const item = line.match(/^\s+-\s+(.*)$/);
    if (item && list) { meta[list].push(JSON.parse(item[1])); continue; }
    const kv = line.match(/^(\w+):\s*(.*)$/);
    if (!kv) continue;
    const [, key, value] = kv;
    if (value === "") { meta[key] = []; list = key; continue; }
    list = null;
    meta[key] = /^["\[]/.test(value) ? JSON.parse(value) : value;
  }
  if (Array.isArray(meta.reviewed)) meta.reviewed = null;
  return { meta, body: body.trim() };
}

const y = (v) => JSON.stringify(v);
const art = (id) => existsSync(join(ROOT, "docs", "vita", "art", `${id}.png`))
  ? `<img src="/vita/art/${id}.png" alt="" class="sw-art" width="200" height="200" />\n\n` : "";

function syncArticles() {
  for (const lang of ["en", "ru"]) {
    const out = join(OUT, ...(lang === "en" ? [] : [lang]), "articles");
    rmSync(out, { recursive: true, force: true });
    mkdirSync(out, { recursive: true });
    const files = readdirSync(join(ROOT, "kb", lang)).filter((f) => f.endsWith(".md")).sort();
    const index = [];
    files.forEach((file, i) => {
      const { meta, body } = frontMatter(readFileSync(join(ROOT, "kb", lang, file), "utf8"));
      const t = T[lang];
      const status = meta.reviewed ? `${t.reviewed}: ${meta.reviewed}.` : t.draft;
      const fm = [
        "---", `title: ${y(meta.title)}`, `description: ${y(meta.description)}`,
        `sidebar: { order: ${(SECTION_ORDER[meta.section] ?? 9) * 100 + i} }`,
        `banner: { content: ${y(t.banner)} }`, "---", "",
      ];
      const sources = (meta.sources || []).map((s) => `- ${s}`).join("\n");
      writeFileSync(join(out, file),
        fm.join("\n") + art(meta.id) + body + `\n\n## ${t.sources}\n\n${sources}\n\n*${status}*\n`);
      index.push(meta);
    });
    // An overview page: the articles by section, with their short versions.
    const base = lang === "en" ? "" : `/${lang}`;
    const groups = Object.keys(SECTION_ORDER).map((sec) => {
      const items = index.filter((m) => m.section === sec);
      return items.length ? `## ${T[lang].sections[sec]}\n\n` +
        items.map((m) => `- [${m.title}](${base}/articles/${m.id}/): ${m.summary}`).join("\n") : "";
    }).filter(Boolean);
    writeFileSync(join(out, "index.md"), ["---", `title: ${y(T[lang].articles)}`, `sidebar: { order: 0, label: ${y(T[lang].overview)} }`, "---", "",
      T[lang].articlesIntro, "", groups.join("\n\n"), ""].join("\n"));
  }
}

// One article per method, in the order of their `order:` field, plus an overview page.
function syncMethods() {
  for (const lang of ["en", "ru"]) {
    const t = T[lang];
    const base = lang === "en" ? "" : `/${lang}`;
    const out = join(OUT, ...(lang === "en" ? [] : [lang]), "methods");
    rmSync(out, { recursive: true, force: true });
    mkdirSync(out, { recursive: true });
    const dir = join(ROOT, "kb", lang, "methods");
    const items = readdirSync(dir).filter((f) => f.endsWith(".md"))
      .map((file) => ({ file, ...frontMatter(readFileSync(join(dir, file), "utf8")) }))
      .sort((a, b) => Number(a.meta.order) - Number(b.meta.order));
    for (const { file, meta, body } of items) {
      const status = meta.reviewed ? `${t.reviewed}: ${meta.reviewed}.` : t.draft;
      const fm = [
        "---", `title: ${y(meta.title)}`, `description: ${y(meta.description)}`,
        `sidebar: { order: ${Number(meta.order)} }`, "---", "",
      ];
      const sources = (meta.sources || []).map((s) => `- ${s}`).join("\n");
      writeFileSync(join(out, file),
        fm.join("\n") + body + `\n\n## ${t.sources}\n\n${sources}\n\n*${status}*\n`);
    }
    const list = items.map(({ meta }) => `- [${meta.title}](${base}/methods/${meta.id}/): ${meta.summary}`).join("\n");
    writeFileSync(join(out, "index.md"), ["---", `title: ${y(t.methods)}`, `sidebar: { order: 0, label: ${y(T[lang].overview)} }`, "---", "",
      t.methodsIntro, "", list, ""].join("\n"));
  }
}

// GitHub alerts ("> [!NOTE]" ...) become Starlight asides, so one file reads well in both places.
const ALERTS = { NOTE: "note", TIP: "tip", IMPORTANT: "note", WARNING: "caution", CAUTION: "danger" };
function githubAlerts(text) {
  return text.replace(/^> \[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\][^\n]*\n((?:>[^\n]*\n?)*)/gm, (m, kind, body) =>
    `:::${ALERTS[kind]}\n${body.replace(/^> ?/gm, "").trim()}\n:::\n`);
}

// The documentation: docs/<name>.md in English, docs/ru/<name>.md in Russian.
function syncDocs() {
  for (const lang of ["en", "ru"]) {
    const src = join(ROOT, "docs", ...(lang === "en" ? [] : [lang]));
    const up = lang === "en" ? "../" : "../../";            // from the page to the repository root
    const base = lang === "en" ? "" : `/${lang}`;
    const out = join(OUT, ...(lang === "en" ? [] : [lang]), "docs");
    rmSync(out, { recursive: true, force: true });
    mkdirSync(out, { recursive: true });
    DOCS.forEach((name, i) => {
      let text = readFileSync(join(src, `${name}.md`), "utf8");
      const title = text.match(/^#\s+(.+)$/m)[1].trim();
      text = text.replace(/^#\s+.+\n/m, "").replace(/^\[← [^\]]+\]\((\.\.\/)+README\.md\)\s*\n/m, "");
      // Links between docs stay on the site; anything else in the repository goes to GitHub.
      text = text.replace(/\]\(([^)#\s]+)\.md(#[^)]*)?\)/g, (m, path, hash = "") =>
        path.startsWith("http") ? m
          : path.startsWith(up) ? `](${REPO}/blob/main/${path.slice(up.length)}.md${hash})`
          : basename(path) === "methods" ? `](${base}/methods/${hash})`
          : `](${base}/docs/${basename(path)}/${hash})`);
      text = githubAlerts(text);
      const badge = DOC_BADGES[name] ? `, badge: { text: ${y(DOC_BADGES[name][lang])}, variant: "caution" }` : "";
      const fm = ["---", `title: ${y(title)}`, `sidebar: { order: ${i}${badge} }`,
        `banner: { content: ${y(T[lang].sources_note)} }`, "---", ""];
      writeFileSync(join(out, `${name}.md`), fm.join("\n") + text.trim() + "\n");
    });
  }
}

mkdirSync(join(SITE, "src", "assets"), { recursive: true });
copyFileSync(join(ROOT, "docs", "avatar.png"), join(SITE, "src", "assets", "avatar.png"));
// The browser icon is Vita's avatar, cut round so it sits well on light and dark tabs.
const avatar = join(ROOT, "docs", "avatar.png");
const round = Buffer.from('<svg width="64" height="64"><circle cx="32" cy="32" r="32"/></svg>');
await sharp(avatar).resize(64, 64).composite([{ input: round, blend: "dest-in" }]).png()
  .toFile(join(SITE, "public", "favicon.png"));
await sharp(avatar).resize(180, 180).png().toFile(join(SITE, "public", "apple-touch-icon.png"));
mkdirSync(join(SITE, "public", "vita"), { recursive: true });
for (const pose of POSES) {
  const own = join(ROOT, "docs", "vita", `${pose}.png`);
  await sharp(existsSync(own) ? own : avatar).resize(240, 240, { fit: "contain", background: { r: 0, g: 0, b: 0, alpha: 0 } })
    .png().toFile(join(SITE, "public", "vita", `${pose}.png`));
}
// Article illustrations: docs/vita/art/<article id>.png, shown at the top of the article in both
// languages; an article without one has no picture. 404.png is the "page not found" picture.
const ART = join(ROOT, "docs", "vita", "art");
mkdirSync(join(SITE, "public", "vita", "art"), { recursive: true });
for (const file of existsSync(ART) ? readdirSync(ART).filter((f) => f.endsWith(".png")) : []) {
  await sharp(join(ART, file)).resize(320, 320).png({ compressionLevel: 9, palette: true, quality: 90 })
    .toFile(join(SITE, "public", "vita", "art", file));
}
syncArticles();
syncMethods();
syncDocs();
console.log("synced: kb articles and methods (en, ru), docs, avatar, icons");
