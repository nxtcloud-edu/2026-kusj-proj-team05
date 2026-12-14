<script setup lang="ts">
type Politician = { id: string; name: string; party: string; district: string; photo: string };
type Group = { id: string; name: string; samples: number; politician?: Politician };
type Entry = { id: string; name: string; score: number; politician: Politician };
type Model = {
  trained_at?: number; stale?: boolean; groups: number; samples: number;
  val_accuracy: number; noise_accuracy: number; consistency: number; seconds: number; device: string;
};
type Train = { running: boolean; log: string; exit_code: number | null; model?: Model };
type Shot = { data: string; mirrored: boolean };

useHead({ title: "닮은꼴 정치인 찾기 - 모델 학습" });

const { video, cameras, cameraId, start, choose } = useCamera();
const message = useMessage();
const password = ref("");
const entered = ref(false);
const loginError = ref("");
const shots = ref<Shot[]>([]);
const countdown = ref("");
const dataName = ref("");
const search = ref("");
const options = ref<Politician[] | null>(null);
const label = ref<{ id: string; name: string } | null>(null);
const relabel = ref<string | null>(null);
const saving = ref(false);
const groups = ref<Group[]>([]);
const entries = ref<Entry[]>([]);
const total = ref(0);
const train = ref<Train | null>(null);
const trainError = ref("");
const searchInput = ref<HTMLInputElement | null>(null);
const logBox = ref<HTMLElement | null>(null);

const call = <T = any>(path: string, opts: Parameters<typeof api>[1] = {}) =>
  api<T>(path, { ...opts, password: password.value });

async function enter() {
  try {
    await call("/api/admin/check");
  } catch (e) {
    entered.value = false;
    loginError.value = password.value ? (e as Error).message : "";
    return;
  }
  entered.value = true;
  await nextTick();
  start().catch(() => message.show("카메라를 사용할 수 없습니다. 사진 파일을 추가하세요.", true));
  loadList();
  loadBoard();
  pollTrain();
}

function login() {
  sessionStorage.setItem("adminPw", password.value);
  enter();
}

async function shoot(n: number) {
  if (!video.value?.srcObject) return message.show("카메라가 없습니다.", true);
  for (const c of [3, 2, 1]) {
    countdown.value = String(c);
    await sleep(300);
  }
  for (let i = 0; i < n; i++) {
    countdown.value = `${i + 1}/${n}`;
    shots.value.push({ data: capture(video.value), mirrored: true });
    await sleep(450);
  }
  countdown.value = "";
  message.show(n > 1 ? "고개를 조금씩 돌리면서 찍으면 인식이 더 정확해집니다." : "");
}

async function addFiles(e: Event) {
  const input = e.target as HTMLInputElement;
  for (const f of Array.from(input.files ?? [])) shots.value.push({ data: await fileToDataURL(f), mirrored: false });
  input.value = "";
}

let searchTimer: ReturnType<typeof setTimeout>;
function onSearch() {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(async () => {
    options.value = await api<Politician[]>(`/api/politicians?q=${encodeURIComponent(search.value.trim())}`);
  }, 150);
}

function closeOptions(e: MouseEvent) {
  if (!(e.target as HTMLElement).closest(".picker")) options.value = null;
}

const chosenText = computed(() =>
  relabel.value ? "새 라벨을 위 검색창에서 선택하세요" : label.value ? `라벨: ${label.value.name}` : "선택된 라벨 없음",
);

async function pick(p: Politician) {
  options.value = null;
  search.value = "";
  if (relabel.value) {
    const gid = relabel.value;
    relabel.value = null;
    try {
      await call(`/api/admin/groups/${gid}`, { method: "PATCH", body: { label: p.id } });
      message.show(`라벨을 ${p.name}(으)로 변경했습니다. 다시 학습해야 반영됩니다.`);
      loadList();
    } catch (err) {
      message.show((err as Error).message, true);
    }
    return;
  }
  label.value = { id: p.id, name: p.name };
}

