/* Kullanıcının ana işi sohbet etmek. Token ve mimari ayrıntıları isteğe bağlı gösteriyoruz. */
const $ = (id) => document.getElementById(id);
const make = (tag, css, text) => {
  const n = document.createElement(tag);
  n.className = css || "";
  if (text !== undefined) n.textContent = text;
  return n;
};
let mode = "teknofest",
  selected = null,
  competitions = [],
  busy = false,
  sourceReady = false;
let sourceVersion = null;
let controller = null,
  histories = { teknofest: [], sohbet: [] },
  records = [];
const trNumber = (n) => new Intl.NumberFormat("tr-TR").format(n);
const seconds = (n) =>
  n > 0 && n < 0.01
    ? "<0,01 sn"
    : (n || 0).toFixed(2).replace(".", ",") + " sn";
const normalize = (s) =>
  s
    .toLocaleLowerCase("tr-TR")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replaceAll("ı", "i");
const methodNames = {
  katalog: "Resmi katalog",
  takvim: "Resmi takvim",
  belgeler: "Resmi belgeler",
  kosullar: "Resmi koşullar",
  odul: "Resmi ödül tablosu",
  durum: "Resmi başvuru durumu",
  kapsam_disi: "Kapsam kontrolü",
  karsilama: "Karşılama",
  netlestirme: "Yarışma seçimi",
  bilgi_iste: "Kısa netleştirme",
  kaynak_yok: "Kaynak kontrolü",
  rag: "Kaynak destekli yanıt",
  sohbet: "Normal sohbet",
  onbellek: "Kayıtlı yanıt",
};

