<script setup lang="ts">
type Politician = { name: string; party: string; photo: string };
type Entry = { id: string; name: string; score: number; politician: Politician };
type Match = { box: number[]; result: Politician & { score: number }; entry: Entry; total: number; rank: number };

const HINT = "얼굴이 화면 가운데에 오도록 해 주세요.";

const { video, cameras, cameraId, live, start, choose } = useCamera();
const message = useMessage("카메라를 켜는 중...");
const nameInput = ref<HTMLInputElement | null>(null);
const shotImg = ref<HTMLImageElement | null>(null);
const matchPanel = ref<HTMLElement | null>(null);

const name = ref("");
const shot = ref("");
const mirrored = ref(true);
const countdown = ref<number | null>(null);
const busy = ref(false);
const boxStyle = ref<Record<string, string> | null>(null);
const match = ref<Match | null>(null);
const entries = ref<Entry[]>([]);
const total = ref(0);
const highlight = ref("");
const cameraApp = ref(false);

const ua = import.meta.client ? navigator.userAgent : "";
const mobile = /Android|iPhone|iPad|iPod/i.test(ua);
const inApp = /KAKAOTALK|Instagram|FBAN|FBAV|Line\/|NAVER\(inapp|DaumApps|everytimeApp|; wv\)/i.test(ua);

onMounted(() => {
  if (/KAKAOTALK/i.test(ua)) location.href = "kakaotalk://web/openExternal?url=" + encodeURIComponent(location.href);
  start()
    .then(() => message.show(HINT))
    .catch(() => {
      if (!mobile) return message.show("카메라를 사용할 수 없습니다. 사진 파일로 해 보세요.", true);
      cameraApp.value = true;
      message.show(
        inApp
          ? "앱 안에서는 카메라를 쓸 수 없어요. Chrome이나 Safari로 열거나 아래 버튼으로 찍어 주세요."
          : "카메라를 쓸 수 없어요. 아래 버튼으로 찍어 주세요.",
        true,
      );
    });
  loadLeaderboard().catch(() => {});
});

function named() {
  if (name.value.trim()) return true;
  message.show("이름을 입력해 주세요.", true);
  nameInput.value?.focus();
  return false;
}

function reset() {
  shot.value = "";
  boxStyle.value = null;
  name.value = "";
  nameInput.value?.focus();
  message.show(HINT);
}

function placeBox([x, y, w, h]: number[]) {
  const img = shotImg.value!;
  const W = img.clientWidth, H = img.clientHeight;
  const iw = img.naturalWidth, ih = img.naturalHeight;
  const k = (mirrored.value ? Math.max : Math.min)(W / iw, H / ih);
  const dw = iw * k, dh = ih * k, ox = (W - dw) / 2, oy = (H - dh) / 2;
  const left = mirrored.value ? 1 - x - w : x;
  boxStyle.value = {
    left: `${ox + left * dw}px`, top: `${oy + y * dh}px`,
    width: `${w * dw}px`, height: `${h * dh}px`,
  };
}

async function loadLeaderboard() {
  const data = await api<{ entries: Entry[]; total: number }>("/api/leaderboard");
  entries.value = data.entries;
  total.value = data.total;
}

async function run(image: string, isMirrored: boolean, session = "") {
  boxStyle.value = null;
  mirrored.value = isMirrored;
  shot.value = image;
  await nextTick();
  await shotImg.value?.decode().catch(() => {});
  message.show("분석 중...");
  try {
    const data = await api<Match>("/api/match", { method: "POST", body: { image, session, name: name.value.trim() } });
    placeBox(data.box);
    match.value = data;
    highlight.value = data.entry.id;
    await loadLeaderboard();
    message.show("완료!");
    if (matchMedia("(max-width: 960px)").matches) matchPanel.value?.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    message.show((e as Error).message, true);
  }
}