async function save() {
  if (!shots.value.length) return message.show("사진을 먼저 찍거나 추가하세요.", true);
  if (!label.value) return message.show("라벨 정치인을 선택하세요.", true);
  saving.value = true;
  message.show("추가 중...");
  try {
    const o = await call<Group & { politician: Politician }>("/api/admin/groups", {
      method: "POST",
      body: { name: dataName.value, label: label.value.id, images: shots.value.map((s) => s.data) },
    });
    message.show(`${o.name} (${o.politician.name}) 학습 데이터 추가, 사진 ${o.samples}장. 학습을 시작해야 반영됩니다.`);
    shots.value = [];
    dataName.value = "";
    loadList();
  } catch (e) {
    message.show((e as Error).message, true);
  } finally {
    saving.value = false;
  }
}

async function test() {
  if (!video.value?.srcObject) return message.show("카메라가 없습니다.", true);
  try {
    const { result } = await api("/api/match", { method: "POST", body: { image: capture(video.value), record: false } });
    message.show(`현재 모델 결과: ${result.name} ${result.score}%`);
  } catch (e) {
    message.show((e as Error).message, true);
  }
}

async function loadList() {
  groups.value = await call<Group[]>("/api/admin/groups");
}

async function removeGroup(id: string) {
  if (!confirm("삭제할까요?")) return;
  try {
    await call(`/api/admin/groups/${id}`, { method: "DELETE" });
    message.show("삭제했습니다. 다시 학습해야 반영됩니다.");
    loadList();
  } catch (err) {
    message.show((err as Error).message, true);
  }
}

async function addImages(id: string) {
  if (!shots.value.length) return message.show("왼쪽에서 사진을 먼저 찍거나 추가하세요.", true);
  try {
    const o = await call<Group>(`/api/admin/groups/${id}/images`, { method: "POST", body: { images: shots.value.map((s) => s.data) } });
    shots.value = [];
    message.show(`${o.name}: 사진 ${o.samples}장. 다시 학습해야 반영됩니다.`);
    loadList();
  } catch (err) {
    message.show((err as Error).message, true);
  }
}

function startRelabel(id: string) {
  relabel.value = id;
  searchInput.value?.focus();
}

const modelInfo = computed(() => {
  const m = train.value?.model;
  if (!m || !m.trained_at) return "학습된 모델 없음 (기본 모델 사용 중)";
  if (m.stale) return "정치인 DB가 바뀌어 학습된 모델을 쓰지 않고 있습니다. 다시 학습하세요. (기본 모델 사용 중)";
  const at = new Date(m.trained_at * 1000).toLocaleString();
  const pct = (v: number) => (v * 100).toFixed(1);
  return `마지막 학습 ${at} · ${m.groups}개 그룹 ${m.samples}개 샘플 · 라벨 정확도 ${pct(m.val_accuracy)}% · 노이즈 정확도 ${pct(m.noise_accuracy)}% · 일관성 ${pct(m.consistency)}% · ${m.seconds}초 (${m.device})`;
});

const trainStatus = computed(() => {
  if (trainError.value) return trainError.value;
  const s = train.value;
  if (!s) return "";
  return s.running ? "학습 중..." : s.exit_code === 0 ? "학습 완료" : s.exit_code ? "학습 실패" : "";
});

let trainTimer: ReturnType<typeof setTimeout>;
async function showTrain(request: Promise<Train>) {
  try {
    train.value = await request;
    trainError.value = "";
  } catch (e) {
    trainError.value = (e as Error).message;
    return;
  }
  await nextTick();
  if (logBox.value) logBox.value.scrollTop = logBox.value.scrollHeight;
  clearTimeout(trainTimer);
  if (train.value.running) trainTimer = setTimeout(pollTrain, 1500);
}
const pollTrain = () => showTrain(call<Train>("/api/admin/train"));
const startTrain = () => showTrain(call<Train>("/api/admin/train", { method: "POST" }));