function scrollChat() {
  const n = $("conversation");
  n.scrollTop = n.scrollHeight;
}
function activity(text) {
  $("activity").textContent = text;
}
function controls() {
  $("send").disabled = busy || (mode === "teknofest" && !sourceReady);
  $("send").hidden = busy;
  $("stop").hidden = !busy;
  $("new-chat").disabled = busy;
  $("model").disabled = busy;
  $("teknofest-mode").disabled = busy;
  $("normal-mode").disabled = busy;
}
function renderCompetitions() {
  const value = normalize($("search").value);
  $("competition-list").replaceChildren();
  const matches = competitions.filter((c) => normalize(c.ad).includes(value));
  for (const c of matches) {
    const b = make(
      "button",
      "competition" + (c.id === selected?.id ? " selected" : ""),
      c.ad,
    );
    b.title = c.ad;
    b.onclick = () => selectCompetition(c);
    $("competition-list").append(b);
  }
  if (!matches.length)
    $("competition-list").append(
      make(
        "p",
        "empty-search",
        competitions.length
          ? "Eşleşen yarışma bulunamadı."
          : "Yarışmalar yükleniyor…",
      ),
    );
}
function selectCompetition(c) {
  if (busy) return;
  selected = c;
  $("selected-bar").hidden = !c;
  $("selected-name").textContent = c?.ad || "";
  if (mode !== "teknofest") setMode("teknofest");
  renderCompetitions();
  suggestions();
  closePanels();
  $("prompt").placeholder = c
    ? `${c.ad} hakkında sor…`
    : "TEKNOFEST hakkında ne öğrenmek istersin?";
  $("prompt").focus();
}
function suggestions() {
  if (!$("suggestions")) return;
  const c = selected?.ad;
  const prompts =
    mode === "sohbet"
      ? [
          "Python için günde 1 saatlik 3 günlük çalışma planını 3 kısa maddede öner.",
          "Bir fikri daha anlaşılır nasıl anlatabilirim?",
        ]
      : c
        ? [
            `${c} için son başvuru tarihi nedir?`,
            `${c} için kimler başvurabilir?`,
            `${c} şartnamesine nasıl ulaşırım?`,
            `${c} amacını kısa açıkla.`,
          ]
        : [
            "Lise öğrencisiyim. Hangi yarışmalara katılabilirim?",
            "Roket Yarışması için son başvuru tarihi nedir?",
            "Yapay Zeka Dil Ajanları Yarışması şartnamesine nasıl ulaşırım?",
            "Model Uydu Yarışması neyi amaçlıyor?",
          ];
  $("suggestions").replaceChildren();
  for (const text of prompts) {
    const b = make("button", "");
    b.append(make("div", "", text), make("span", "", "↗"));
    b.onclick = () => {
      if (busy) return;
      $("prompt").value = text;
      resize();
      $("prompt").focus();
    };
    $("suggestions").append(b);
  }
}
function setMode(next) {
  if (busy) return;
  mode = next;
  $("teknofest-mode").classList.toggle("selected", mode === "teknofest");
  $("normal-mode").classList.toggle("selected", mode === "sohbet");
  $("teknofest-mode").setAttribute("aria-pressed", mode === "teknofest");
  $("normal-mode").setAttribute("aria-pressed", mode === "sohbet");
  $("selected-bar").hidden = mode !== "teknofest" || !selected;
  $("prompt").placeholder =
    mode === "sohbet"
      ? "Aklındaki soruyu yaz…"
      : selected
        ? `${selected.ad} hakkında sor…`
        : "TEKNOFEST hakkında ne öğrenmek istersin?";
  $("composer-note").firstChild.textContent =
    mode === "sohbet"
      ? "Normal sohbet açık. Yanıtlar TEKNOFEST kaynaklarıyla sınırlandırılmaz. "
      : "Yanıtları resmi kaynaklardan kontrol et. ";
  activity(
    mode === "sohbet" ? "Normal sohbet modundasın." : "TEKNOFEST rehberi açık.",
  );
  // Modların geçmişleri ayrıdır; normal sohbeti RAG bağlamına taşımıyoruz.
  $("conversation").replaceChildren();
  if (histories[mode].length) {
    for (const m of histories[mode]) {
      const view = addMessage(m.role, m.content);
      if (m.result) showResult(view, m.result, m.soru, false);
    }
  } else welcome();
  controls();
}
function welcome() {
  const box = make("div", "welcome");
  box.id = "welcome";
  box.append(
    make("span", "welcome-mark", "✧"),
    make(
      "p",
      "eyebrow",
      mode === "teknofest" ? "FİKRİNDEN YARIŞMAYA" : "BİRAZ SOHBET EDELİM",
    ),
  );
  const title = make("h1", "");
  title.append(
    document.createTextNode(
      mode === "teknofest" ? "Birlikte doğru" : "Aklındaki soruyu",
    ),
    make("br"),
    make(
      "span",
      "accent",
      mode === "teknofest" ? "yarışmayı bulalım." : "birlikte düşünelim.",
    ),
  );
  const note = make(
    "p",
    "",
    mode === "teknofest"
      ? "Katılım koşulları, tarihler ve şartnameler.\nYanıtların yanında resmi kaynakları da gör."
      : "Bu modda TEKNOFEST dışındaki konularda da konuşabiliriz.",
  );
  note.style.whiteSpace = "pre-line";
  const prompts = make("div", "suggestions");
  prompts.id = "suggestions";
  box.append(title, note, prompts);
  $("conversation").append(box);
  suggestions();
}
function addMessage(role, text) {
  $("welcome")?.remove();
  const wrapper = make(
    "article",
    "message " + (role === "user" ? "user" : "assistant"),
  );
  if (role !== "user") {
    const top = make("div", "assistant-top");
    top.append(make("span", "", "✧"), document.createTextNode("MTK ASİSTAN"));
    wrapper.append(top);
  }
  // Model metni HTML olarak yorumlanmaz: kaynakta veya çıktıda bulunan betikler çalışamaz.
  const content = make("div", "message-content", text);
  wrapper.append(content);
  $("conversation").append(wrapper);
  scrollChat();
  return { wrapper, content };
}
function showResult(view, result, question, record = true) {
  view.content.textContent = result.cevap;
  const sources = make("div", "sources");
  const grouped = new Map();
  for (const [i, s] of (result.kaynaklar || []).entries()) {
    const key = s.url + "|" + (s.sayfa || "");
    if (!grouped.has(key)) grouped.set(key, { ...s, numbers: [] });
    grouped.get(key).numbers.push(s.no || i + 1);
  }
  for (const s of grouped.values()) {
    try {
      const url = new URL(s.url);
      if (
        url.protocol !== "https:" ||
        !["teknofest.org", "www.teknofest.org", "cdn.teknofest.org"].includes(
          url.hostname,
        )
      )
        continue;
      const a = make(
        "a",
        "source-link",
        `${s.numbers.join(", ")} · ${s.baslik}${s.sayfa ? " · s. " + s.sayfa : ""} ↗`,
      );
      a.href = url.href + (s.sayfa ? "#page=" + s.sayfa : "");
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.title = s.alinma_zamani
        ? "Kaynak alındı: " + new Date(s.alinma_zamani).toLocaleString("tr-TR")
        : "Resmi kaynak";
      sources.append(a);
    } catch {}
  }
  if (sources.childElementCount) view.wrapper.append(sources);
  view.wrapper.append(
    make(
      "div",
      "answer-meta",
      `${methodNames[result.yontem] || "Yanıt"} · ${trNumber(result.toplam_token)} LLM tokenı · ${seconds(result.sure_saniye)}`,
    ),
  );
  const details = make("details", "answer-details");
  details.append(make("summary", "", "Yanıt ayrıntıları"));
  details.append(
    make(
      "p",
      "",
      `LLM: ${result.giris_token} giriş + ${result.cikis_token} çıkış tokenı. E5 sorgusu: ${result.embedding_token || 0} token (CPU). Toplam bekleme: ${seconds(result.sure_saniye)}.${result.uretim_saniye ? " GPU üretimi: " + seconds(result.uretim_saniye) + "." : ""}${result.ilk_token_saniye ? " İlk token: " + seconds(result.ilk_token_saniye) + "." : ""}${result.onceki_llm_token ? " Bu önbellek yanıtının ilk üretimi " + result.onceki_llm_token + " LLM tokenı kullanmıştı." : ""}`,
    ),
  );
  if (!result.toplam_token)
    details.append(
      make(
        "p",
        "",
        "Bu yanıtta Qwen çalıştırılmadı. Metin resmi kaynaktan, uygulama kuralından veya yanıt önbelleğinden geldi. Ekrandaki yanıt metni için yapay bir LLM token sayısı üretilmedi.",
      ),
    );
  view.wrapper.append(details);
  if (result.cikis_butcesi)
    details.append(make("p", "",
      `Çıkış bütçesi: ${result.cikis_butcesi} token. En çok ${result.yanit_birim_hedefi || 3} tamamlanmış cümle/madde hedeflenir. Gösterilmeyen üretim de token sayısına dahildir.`));
  if (result.sinira_ulasti)
    view.wrapper.append(
      make(
        "p",
        "warning",
        "Yanıt bütçesine ulaşıldı." +
          (result.yarim_kisim_atildi ? " Yarım kalan son bölüm gösterilmedi." : "") +
          (result.mod === "teknofest"
            ? " Soruyu daraltabilir ve resmi kaynağı kontrol edebilirsin."
            : " Tek bir noktayı daha belirli sorabilirsin."),
      ),
    );
  if (result.normal_sohbet_oner) {
    const b = make("button", "mode-cta", "Normal sohbete geç ↗");
    b.onclick = () => {
      setMode("sohbet");
      $("prompt").value = question;
      resize();
      $("prompt").focus();
    };
    view.wrapper.append(b);
  }
  if (result.yarismalar?.length) {
    const match = result.yarismalar
      .map((id) => competitions.find((c) => c.id === id))
      .filter(Boolean);
    if (result.yontem === "netlestirme")
      for (const c of match) {
        const b = make("button", "mode-cta", c.ad);
        b.onclick = () => selectCompetition(c);
        view.wrapper.append(b);
      }
  }
  if (record)
    records.push({
      zaman: new Date().toISOString(),
      soru: question,
      ...result,
    });
  $("session-total").textContent = trNumber(
    records.reduce((s, r) => s + r.toplam_token, 0),
  );
  $("session-requests").textContent =
    `${records.length} yanıt · ${records.filter((r) => !r.toplam_token).length} yanıtta LLM çağrısı yapılmadı.`;
  scrollChat();
}
async function ask(question) {
  if (!question || busy) return;
  busy = true;
  controls();
  addMessage("user", question);
  $("prompt").value = "";
  resize();
  const view = addMessage("assistant", "");
  view.wrapper.classList.add("pending");
  activity("Sorun inceleniyor…");
  controller = new AbortController();
  let result = null;
  try {
    const response = await fetch("/api/sohbet", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: controller.signal,
      body: JSON.stringify({
        mesajlar: [
          ...histories[mode].map((m) => ({ role: m.role, content: m.content })),
          { role: "user", content: question },
        ],
        mod: mode,
        model: $("model").value,
        yarisma: mode === "teknofest" ? selected?.id || null : null,
      }),
    });
    if (!response.ok) {
      const e = await response.json();
      throw new Error(
        typeof e.detail === "string"
          ? e.detail
          : "İstek geçersiz. Daha kısa bir soruyla tekrar dene.",
      );
    }
    const reader = response.body.getReader(),
      decoder = new TextDecoder();
    let buffer = "";
    const event = (line) => {
      if (!line.trim()) return;
      const r = JSON.parse(line);
      if (r.tur === "hata") throw new Error(r.mesaj);
      if (r.tur === "bilgi") activity(r.mesaj);
      if (r.tur === "parca") {
        view.content.textContent += r.metin;
        scrollChat();
      }
      if (r.tur === "sonuc") result = r;
    };
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let boundary;
      while ((boundary = buffer.indexOf("\n")) >= 0) {
        event(buffer.slice(0, boundary));
        buffer = buffer.slice(boundary + 1);
      }
    }
    buffer += decoder.decode();
    event(buffer);
    if (!result) throw new Error("Yanıt tamamlanamadı.");
    showResult(view, result, question);
    histories[mode].push(
      { role: "user", content: question },
      {
        role: "assistant",
        content: result.cevap || "(Boş yanıt)",
        result,
        soru: question,
      },
    );
    // Tarayıcı belleğini sınırlıyoruz; RAG yine bütün geçmişi modele göndermiyor.
    if (histories[mode].length > 60)
      histories[mode] = histories[mode].slice(-60);
    activity("");
  } catch (error) {
    const message =
      error.name === "AbortError"
        ? "Yanıt durduruldu. Bu kısım sonraki sorunun geçmişine eklenmedi."
        : error.message;
    if (!view.content.textContent) view.content.textContent = message;
    else view.wrapper.append(make("p", "warning", message));
    activity(message);
  } finally {
    view.wrapper.classList.remove("pending");
    busy = false;
    controller = null;
    controls();
    scrollChat();
  }
}
$("chat-form").onsubmit = (e) => {
  e.preventDefault();
  ask($("prompt").value.trim());
};
function resize() {
  $("prompt").style.height = "auto";
  $("prompt").style.height = Math.min($("prompt").scrollHeight, 150) + "px";
}
$("prompt").oninput = resize;
$("prompt").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    $("chat-form").requestSubmit();
  }
};
$("stop").onclick = () => controller?.abort();
$("search").oninput = renderCompetitions;
$("all").onclick = $("deselect").onclick = () => selectCompetition(null);
$("teknofest-mode").onclick = () => setMode("teknofest");
$("normal-mode").onclick = () => setMode("sohbet");
$("new-chat").onclick = () => {
  if (busy) return;
  histories[mode] = [];
  $("conversation").replaceChildren();
  welcome();
  activity("Yeni sohbet açıldı.");
};
$("model").onchange = () => {
  histories = { teknofest: [], sohbet: [] };
  setMode(mode);
  activity("Model değişti; sohbet geçmişi sıfırlandı.");
};
function closePanels() {
  document.body.classList.remove("show-sidebar");
  $("details-panel").hidden = true;
  $("backdrop").hidden = true;
}
$("info").onclick = () => {
  document.body.classList.remove("show-sidebar");
  $("details-panel").hidden = false;
  $("backdrop").hidden = false;
};
$("close-details").onclick = $("backdrop").onclick = closePanels;
$("menu").onclick = () => {
  $("details-panel").hidden = true;
  document.body.classList.toggle("show-sidebar");
  $("backdrop").hidden = !document.body.classList.contains("show-sidebar");
};
document.onkeydown = (e) => {
  if (e.key === "Escape") closePanels();
};
$("export").onclick = () => {
  const blob = new Blob([JSON.stringify({ kayitlar: records }, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob),
    a = make("a");
  a.href = url;
  a.download = "teknofest-olcumler.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
$("refresh").onclick = async () => {
  try {
    const r = await fetch("/api/guncelle", { method: "POST" }),
      d = await r.json();
    activity(d.mesaj || d.detail);
  } catch {
    activity("Sunucuya ulaşılamadı.");
  }
};
async function status() {
  try {
    const d = await fetch("/api/durum").then((r) => r.json());
    sourceReady = !!d.kapsama;
    $("source-status").replaceChildren(
      make("i"),
      document.createTextNode(
        d.guncelleniyor
          ? "Kaynaklar güncelleniyor"
          : sourceReady
            ? "Resmi kaynaklar hazır"
            : "Kaynaklar hazırlanıyor",
      ),
    );
    $("updated").textContent = d.guncellendi
      ? "Son kontrol: " +
        new Date(d.guncellendi).toLocaleString("tr-TR", {
          day: "numeric",
          month: "short",
          hour: "2-digit",
          minute: "2-digit",
        })
      : d.mesaj;
    $("coverage").textContent = d.kapsama
      ? `${d.kapsama.okunan_sayfa}/${d.kapsama.katalog} yarışma sayfası · ${d.kapsama.pdf_okunan}/${d.kapsama.pdf_bulunan} şartname · ${trNumber(d.kapsama.pdf_sayfa)} PDF sayfası.`
      : "İndeks hazırlanıyor…";
    $("semantic-status").textContent = d.hibrit
      ? `BM25 + ChromaDB (E5) + RRF hazır. ${trNumber(d.chroma_kayit || 0)} kalıcı vektör kaydı.`
      : sourceReady
        ? "BM25 hazır. Anlamsal indeks hazırlanıyor veya kullanılamıyor."
        : "";
    $("system-notice").textContent = d.hata || "";
    $("refresh").disabled = d.guncelleniyor;
    if (sourceReady && (!competitions.length || sourceVersion !== d.surum)) {
      competitions = await fetch("/api/yarismalar").then((r) => r.json());
      sourceVersion = d.surum;
      $("competition-count").textContent = competitions.length;
      renderCompetitions();
    }
    if (!sourceReady && !busy) activity(d.hata || d.mesaj);
  } catch {
    sourceReady = false;
    $("source-status").textContent = "Sunucu çevrimdışı";
    if (!busy) activity("Uygulamayı WEBI_BASLAT.ps1 ile başlat.");
  }
  controls();
}
suggestions();
renderCompetitions();
status();
setInterval(status, 6000);