async function snap() {
  if (!named() || busy.value) return;
  busy.value = true;
  const session = Date.now().toString(36) + Math.random().toString(36).slice(2);
  for (const n of [3, 2, 1]) {
    countdown.value = n;
    api("/api/frames", { method: "POST", body: { session, image: capture(video.value!) } }).catch(() => {});
    await sleep(1000);
  }
  countdown.value = null;
  await run(capture(video.value!), true, session);
  busy.value = false;
}

function onEnter(e: KeyboardEvent) {
  if (e.isComposing) return;
  if (!shot.value && live.value && !busy.value) snap();
}

function onInput() {
  if (message.error.value) message.show(HINT);
}

function onFileLabel(e: MouseEvent) {
  if (!named()) e.preventDefault();
}

async function onFile(e: Event) {
  const input = e.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (file) await run(await fileToDataURL(file), false);
}
</script>

<template>
  <header class="wide">
    <h1>닮은꼴 정치인 찾기</h1>
    <span class="muted">{{ total ? `${total}명 참여` : "" }}</span>
  </header>
  <main class="studio">
    <section class="stage">
      <video v-show="!shot" ref="video" playsinline muted></video>
      <img
        v-if="shot"
        ref="shotImg"
        class="shot"
        :src="shot"
        alt=""
        :style="{ transform: mirrored ? 'scaleX(-1)' : 'none', objectFit: mirrored ? 'cover' : 'contain' }"
      >
      <div v-if="boxStyle" class="box" :style="boxStyle"></div>
      <div v-if="countdown" class="count">{{ countdown }}</div>
      <div class="hud top">
        <span class="msg" :class="{ error: message.error.value }">{{ message.text.value }}</span>
        <select v-if="cameras.length > 1" id="camera" v-model="cameraId" title="카메라 선택" @change="choose">
          <option v-for="c in cameras" :key="c.id" :value="c.id">{{ c.label }}</option>
        </select>
      </div>
      <div class="hud bottom">
        <input
          ref="nameInput"
          v-model="name"
          placeholder="이름"
          maxlength="20"
          autocomplete="off"
          required
          @keydown.enter="onEnter"
          @input="onInput"
        >
        <button v-if="!shot && !cameraApp" :disabled="!live || busy" @click="snap">사진 찍기</button>
        <button v-if="shot" @click="reset">다시 찍기</button>
        <label class="link" @click="onFileLabel">
          <input type="file" accept="image/*" class="hidden" :capture="cameraApp ? 'user' : undefined" @change="onFile">
          <span>{{ cameraApp ? "카메라 앱으로 찍기" : "사진 파일로 하기" }}</span>
        </label>
      </div>
    </section>
    <section ref="matchPanel" class="match">
      <img v-if="match" :src="match.result.photo" :alt="match.result.name">
      <div v-else class="muted">닮은 정치인이 여기에 나와요</div>
    </section>
    <aside class="side">
      <section>
        <h2>결과</h2>
        <div class="result-card">
          <template v-if="match">
            <div class="who">{{ match.entry.name }} 님은</div>
            <div class="politician">{{ match.result.name }}</div>
            <div class="sub">{{ match.result.party }}</div>
            <div class="score">유사도 {{ match.result.score }}%</div>
            <div class="place">전체 {{ match.total }}명 중 {{ match.rank }}위</div>
          </template>
          <div v-else class="muted">이름을 적고 사진을 찍으면 닮은 정치인을 찾아 랭킹에 올려 드려요.</div>
        </div>
      </section>
      <section class="board">
        <h2>랭킹</h2>
        <table v-if="entries.length" class="ranking">
          <thead><tr><th>순위</th><th>이름</th><th>닮은 정치인</th><th>유사도</th></tr></thead>
          <tbody>
            <tr v-for="(e, i) in entries" :key="e.id" :class="{ first: i === 0, mine: e.id === highlight }">
              <td class="rank">{{ i + 1 }}</td>
              <td class="name">{{ e.name }}</td>
              <td>{{ e.politician.name }}</td>
              <td class="score">{{ e.score }}%</td>
            </tr>
          </tbody>
        </table>
        <div v-else class="muted">아직 기록이 없습니다.</div>
      </section>
    </aside>
  </main>
</template>