async function loadBoard() {
  const data = await api<{ entries: Entry[]; total: number }>("/api/leaderboard");
  entries.value = data.entries;
  total.value = data.total;
}

async function removeEntry(id: string) {
  try {
    await call(`/api/admin/leaderboard/${id}`, { method: "DELETE" });
    loadBoard();
  } catch (err) {
    message.show((err as Error).message, true);
  }
}

async function clearBoard() {
  if (!confirm("랭킹 기록을 모두 지울까요?")) return;
  try {
    await call("/api/admin/leaderboard", { method: "DELETE" });
    loadBoard();
  } catch (err) {
    message.show((err as Error).message, true);
  }
}

onMounted(() => {
  password.value = sessionStorage.getItem("adminPw") || "";
  document.addEventListener("click", closeOptions);
  enter();
});
onBeforeUnmount(() => {
  document.removeEventListener("click", closeOptions);
  clearTimeout(trainTimer);
});
</script>

<template>
  <header>
    <h1>모델 학습</h1>
    <NuxtLink to="/">← 메인으로</NuxtLink>
  </header>
  <main>
    <section v-if="!entered" class="panel">
      <h2>관리자 비밀번호</h2>
      <div class="row">
        <input v-model="password" type="password" placeholder="ADMIN_PASSWORD" @keydown.enter="login">
        <button @click="login">확인</button>
      </div>
      <div class="msg error">{{ loginError }}</div>
    </section>

    <div v-else class="layout">
      <section class="panel">
        <h2>학습 데이터 추가</h2>
        <div class="stage">
          <video ref="video" playsinline muted></video>
          <div v-if="countdown" class="count">{{ countdown }}</div>
        </div>
        <div class="row">
          <button @click="shoot(5)">5장 연속 촬영</button>
          <button class="secondary" @click="shoot(1)">1장 촬영</button>
          <label class="link">
            <input type="file" accept="image/*" multiple class="hidden" @change="addFiles">
            <span>사진 파일 추가</span>
          </label>
          <button class="secondary" @click="shots = []">비우기</button>
          <select v-if="cameras.length > 1" id="camera" v-model="cameraId" title="카메라 선택" @change="choose">
            <option v-for="c in cameras" :key="c.id" :value="c.id">{{ c.label }}</option>
          </select>
        </div>
        <div class="thumbs">
          <img
            v-for="(s, i) in shots"
            :key="i"
            :src="s.data"
            title="클릭하면 삭제"
            :style="s.mirrored ? undefined : { transform: 'none' }"
            @click="shots.splice(i, 1)"
          >
        </div>
        <div class="row">
          <input v-model="dataName" placeholder="데이터 이름" class="grow">
        </div>
        <div class="row">
          <div class="picker">
            <input
              ref="searchInput"
              v-model="search"
              placeholder="라벨 정치인 검색 (이름/정당)"
              autocomplete="off"
              @input="onSearch"
              @focus="onSearch"
            >
            <div v-if="options" class="options">
              <template v-if="options.length">
                <div v-for="p in options" :key="p.id" @click="pick(p)">
                  {{ p.name }} <span class="muted">{{ p.party }} · {{ p.district }}</span>
                </div>
              </template>
              <div v-else class="muted empty">결과 없음</div>
            </div>
          </div>
        </div>
        <div class="row">
          <span class="chosen">{{ chosenText }}</span>
        </div>
        <div class="row">
          <button :disabled="saving" @click="save">추가</button>
          <button class="secondary" @click="test">현재 모델로 확인</button>
        </div>
        <div class="msg" :class="{ error: message.error.value }">{{ message.text.value }}</div>
      </section>

      <div class="stack">
        <section class="panel">
          <h2>모델 학습</h2>
          <div class="muted">{{ modelInfo }}</div>
          <div class="row">
            <button :disabled="train?.running" @click="startTrain">학습 시작</button>
            <span class="msg inline" :class="{ error: !!trainError || !!train?.exit_code }">{{ trainStatus }}</span>
          </div>
          <pre v-if="train?.log" ref="logBox" class="log">{{ train.log }}</pre>
        </section>
        <section class="panel">
          <h2>학습 데이터</h2>
          <div class="list">
            <div v-for="o in groups" :key="o.id" class="item">
              <img :src="o.politician?.photo || ''" alt="">
              <div>
                <div class="title">{{ o.name }}</div>
                <div class="muted">→ {{ o.politician?.name || "(삭제된 정치인)" }} · 사진 {{ o.samples }}장</div>
              </div>
              <div class="actions">
                <button class="secondary" @click="addImages(o.id)">사진 추가</button>
                <button class="secondary" @click="startRelabel(o.id)">라벨 변경</button>
                <button class="danger" @click="removeGroup(o.id)">삭제</button>
              </div>
            </div>
            <div v-if="!groups.length" class="msg">아직 학습 데이터가 없습니다.</div>
          </div>
        </section>
        <section class="panel">
          <h2>랭킹 관리</h2>
          <div class="list">
            <div v-for="(e, i) in entries" :key="e.id" class="item compact">
              <div class="place">{{ i + 1 }}</div>
              <div>
                <div class="title">{{ e.name }}</div>
                <div class="muted">{{ e.politician.name }} · {{ e.score }}%</div>
              </div>
              <div class="actions"><button class="danger" @click="removeEntry(e.id)">삭제</button></div>
            </div>
            <div class="msg">{{ entries.length ? `총 ${total}명` : "아직 기록이 없습니다." }}</div>
          </div>
        </section>
      </div>
    </div>
  </main>
