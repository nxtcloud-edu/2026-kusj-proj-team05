const VIRTUAL_CAMERA = /obs|virtual|snap camera|manycam|xsplit|droidcam/i;
const FILTERED_CAMERA = /nvidia broadcast|broadcast/i;
const STORAGE_KEY = "cameraId";

export async function startCamera(video, deviceId) {
  if (video.srcObject) video.srcObject.getTracks().forEach((t) => t.stop());
  const source = deviceId ? { deviceId: { exact: deviceId } } : { facingMode: "user" };
  const stream = await navigator.mediaDevices.getUserMedia({
    video: { width: { ideal: 1280 }, height: { ideal: 960 }, ...source },
    audio: false,
  });
  video.srcObject = stream;
  await video.play();
  return stream;
}

const currentDevice = (video) => video.srcObject?.getVideoTracks()[0]?.getSettings().deviceId;

const rank = (d) => (VIRTUAL_CAMERA.test(d.label) ? 2 : FILTERED_CAMERA.test(d.label) ? 1 : 0);

async function listCameras() {
  return (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "videoinput");
}

async function pickBest(video, cameras) {
  if (localStorage.getItem(STORAGE_KEY)) return;
  const active = cameras.find((d) => d.deviceId === currentDevice(video));
  const best = [...cameras].sort((a, b) => rank(a) - rank(b))[0];
  if (!best || (active && rank(best) >= rank(active))) return;
  try {
    await startCamera(video, best.deviceId);
  } catch {
    if (active) await startCamera(video, active.deviceId);
  }
}

function fillSelect(video, select, cameras) {
  select.replaceChildren(...cameras.map((d, i) => new Option(d.label || `카메라 ${i + 1}`, d.deviceId)));
  select.value = currentDevice(video) ?? "";
  select.classList.toggle("hidden", cameras.length < 2);
}

export async function setupCamera(video, select) {
  const saved = localStorage.getItem(STORAGE_KEY);
  try {
    await startCamera(video, saved || undefined);
  } catch (e) {
    if (!saved) throw e;
    localStorage.removeItem(STORAGE_KEY);
    await startCamera(video);
  }
  const refresh = async () => {
    const cameras = await listCameras();
    if (!cameras.some((d) => d.deviceId === currentDevice(video))) localStorage.removeItem(STORAGE_KEY);
    await pickBest(video, cameras);
    fillSelect(video, select, cameras);
  };
  await refresh();
  navigator.mediaDevices.addEventListener("devicechange", () => refresh().catch(() => {}));
  select.onchange = async () => {
    localStorage.setItem(STORAGE_KEY, select.value);
    await startCamera(video, select.value);
  };
}

export function capture(video) {
  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext("2d").drawImage(video, 0, 0);
  return canvas.toDataURL("image/jpeg", 0.92);
}

export function fileToDataURL(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