</template>

<style lang="scss" scoped>
@use "~/assets/scss/variables" as *;

.layout {
  display: grid;
  grid-template-columns: 1.1fr 1fr;
  gap: 20px;
  align-items: start;
  @media (max-width: 880px) { grid-template-columns: 1fr; }
}

.stack { display: grid; gap: 20px; align-content: start; }

.thumbs {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 14px;
  img { width: 72px; height: 54px; object-fit: cover; border-radius: 8px; transform: scaleX(-1); cursor: pointer; }
}

.list { display: grid; gap: 8px; }

.item {
  display: grid;
  grid-template-columns: 56px 1fr auto;
  gap: 14px;
  align-items: center;
  padding: 10px;
  border-radius: 10px;
  border: 1px solid $line;

  &.compact { grid-template-columns: 28px 1fr auto; padding: 10px 14px; }
  .place { color: $muted; font-weight: 600; }
  img { width: 56px; height: 70px; object-fit: cover; border-radius: 8px; }

  .actions {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
    justify-content: flex-end;
    button { padding: 7px 12px; font-size: 12px; }
  }
}

.picker {
  position: relative;
  flex: 1;
  min-width: 220px;
  input { width: 100%; }
}

.options {
  position: absolute;
  z-index: 5;
  top: calc(100% + 4px);
  left: 0;
  right: 0;
  max-height: 260px;
  overflow: auto;
  padding: 4px;
  border-radius: 10px;
  background: $surface;
  border: 1px solid $line;

  div {
    padding: 8px 10px;
    border-radius: 6px;
    cursor: pointer;
    font-size: 14px;
    &:hover { background: #1f1f21; }
    &.empty { cursor: default; }
  }
}

.chosen { font-size: 13px; color: $text; font-weight: 600; }

.log {
  margin: 14px 0 0;
  max-height: 220px;
  overflow: auto;
  padding: 12px;
  border-radius: 10px;
  background: $bg;
  color: #a8a8ad;
  font-size: 12px;
  line-height: 1.55;
  white-space: pre-wrap;
}
</style>
